"""Owner-local GPU A/B pilot for the exact decoded tensor cache.
Use a fresh output directory and short, architecture-identical recipe.
No promotion or deployment. Timing includes loading, validation and checkpoints.
"""
import argparse,json,subprocess,sys,time
from pathlib import Path

def identical(a,b,torch):
    if isinstance(a,torch.Tensor):
        return isinstance(b,torch.Tensor) and a.dtype==b.dtype and a.shape==b.shape and torch.equal(a,b)
    if type(a)!=type(b):return False
    if isinstance(a,dict):return a.keys()==b.keys() and all(identical(a[k],b[k],torch) for k in a)
    if isinstance(a,(tuple,list)):return len(a)==len(b) and all(identical(x,y,torch) for x,y in zip(a,b))
    return a==b

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--exclusive-resources",action="store_true")
    p.add_argument("--owner-approved-gpu",action="store_true")
    p.add_argument("--cache-mode",choices=("validation","all","compact-validation","compact-all"),required=True)
    p.add_argument("trainer_args",nargs=argparse.REMAINDER)
    a=p.parse_args()
    if not(a.exclusive_resources and a.owner_approved_gpu):
        p.error("requires owner-confirmed idle exclusive GPU and CPU window")
    args=a.trainer_args
    if args and args[0]=="--":args=args[1:]
    forbidden={"--pack","--out","--device","--decoded-cache","--owner-approved-gpu",
        "--stop-after-steps","--fused-adamw","--device-permutation","--profile-memory"}
    if any(x.split("=")[0] in forbidden for x in args):p.error("conflicting trainer options")
    if "--epochs" not in args or "--batch" not in args:p.error("explicit short epochs and batch required")
    if not 1<=int(args[args.index("--epochs")+1])<=3:p.error("pilot must be 1–3 epochs")
    import torch
    if not torch.cuda.is_available():p.error("CUDA unavailable")
    a.out.mkdir(parents=True,exist_ok=False)
    trainer=Path(__file__).with_name("nnue_train.py")
    results={}
    states={}
    for mode in ("none",a.cache_mode):
        out=a.out/mode
        cmd=[sys.executable,str(trainer),"--pack",str(a.pack.resolve()),"--out",str(out.resolve()),
             "--device","cuda","--owner-approved-gpu","--decoded-cache",mode,"--profile-memory",*args]
        start=time.perf_counter()
        with (a.out/(mode+".log")).open("w") as log:
            result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,text=True)
        if result.returncode:raise RuntimeError(f"{mode} failed; see {mode}.log")
        elapsed=time.perf_counter()-start
        state=torch.load(out/"checkpoint.pt",map_location="cpu",weights_only=True)
        metrics=[json.loads(line) for line in (out/"metrics.jsonl").read_text().splitlines()]
        val=[row["val_loss"] for row in metrics if "val_loss" in row]
        memory=[row for row in metrics if "peak_cuda_allocated_bytes" in row]
        if len(memory)!=1:raise RuntimeError("missing completed-run CUDA memory report")
        states[mode]=state
        results[mode]={"wall_s":elapsed,"steps":state["step"],"validation":val,**memory[0]}
    a0=states["none"];a1=states[a.cache_mode]
    c0=dict(a0["config"]);c1=dict(a1["config"]);c1.pop("decoded_cache",None)
    parity=(c0==c1 and a0["step"]==a1["step"] and
            identical(a0["model"],a1["model"],torch) and
            identical(a0["optimizer"],a1["optimizer"],torch) and
            results["none"]["validation"]==results[a.cache_mode]["validation"])
    report={"results":results,"exact_checkpoint_and_validation_parity":parity,
        "wall_speed_ratio":results["none"]["wall_s"]/results[a.cache_mode]["wall_s"],
        "note":"one isolated A/B pilot; repeat AB/BA before adoption; no Elo claim"}
    (a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    if not parity:raise SystemExit("parity failed; do not adopt")
if __name__=="__main__":main()
