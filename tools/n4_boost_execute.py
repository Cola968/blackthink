"""Execute one frozen N4 experiment arm, not a production watcher.
Use with owner-local exclusive CPU/GPU resource coordination. No polling/restarts.
"""
import argparse,json,subprocess,sys,os,contextlib
from pathlib import Path
from n4_boost_plan import sha,gate,write_frozen
from sprt import load_state,valid_adjudication_state,ordered_decision
TOOLS=Path(__file__).resolve().parent
def arg(cmd,flag):
    return cmd[cmd.index(flag)+1]
def verified_inputs(plan):
    for k,path in plan["input_paths"].items():
        if sha(path)!=plan["inputs"][k]:raise ValueError(f"input changed: {k}")
    gate(Path(plan["input_paths"]["pack_manifest"]).parent,Path(plan["input_paths"]["quality_report"]),plan["target_positions"],purpose=plan["purpose"])
def trusted_command(cmd,name):
    if Path(cmd[1]).resolve()!=TOOLS/name:raise ValueError("unexpected tool path")
    return [sys.executable,*cmd[1:]]
def run(cmd,name):
    subprocess.run(trusted_command(cmd,name),check=True)
def gpu_idle():
    result=subprocess.run(["nvidia-smi","--query-compute-apps=pid,process_name","--format=csv,noheader"],
                          capture_output=True,text=True,check=True,timeout=15)
    jobs=[line for line in result.stdout.splitlines() if any(x in line.lower() for x in ("python","torch","train","nnue","cuda","blackthink"))]
    util=subprocess.run(["nvidia-smi","--query-gpu=utilization.gpu","--format=csv,noheader,nounits"],
                        capture_output=True,text=True,check=True,timeout=15)
    usage=[int(x.strip()) for x in util.stdout.splitlines() if x.strip()]
    if jobs or not usage or max(usage)>5:raise RuntimeError("GPU busy or unknown; do not start a second trainer")
def complete(cmd):
    out=Path(arg(cmd,"--out"));report=out/"n3-run-report.json"
    if not report.exists():return False
    r=json.loads(report.read_text());recipe=json.loads(Path(arg(cmd,"--recipe")).read_text())
    if r.get("recipe")!=recipe:raise ValueError("completed recipe mismatch")
    for path,key in ((out/(recipe["name"]+".bnn"),"net_sha256"),(out/"best.pt","best_checkpoint_sha256"),(out/"config.json","config_sha256")):
        if sha(path)!=r.get(key):raise ValueError("completed training output changed")
    return True
def bind_match(cmd):
    state=Path(arg(cmd,"--state"))
    identity=state.with_suffix(".input.json")
    nets=[x.split("=",1)[1] for x in cmd if x.startswith("EvalFile=")]
    record={"argv":cmd,"candidate_net_sha256":sha(nets[0]),"baseline_net_sha256":sha(nets[1]),
            "engine_sha256":sha(arg(cmd,"--candidate")),"baseline_engine_sha256":sha(arg(cmd,"--baseline")),"opening_sha256":sha(arg(cmd,"--openings")),
            "sprt_sha256":sha(cmd[1])}
    if state.exists() and not identity.exists():raise ValueError("unbound existing match state")
    write_frozen(identity,record)
@contextlib.contextmanager
def stage_lock(root):
    with (root/".boost.lock").open("a+b") as f:
        if f.tell()==0:f.write(b"0");f.flush()
        f.seek(0)
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            f.seek(0)
            if os.name=="nt":msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f,fcntl.LOCK_UN)
def result(cmd):
    state=Path(arg(cmd,"--state"));records,dropped=load_state(str(state))
    if dropped or not valid_adjudication_state(records):raise ValueError("invalid match state")
    decision=ordered_decision({i:r["penta"] for i,r in records.items()},0,10,.05,.05,40)
    forfeits=sum(len(r["forfeits"]) for r in records.values())
    return {"decision":decision[0],"pairs":len(records),"forfeits":forfeits,"state_sha256":sha(state) if state.exists() else None}
def resource_window(phase, exclusive_resources, exclusive_gpu):
    return exclusive_resources or (phase == "train" and exclusive_gpu)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan",required=True,type=Path);p.add_argument("--arm",required=True)
    p.add_argument("--phase",required=True,choices=("train","nps","screen","confirm","bridge"))
    p.add_argument("--exclusive-resources",action="store_true",help="operator has stopped other GPU/CPU timing jobs and bot, including production watcher before this separate experiment")
    p.add_argument("--exclusive-gpu",action="store_true",help="train phase only: operator reserves GPU against all other jobs and watchers; CPU datagen may continue")
    a=p.parse_args()
    if not resource_window(a.phase,a.exclusive_resources,a.exclusive_gpu):p.error("exclusive local resource window required (GPU-only permitted for train)")
    with stage_lock(a.plan.resolve().parent.parent):execute(a)
def execute(a):
    plan=json.loads(a.plan.read_text());verified_inputs(plan)
    if a.phase=="bridge":
        if a.arm!="N3-bridge":raise ValueError("bridge is N3-bridge only")
        run(plan["bridge"]["nps"],"n4_nps.py")
        c=plan["bridge"]["match"];bind_match(c);run(c,"sprt.py");print(json.dumps(result(c)));return
    step=next(x for x in plan["gpu_steps"] if x["arm"]==a.arm)
    cmd=step["argv"]
    if sha(arg(cmd,"--recipe"))!=step["recipe_sha256"]:raise ValueError("recipe changed")
    if a.phase=="train":
        if complete(cmd):print("verified completed training arm; no duplicate GPU job");return
        gpu_idle()
        for c,name in zip(plan["preflight"],("nnue_pack.py","n3_sanity.py")):run(c,name)
        gpu_idle();run(cmd,"n3_train.py")
        if not complete(cmd):raise RuntimeError("training output missing")
        return
    if not complete(cmd):raise RuntimeError("train/export arm first")
    if a.phase in ("nps","screen"):
        for n in plan["nps_steps"]:
            if n["candidate"]!=a.arm:continue
            if n["reference"]!="N3":
                peer=next(x for x in plan["gpu_steps"] if x["arm"]==n["reference"])
                if not complete(peer["argv"]):raise RuntimeError("reference arm not trained/exported")
            run(n["argv"],"n4_nps.py")
        if a.phase=="nps":return
    mode="nodes" if a.phase=="screen" else "tc"
    match=[x for x in plan["strength_steps"] if x["candidate"]==a.arm and x["mode"]==mode]
    for m in match:
        c=m["argv"];base=m["reference"]
        if base!="N3":
            peer=next(x for x in plan["gpu_steps"] if x["arm"]==base)
            if not complete(peer["argv"]):raise RuntimeError("reference arm not trained/exported")
        if mode=="tc":
            screen=next(x["argv"] for x in plan["strength_steps"] if x["candidate"]==a.arm and x["reference"]==base and x["mode"]=="nodes")
            bind_match(screen);screening=result(screen)
            if screening["decision"]=="H0 accepted (FAIL)" or screening["forfeits"]:
                print("screen failed: skip",base);continue
            if screening["decision"]=="INCONCLUSIVE" and screening["pairs"]<int(arg(screen,"--max-pairs")):raise RuntimeError("finish screen first")
        bind_match(c);run(c,"sprt.py")
        print(json.dumps({"candidate":a.arm,"reference":base,"mode":mode,**result(c)}))
if __name__=="__main__":main()
