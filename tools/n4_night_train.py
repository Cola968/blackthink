"""One final 25M H256 QAT training run, without waiting for match preparation.
Run on the owner's CUDA machine only after reserving the GPU and pausing
the existing training watcher (never stop an active training job).
"""
import argparse,json,subprocess,sys,tempfile
from pathlib import Path
from n4_boost_plan import gate,gate_artifacts,sha,write_frozen,engine_preflight,recipes,TARGET
from n4_boost_execute import stage_lock,gpu_idle,complete
TOOLS=Path(__file__).resolve().parent
TESTS=TOOLS.parent/"tests"

def command(*args):
    subprocess.run([sys.executable,*map(str,args)],check=True)

def freeze(pack,quality,engine,net,out,epochs,batch):
    coverage=gate(pack,quality)
    arm="A2-mat-h256-scratch"
    cfg=recipes("selected",epochs,batch,winner=arm)[arm]
    recipe={k:v for k,v in cfg.items() if k!="init"}|{"name":arm,"pack_manifest_sha256":coverage["manifest_sha256"],"engine_sha256":sha(engine)}
    inputs={"pack_manifest":str(pack/"manifest.json"),"quality":str(quality),"engine":str(engine),"n3_net":str(net),
            **gate_artifacts(pack,"final"),**{p:str(TOOLS/p) for p in ("n4_night_train.py","n4_boost_plan.py","n4_boost_execute.py","n3_train.py","nnue_train.py","nnue_export.py","nnue_pack.py","n3_sanity.py","audit_wdl_pack.py","n4_make_recipes.py")}}
    paths={k:sha(v) for k,v in inputs.items()}
    plan={"target_positions":TARGET,"verified_rows":sum(x["rows"] for x in coverage["splits"].values()),
          "wdl_coverage":coverage,"files":inputs,"sha256":paths,"recipe":recipe,"run":str(out/"training")}
    write_frozen(out/"night-plan.json",plan)
    write_frozen(out/"recipe.json",recipe)
    return plan

def verify_inputs(plan):
    for k,v in plan["files"].items():
        if sha(v)!=plan["sha256"][k]:raise ValueError(f"input changed: {k}")

def smoke(out):
    for name in ("test_n4_night_train.py","test_n4_boost_plan.py","test_n4_adjudication.py","test_nnue_train_efficiency.py"):
        command("-m","unittest","discover","-s",TESTS,"-p",name,"-v")
    # Use the actual trainer/QAT/architecture with a disposable fixture, not
    # a surrogate CUDA operation or the production pack.
    with tempfile.TemporaryDirectory(prefix="n4-cuda-smoke-",dir=out) as d:
        d=Path(d);sys.path.insert(0,str(TESTS))
        try:
            from test_nnue_train_efficiency import make_pack
            pack=make_pack(d/"fixture")
        finally:sys.path.pop(0)
        gpu_idle()
        command(TOOLS/"nnue_train.py","--pack",pack,"--out",d/"run",
                "--arch","2","--hidden","256","--bucket-scheme","1",
                "--activation","screlu","--epochs","1","--batch","4",
                "--qat","--save-best","--device","cuda","--owner-approved-gpu","--threads","1")
        if not (d/"run"/"best.pt").is_file():raise RuntimeError("CUDA smoke checkpoint missing")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("pack","quality-report","engine","n3-net","out"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--epochs",type=int,default=40);p.add_argument("--batch",type=int,default=16384)
    p.add_argument("--execute",action="store_true")
    p.add_argument("--exclusive-resources",action="store_true",help="operator has verified the production watcher and all other trainers are stopped; no active job was interrupted")
    a=p.parse_args()
    if a.execute and not a.exclusive_resources:p.error("exclusive local resource window required")
    for k,v in vars(a).items():
        if isinstance(v,Path):setattr(a,k,v.resolve())
    if a.out==a.pack or a.pack in a.out.parents or a.out in a.pack.parents:
        p.error("separate output directory outside the pack required")
    a.out.mkdir(parents=True,exist_ok=True)
    with stage_lock(a.out):
        plan=freeze(a.pack,a.quality_report,a.engine,a.n3_net,a.out,a.epochs,a.batch)
        print(json.dumps({"verified_rows":plan["verified_rows"],"wdl":plan["wdl_coverage"],"recipe":plan["recipe"]},indent=2),flush=True)
        cmd=[sys.executable,str(TOOLS/"n3_train.py"),"--recipe",str(a.out/"recipe.json"),"--pack",str(a.pack),
             "--out",str(a.out/"training"),"--engine",str(a.engine),"--device","cuda","--threads","1","--owner-approved-gpu","--execute"]
        if not a.execute:
            print("PLAN ONLY; no GPU process started.");return
        verify_inputs(plan)
        if complete(cmd):print("Verified completed run; no duplicate training.");return
        gpu_idle();engine_preflight(a.engine,a.n3_net)
        command(TOOLS/"nnue_pack.py","verify","--pack",a.pack)
        command(TOOLS/"n3_sanity.py","--pack",a.pack,"--out",a.out/"sanity.json")
        smoke(a.out)
        gpu_idle();verify_inputs(plan)
        print("Starting final 25M training, then verified export (no SPRT prerequisite).",flush=True)
        subprocess.run(cmd,check=True)
        if not complete(cmd):raise RuntimeError("missing final training report")
        print("Final training/export verified; independent strength tests still required.",flush=True)
if __name__=="__main__":main()
