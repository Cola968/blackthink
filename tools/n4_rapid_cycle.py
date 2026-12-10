#!/usr/bin/env python3
"""Short, hash-bound warm-start rounds from a verified winner.

Prepare from an accepted boost experiment or prior rapid round. Execute only
on the owner's exclusive resource window. A failed/inconclusive time SPRT
never produces a teacher handoff. No live campaign is changed.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from n4_boost_plan import sha, write_frozen, opening_keys
from n4_boost_execute import arg, bind_match, complete, gpu_idle, run, stage_lock
from audit_wdl_pack import audit
from sprt import ordered_decision, valid_adjudication_state

TOOLS=Path(__file__).resolve().parent
PASS="H1 accepted (PASS)"
FAIL="H0 accepted (FAIL)"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def frozen_match(cmd, strict=False):
    """Check existing match identity without writing or repairing old evidence."""
    state=Path(arg(cmd,"--state")); identity=state.with_suffix(".input.json")
    nets=[x.split("=",1)[1] for x in cmd if x.startswith("EvalFile=")]
    record={"argv":cmd,"candidate_net_sha256":sha(nets[0]),"baseline_net_sha256":sha(nets[1]),
            "engine_sha256":sha(arg(cmd,"--candidate")),"baseline_engine_sha256":sha(arg(cmd,"--baseline")),
            "opening_sha256":sha(arg(cmd,"--openings")),"sprt_sha256":sha(cmd[1])}
    if read(identity)!=record:
        raise ValueError("match provenance mismatch")
    records={}
    if strict:
        from audit_match_evidence import opening_list, audit_pair
        for option in (x for x in cmd if "=" in x):
            name,value=option.split("=",1)
            if (name.lower()=="syzygypath" and value) or (name.lower()=="ownbook" and value.lower() not in ("false","0")):
                raise ValueError("tablebase/book forbidden in teacher comparison")
        openings=opening_list(arg(cmd,"--openings"))
        nodes=int(arg(cmd,"--nodes")) if "--nodes" in cmd else None
        tc=arg(cmd,"--tc") if "--tc" in cmd else None
        if (nodes is None)==(tc is None):raise ValueError("exactly one match budget required")
        if len(openings)<int(arg(cmd,"--max-pairs")):raise ValueError("opening pool cannot be recycled")
    for line in state.read_text(encoding="utf-8").splitlines():
        r=json.loads(line);i=r["idx"];points=r["game_points"]
        if type(i) is not int or not 0<=i<int(arg(cmd,"--max-pairs")) or i in records or len(points)!=2 or any(p not in (0,.5,1) for p in points) or r["penta"]!=int(2*sum(points)) or r["forfeits"]:
            raise ValueError("invalid or forfeited match pair")
        if strict:audit_pair(r,openings[i],nodes,tc)
        records[i]=r
    if not valid_adjudication_state(records):
        raise ValueError("obsolete draw adjudication")
    d=ordered_decision({i:r["penta"] for i,r in records.items()},float(arg(cmd,"--elo0")),
        float(arg(cmd,"--elo1")),float(arg(cmd,"--alpha")),float(arg(cmd,"--beta")),int(arg(cmd,"--min-pairs")))
    return {"decision":d[0],"pairs":len(records),"contiguous_pairs":d[3],"state":str(state),"state_sha256":sha(state),"identity_sha256":sha(identity)}


def admitted(plan, arm):
    step=next(x for x in plan["gpu_steps"] if x["arm"]==arm);cmd=step["argv"]
    if not complete(cmd):raise ValueError("parent training not complete")
    if sha(arg(cmd,"--recipe"))!=step["recipe_sha256"]:raise ValueError("parent recipe hash mismatch")
    root=Path(arg(cmd,"--out"));report=read(root/"n3-run-report.json")
    ex=report["export_report"];g=ex["q3_gates"]
    if (g.get("Q3_FID_max_abs_cp_le_1.1") is not True or
        (not ex.get("qat_run") and g.get("Q3_PTQ_mean_le_5_max_le_60 (binding only without QAT)") is not True) or
        any(k.startswith("Q3_DMG") and v is not True for k,v in g.items()) or
        ex.get("engine_cross_check",{}).get("mismatches")!=0 or
        ex.get("engine_cross_check",{}).get("positions",0)<1 or
        ex.get("file_sha256")!=report["net_sha256"]):
        raise ValueError("parent export gates failed")
    if plan.get("purpose")=="rapid":
        held=ex.get("heldout_engine_audit",{})
        if held.get("integer_mismatches")!=0 or held.get("positions",0)<1000:
            raise ValueError("rapid-round 1000-position engine audit missing")
    ref="N3" if plan.get("purpose") in ("pilot","final") else "parent"
    matches={m["mode"]:m["argv"] for m in plan["strength_steps"]
             if m["candidate"]==arm and m["reference"]==ref}
    if set(matches)!={"nodes","tc"}:raise ValueError("missing parent match evidence")
    net=root/(report["recipe"]["name"]+".bnn")
    for mode,c in matches.items():
        if [x.split("=",1)[1] for x in c if x.startswith("EvalFile=")][0]!=str(net):
            raise ValueError("match does not test parent network")
        if mode=="tc" and arg(c,"--tc")!="10+0.1":raise ValueError("wrong time control")
    fixed=frozen_match(matches["nodes"],strict=True);timed=frozen_match(matches["tc"],strict=True)
    if fixed["decision"]==FAIL or (fixed["decision"]!=PASS and fixed["contiguous_pairs"]<int(arg(matches["nodes"],"--max-pairs"))) or timed["decision"]!=PASS:
        raise ValueError("parent has not passed independent time SPRT")
    return report["recipe"],net,root/"best.pt",{"fixed":fixed,"time":timed}


def pack_gate(pack,qc,minimum):
    m=read(pack/"manifest.json");q=read(qc)
    if m.get("label_source")!="own" or m.get("teacher_manifest_sha256") is not None:
        raise ValueError("external teacher labels forbidden")
    if m.get("source_manifest_file") and sha(pack/m["source_manifest_file"])!=m["source_manifest_sha256"]:
        raise ValueError("source provenance mismatch")
    gates=q.get("gates",{})
    if (q.get("pack_manifest_sha256")!=sha(pack/"manifest.json") or q.get("all_gates_pass") is not True or
        len(gates)!=6 or {k[:2] for k in gates}!={f"D{i}" for i in range(1,7)} or not all(v is True for v in gates.values())):
        raise ValueError("D1–D6 missing or failed")
    a=audit(pack);rows=sum(s["rows"] for s in a["splits"].values())
    if rows<minimum or any(s["rows"]<=0 for s in a["splits"].values()):raise ValueError("pack too small")
    return a


def check_opening_overlap(pack, opening_paths):
    """Exact network-key test of every traversed benchmark position vs both splits."""
    import chess
    import numpy as np
    import nnue_pack as npk
    keys=set()
    for path in opening_paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):continue
            board=chess.Board()
            keys.add(npk.network_key(npk.pack_board(board,0,1,0)))
            for move in line.split():
                board.push_uci(move)
                keys.add(npk.network_key(npk.pack_board(board,0,1,0)))
    if not keys:raise ValueError("no independent opening positions")
    opening=np.array(sorted(keys),dtype="V25")
    for f in read(pack/"manifest.json")["files"]:
        with (pack/f["file"]).open("rb") as stream:
            while block:=stream.read(32*65536):
                if len(block)%32:raise ValueError("truncated pack")
                rec=np.frombuffer(block,dtype=np.uint8).reshape(-1,32)
                raw=np.empty((len(rec),25),dtype=np.uint8)
                raw[:,:24]=rec[:,:24];raw[:,24]=rec[:,27]
                values=raw.view("V25").ravel()
                idx=np.searchsorted(opening,values)
                ok=idx<len(opening)
                if np.any(opening[idx[ok]]==values[ok]):
                    raise ValueError("benchmark opening overlaps pack: "+f["file"])


def replay_gate(pack,parent_recipe,parent_purpose):
    """Require a hash-bound replay blend for subsequent teacher generations.
    Pilot -> full initial dataset remains a separate experiment.
    """
    if parent_purpose not in ("final","rapid"):
        return
    m=read(pack/"manifest.json")
    if m.get("source_manifest_file")!="replay-source.json":
        raise ValueError("next teacher round requires an audited replay blend")
    r=read(pack/"replay-source.json")
    if (r!=m.get("replay") or r.get("old_manifest_sha256")!=parent_recipe["pack_manifest_sha256"] or
        r.get("old_train_rows",0)<=0 or r.get("new_train_rows",0)<=0):
        raise ValueError("replay source must be the accepted parent's exact training pack")
    total=r["old_train_rows"]+r["new_train_rows"]
    fraction=r["old_train_rows"]/total
    if (not .2<=fraction<=.3 or fraction!=r.get("actual_old_fraction") or
        total!=m["rows"]["train"] or r.get("fresh_validation_rows")!=m["rows"]["validation"]):
        raise ValueError("replay counts or fraction mismatch")


def prepare(a):
    parent=read(a.parent_plan)
    parent_recipe,parent_net,checkpoint,evidence=admitted(parent,a.parent_arm)
    if sha(a.engine)!=parent_recipe.get("engine_sha256"):
        raise ValueError("use the accepted parent engine; approve speed/search changes separately")
    coverage=pack_gate(a.pack,a.qc,a.min_rows)
    replay_gate(a.pack,parent_recipe,parent["purpose"])
    if parent_recipe.get("wdl_lambda",0)>0 and any(s["known_fraction"]!=1 for s in coverage["splits"].values()):
        raise ValueError("WDL recipe needs known results")
    if sha(a.pack/"manifest.json")==parent_recipe["pack_manifest_sha256"]:
        raise ValueError("warm-start round needs a new, frozen pack")
    screen,confirm=opening_keys(a.screen_openings),opening_keys(a.confirm_openings)
    if screen&confirm or min(len(screen),len(confirm))<a.max_pairs:raise ValueError("disjoint opening sets required")
    # Match the exact previously tested openings neither in screening nor confirmation.
    old=set()
    for m in parent["strength_steps"]:
        if m["candidate"]==a.parent_arm:
            old.update(opening_keys(Path(arg(m["argv"],"--openings"))))
    if (screen|confirm)&old:raise ValueError("reserve fresh openings for the next round")
    check_opening_overlap(a.pack,[a.screen_openings,a.confirm_openings])
    if not (a.epochs>=1 and a.epochs<=12 and 0<a.lr<=parent_recipe["lr"] and a.max_pairs>=40 and a.concurrency>=1 and a.nodes>=1000 and a.min_rows>=1):
        raise ValueError("invalid short-round settings")
    a.out.mkdir(parents=True,exist_ok=True)
    name=a.name
    if not re.fullmatch(r"[A-Za-z0-9_-]+",name):raise ValueError("invalid round name")
    recipe=dict(parent_recipe,name=name,epochs=a.epochs,lr=a.lr,
                pack_manifest_sha256=coverage["manifest_sha256"],engine_sha256=sha(a.engine),
                init_checkpoint_sha256=sha(checkpoint))
    # Preserve architecture, QAT, activation, bucket scheme and factorization.
    rp=a.out/"recipe.json";write_frozen(rp,recipe)
    run_dir=a.out/"run";net=run_dir/(name+".bnn")
    py=sys.executable
    cmd=[py,str(TOOLS/"n3_train.py"),"--recipe",str(rp),"--pack",str(a.pack),"--out",str(run_dir),
         "--engine",str(a.engine),"--init-checkpoint",str(checkpoint),"--device","cuda","--threads","1",
         "--owner-approved-gpu","--execute"]
    matches=[]
    for mode,opt,opening in (("nodes",["--nodes",str(a.nodes)],a.screen_openings),("tc",["--tc","10+0.1"],a.confirm_openings)):
        stem=a.out/mode
        m=[py,str(TOOLS/"sprt.py"),"--candidate",str(a.engine),"--baseline",str(a.engine),
           "--cand-opt",f"EvalFile={net}","--base-opt",f"EvalFile={parent_net}","--cand-opt","Hash=128","--base-opt","Hash=128",
           "--cand-opt","Threads=1","--base-opt","Threads=1","--openings",str(opening),
           "--concurrency",str(a.concurrency),"--max-pairs",str(a.max_pairs),"--min-pairs","40",
           "--elo0","0","--elo1","10","--alpha",".05","--beta",".05","--state",str(stem)+".jsonl","--pgn",str(stem)+".pgn",*opt]
        matches.append({"candidate":name,"reference":"parent","mode":mode,"argv":m})
    paths={"pack_manifest":str(a.pack/"manifest.json"),"qc":str(a.qc),"engine":str(a.engine),
           "parent_checkpoint":str(checkpoint),"parent_net":str(parent_net),"parent_plan":str(a.parent_plan),
           "screen_openings":str(a.screen_openings),"confirm_openings":str(a.confirm_openings),
           "trainer":str(TOOLS/"nnue_train.py"),"exporter":str(TOOLS/"nnue_export.py"),"batch_eval":str(TOOLS/"nnue_engine_batch.py"),
           "runner":str(TOOLS/"sprt.py"),"match_audit":str(TOOLS/"audit_match_evidence.py"),"wrapper":str(TOOLS/"n3_train.py")}
    plan=dict(purpose="rapid",name=name,min_rows=a.min_rows,parent_arm=a.parent_arm,parent_evidence=evidence,
              inputs={k:sha(v) for k,v in paths.items()},input_paths=paths,
              gpu_steps=[{"arm":name,"argv":cmd,"recipe_sha256":sha(rp)}],strength_steps=matches)
    write_frozen(a.out/"plan.json",plan)
    print("PLAN ONLY:",a.out/"plan.json")


def execute(a):
    plan=read(a.plan)
    with stage_lock(a.plan.parent):
        for k,path in plan["input_paths"].items():
            if sha(path)!=plan["inputs"][k]:raise ValueError("changed input "+k)
        parent=read(plan["input_paths"]["parent_plan"])
        if admitted(parent,plan["parent_arm"])[3]!=plan["parent_evidence"]:raise ValueError("changed parent evidence")
        pack=Path(plan["input_paths"]["pack_manifest"]).parent
        pack_gate(pack,Path(plan["input_paths"]["qc"]),plan["min_rows"])
        check_opening_overlap(pack,[plan["input_paths"]["screen_openings"],plan["input_paths"]["confirm_openings"]])
        step=plan["gpu_steps"][0];cmd=step["argv"]
        if sha(arg(cmd,"--recipe"))!=step["recipe_sha256"]:raise ValueError("changed recipe")
        if not complete(cmd):
            gpu_idle()
            run([sys.executable,str(TOOLS/"n3_sanity.py"),"--pack",str(pack),"--out",str(a.plan.parent/"sanity.json")],"n3_sanity.py")
            gpu_idle();run(cmd,"n3_train.py")
        if not complete(cmd):raise ValueError("missing training result")
        for m in plan["strength_steps"]:
            c=m["argv"];bind_match(c);run(c,"sprt.py")
            check=frozen_match(c,strict=True)
            if check["decision"]==FAIL or (m["mode"]=="tc" and check["decision"]!=PASS):
                print("NO PROMOTION",check);return
        recipe,net,checkpoint,evidence=admitted(plan,plan["name"])
        # A handoff is not a deployment. Owner supervisor uses a fresh campaign
        # root and new seed, never appends to the previous teacher's source.
        result=dict(teacher_net=str(net),teacher_sha256=sha(net),
                    checkpoint=str(checkpoint),checkpoint_sha256=sha(checkpoint),
                    engine=plan["input_paths"]["engine"],engine_sha256=plan["inputs"]["engine"],
                    plan_sha256=sha(a.plan),evidence=evidence,recipe=recipe)
        write_frozen(a.plan.parent/"teacher-admitted.json",result)
        print("TEACHER ADMITTED",net)


def next_generation(a):
    plan=read(a.plan)
    with stage_lock(a.plan.parent):
        teacher=read(a.plan.parent/"teacher-admitted.json")
        _,net,checkpoint,evidence=admitted(plan,plan["name"])
        if (teacher["plan_sha256"]!=sha(a.plan) or teacher["evidence"]!=evidence or
            teacher["teacher_sha256"]!=sha(net) or teacher["checkpoint_sha256"]!=sha(checkpoint) or
            teacher["engine_sha256"]!=sha(teacher["engine"]) or
            teacher["engine"]!=plan["input_paths"]["engine"] or teacher["teacher_net"]!=str(net)):
            raise ValueError("teacher admission no longer matches evidence")
        previous=[read(p) for p in a.previous_config]
        if a.seed in {x["seed"] for x in previous}:
            raise ValueError("new campaign requires a fresh seed")
        if not (re.fullmatch(r"[a-f0-9]{40}",a.source_commit) and a.games>0 and
                a.workers>0 and a.nodes>0 and 0<a.fast_nodes<a.nodes):
            raise ValueError("invalid generation configuration")
        if any(a.out==p.parent or p.parent in a.out.parents or a.out in p.parent.parents for p in a.previous_config):
            raise ValueError("new campaign must be in a separate directory")
        args=[sys.executable,str(TOOLS/"nnue_datagen_native.py"),"--engine",teacher["engine"],
              "--native",str(a.native),"--eval-file",str(net),"--source-commit",a.source_commit,
              "--out",str(a.out),"--games",str(a.games),"--seed",str(a.seed),"--workers",str(a.workers),
              "--nodes",str(a.nodes),"--fast-nodes",str(a.fast_nodes),"--sample-every","3"]
        frozen={"argv":args,"native_sha256":sha(a.native),"teacher_admission_sha256":sha(a.plan.parent/"teacher-admitted.json"),
                "generator_sha256":sha(TOOLS/"nnue_datagen_native.py"),"data_tool_sha256":sha(TOOLS/"nnue_data.py"),
                "previous_configs":{str(p):sha(p) for p in a.previous_config}}
        handoff=a.plan.parent/"next-generation.json"
        if not handoff.exists() and a.out.exists() and any(a.out.iterdir()):
            raise ValueError("new campaign path already populated")
        write_frozen(handoff,frozen)
        if a.execute:
            if not a.exclusive_resources:raise ValueError("exclusive resource window required")
            run(args,"nnue_datagen_native.py")
        else:print("PLAN ONLY:",handoff)


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    s=sub.add_parser("prepare")
    for key in ("parent-plan","pack","qc","engine","screen-openings","confirm-openings","out"):
        s.add_argument("--"+key,type=lambda x:Path(x).resolve(),required=True)
    s.add_argument("--parent-arm",required=True);s.add_argument("--name",required=True)
    s.add_argument("--min-rows",type=int,default=5_000_000);s.add_argument("--epochs",type=int,default=6)
    s.add_argument("--lr",type=float,default=1e-4);s.add_argument("--nodes",type=int,default=5000)
    s.add_argument("--max-pairs",type=int,default=400);s.add_argument("--concurrency",type=int,default=4)
    r=sub.add_parser("execute");r.add_argument("--plan",type=lambda x:Path(x).resolve(),required=True);r.add_argument("--exclusive-resources",action="store_true")
    g=sub.add_parser("next-generation")
    for key in ("plan","native","out"):
        g.add_argument("--"+key,type=lambda x:Path(x).resolve(),required=True)
    g.add_argument("--previous-config",type=lambda x:Path(x).resolve(),action="append",required=True)
    g.add_argument("--source-commit",required=True);g.add_argument("--seed",type=int,required=True)
    g.add_argument("--games",type=int,required=True);g.add_argument("--workers",type=int,default=8)
    g.add_argument("--nodes",type=int,default=4000);g.add_argument("--fast-nodes",type=int,required=True)
    g.add_argument("--execute",action="store_true");g.add_argument("--exclusive-resources",action="store_true")
    a=p.parse_args()
    if a.action=="prepare":prepare(a)
    elif a.action=="next-generation":next_generation(a)
    elif a.exclusive_resources:execute(a)
    else:p.error("exclusive CPU/GPU resource window required")
if __name__=="__main__":main()
