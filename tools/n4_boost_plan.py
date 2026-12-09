"""Immutable additional N4 experiment plan for the completed 25M own-label pack.
Planning only: a local resource-aware supervisor executes argv arrays sequentially.
The active 5M/10M/... milestone campaign is never edited or restarted here.
"""
import argparse
import hashlib
import json
import sys
import subprocess
from pathlib import Path
from audit_wdl_pack import audit
from n4_make_recipes import BASE, ARMS
TARGET=25_000_000
# Paired controls: exactly one recipe factor per experimental comparison.
EXTRA={
 "A2-h256-mat-factor": dict(hidden=256,bucket_scheme=1,factorize=True),
 "A2-h256-mat-wdl10": dict(hidden=256,bucket_scheme=1,wdl_lambda=.10),
 "A2-h256-mat-wdl25": dict(hidden=256,bucket_scheme=1,wdl_lambda=.25),
 "A2-h256-mat-seed3": dict(hidden=256,bucket_scheme=1,seed=3),
 "A2-h256-mat-seed5": dict(hidden=256,bucket_scheme=1,seed=5),
}
STAGES={
 "core": ("A2-widen","A1-scratch","A2-scratch","A2-h256-scratch","A2-mat-h256-scratch"),
 "features": ("A2-mat-h256-scratch","A2-mat-h256-pairwise","A2-h256-mat-factor"),
 "wdl": ("A2-mat-h256-scratch","A2-h256-mat-wdl10","A2-h256-mat-wdl25"),
 "seeds": ("A2-mat-h256-scratch","A2-h256-mat-seed3","A2-h256-mat-seed5"),
 "width": ("A2-h256-scratch","A2-h512-scratch"),
}
REFERENCE={
 "A1-scratch":"N3", "A2-scratch":"A1-scratch", "A2-widen":"N3",
 "A2-h256-scratch":"A2-scratch",
 "A2-mat-h256-scratch":"A2-h256-scratch",
 "A2-mat-h256-pairwise":"A2-mat-h256-scratch",
 "A2-h256-mat-factor":"A2-mat-h256-scratch",
 "A2-h256-mat-wdl10":"A2-mat-h256-scratch",
 "A2-h256-mat-wdl25":"A2-mat-h256-scratch",
 "A2-h256-mat-seed3":"A2-mat-h256-scratch",
 "A2-h256-mat-seed5":"A2-mat-h256-scratch",
 "A2-h512-scratch":"A2-h256-scratch",
}
def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for chunk in iter(lambda:f.read(1<<20),b""):h.update(chunk)
    return h.hexdigest()
def write_frozen(path,obj):
    data=json.dumps(obj,indent=2,sort_keys=True)+"\n"
    if path.exists():
        if path.read_text(encoding="utf-8")!=data:raise ValueError(f"refusing changed plan: {path}")
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8") as f:f.write(data)
def gate(pack,report,minimum=TARGET):
    m=json.loads((pack/"manifest.json").read_text())
    if m.get("label_source")!="own" or m.get("teacher_manifest_sha256") is not None:
        raise ValueError("only own Blackthink labels allowed")
    q=json.loads(report.read_text())
    r=audit(pack); rows=sum(x["rows"] for x in r["splits"].values())
    if rows<minimum or q.get("threshold_positions",0)<minimum:
        raise ValueError(f"{rows} rows, require completed {minimum} milestone")
    if q.get("qc_passed") is not True or q.get("actual_packed_positions")!=rows or q.get("pack_manifest_sha256")!=r["manifest_sha256"]:
        raise ValueError("quality gate does not match verified pack")
    if q.get("d1_d6") != "reused from passing production report":
        raise ValueError("require the final production quality-gate report")
    if sha(pack.parent/"campaign-complete.json") != q.get("campaign_complete_sha256"):
        raise ValueError("final campaign marker mismatch")
    if "all gates pass: **True**" not in (pack.parent/"dataqc.md").read_text(encoding="utf-8"):
        raise ValueError("final D1-D6 production report did not pass")
    if any(x["rows"]<=0 for x in r["splits"].values()):
        raise ValueError("empty train or validation split")
    return r
def recipes(stage,epochs,batch,seed=2,known=True):
    if epochs<1 or batch<1:raise ValueError("positive epochs and batch required")
    if stage=="wdl" and not known:raise ValueError("WDL arm requires known labels in train and validation")
    out={}
    for name in STAGES[stage]:
        r=dict(BASE,seed=seed,wdl_lambda=0.0,epochs=epochs,batch=batch)
        r.update((ARMS|EXTRA)[name])
        out[name]=r
    return out
def opening_keys(file):
    import chess
    keys=set()
    for line in file.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):continue
        board=chess.Board()
        for mv in line.split():board.push_uci(mv)
        key=" ".join(board.fen().split()[:4])
        if key in keys:raise ValueError(f"duplicate opening position: {file}")
        keys.add(key)
    return keys
def engine_preflight(engine,net):
    p=subprocess.run([str(engine)],input=f"uci\nsetoption name EvalFile value {net}\nisready\nquit\n",
                     text=True,capture_output=True,timeout=30,check=True)
    lines=p.stdout.splitlines()
    if "uciok" not in lines or "readyok" not in lines or not any("EvalFile loaded" in l for l in lines):
        raise ValueError("engine failed UCI/N3 network preflight")
    return any(l.startswith("option name Threads ") for l in lines)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("pack","quality-report","engine","n3-net","n3-checkpoint","screen-openings","confirm-openings","out"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--stage",choices=STAGES,default="core")
    p.add_argument("--epochs",type=int,default=40)
    p.add_argument("--batch",type=int,default=16384)
    p.add_argument("--max-pairs",type=int,default=400)
    p.add_argument("--concurrency",type=int,default=4)
    a=p.parse_args()
    for k,v in vars(a).items():
        if isinstance(v,Path):setattr(a,k,v.resolve())
    if a.max_pairs<40 or a.concurrency<1:raise ValueError("invalid match limits")
    s,c=opening_keys(a.screen_openings),opening_keys(a.confirm_openings)
    if s&c or min(len(s),len(c))<a.max_pairs:raise ValueError("need disjoint opening positions, enough for each planned pair")
    coverage=gate(a.pack,a.quality_report)
    known=all(x["known_fraction"] is not None and x["known_fraction"]>0 for x in coverage["splits"].values())
    rr=recipes(a.stage,a.epochs,a.batch,known=known)
    threaded=engine_preflight(a.engine,a.n3_net)
    out=a.out/a.stage
    py=sys.executable;tools=Path(__file__).resolve().parent
    input_paths={k:str(v) for k,v in vars(a).items() if isinstance(v,Path) and v.is_file()}
    input_paths.update(campaign_marker=str(a.pack.parent/"campaign-complete.json"),dataqc=str(a.pack.parent/"dataqc.md"),pack_manifest=str(a.pack/"manifest.json"),trainer=str(tools/"nnue_train.py"),sprt=str(tools/"sprt.py"))
    inputs={k:sha(v) for k,v in input_paths.items()}
    inputs["pack_manifest"]=coverage["manifest_sha256"]
    inputs["trainer"]=sha(tools/"nnue_train.py")
    inputs["sprt"]=sha(tools/"sprt.py")
    plan={"stage":a.stage,"target_positions":TARGET,"verified_rows":sum(x["rows"] for x in coverage["splits"].values()),
          "inputs":inputs,"input_paths":input_paths,"wdl_audit":coverage,"gpu_steps":[],"strength_steps":[],
          "policy":"No promotion on val_loss or fixed-node screen; independent real-clock H1 and zero candidate forfeits required; choose between passing candidates in direct games. Never overlap production GPU or timing-sensitive CPU work."}
    plan["preflight"]=[[py,str(tools/"nnue_pack.py"),"verify","--pack",str(a.pack)],
                        [py,str(tools/"n3_sanity.py"),"--pack",str(a.pack),"--out",str(out/"sanity.json")]]
    netpaths={name:a.out/"runs"/name/(name+".bnn") for name in rr}
    for name,r in rr.items():
        rec={k:v for k,v in r.items() if k!="init"}|{"name":name,"pack_manifest_sha256":coverage["manifest_sha256"],"engine_sha256":inputs["engine"]}
        recipe_path=a.out/"recipes"/(name+".json")
        if r["init"]:rec["init_checkpoint_sha256"]=inputs["n3_checkpoint"]
        write_frozen(recipe_path,rec)
        cmd=[py,str(tools/"n3_train.py"),"--recipe",str(recipe_path),"--pack",str(a.pack),"--out",str(a.out/"runs"/name),
             "--engine",str(a.engine),"--device","cuda","--threads","1","--owner-approved-gpu","--execute"]
        if r["init"]:cmd+=["--init-checkpoint",str(a.n3_checkpoint)]
        plan["gpu_steps"].append({"arm":name,"argv":cmd,"recipe_sha256":sha(recipe_path)})
        for base in dict.fromkeys(["N3",REFERENCE[name]]):
            if base!="N3" and base not in netpaths:continue
            base_net=a.n3_net if base=="N3" else netpaths[base]
            for mode,value,op in (("nodes","5000",a.screen_openings),("tc","10+0.1",a.confirm_openings)):
                stem=out/"matches"/f"{name}-vs-{base}-{mode}-adj-v1"
                cmd=[py,str(tools/"sprt.py"),"--candidate",str(a.engine),"--baseline",str(a.engine),
                     "--cand-opt",f"EvalFile={netpaths[name]}","--base-opt",f"EvalFile={base_net}",
                     "--cand-opt","Hash=128","--base-opt","Hash=128",
                     "--openings",str(op),"--concurrency",str(a.concurrency),"--max-pairs",str(a.max_pairs),
                     "--elo0","0","--elo1","10","--alpha",".05","--beta",".05","--min-pairs","40",
                     "--"+mode,value,"--state",str(stem)+".jsonl","--pgn",str(stem)+".pgn"]
                if threaded:cmd+=["--cand-opt","Threads=1","--base-opt","Threads=1"]
                plan["strength_steps"].append({"candidate":name,"reference":base,"mode":mode,"argv":cmd})
    (out/"matches").mkdir(parents=True,exist_ok=True)
    write_frozen(out/"plan.json",plan)
    print(f"PLAN ONLY: {out/'plan.json'}; {len(rr)} GPU recipes, {len(plan['strength_steps'])} strength commands; no process started")
if __name__=="__main__":main()
