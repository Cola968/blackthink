#!/usr/bin/env python3
"""Run the frozen N6-A0/B0 CUDA sequence after N5.1 CPU ownership ends.
Requires a verified native-label pack, WDL15 checkpoint, actual N6 engine.
Default is a dry run. No deployment, no time-SPRT, no automatic CPU claim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def commands(pack, checkpoint, engine, out):
    py = sys.executable
    def tool(name, *args):
        return [py, str(ROOT / "tools" / name), *map(str, args)]
    wide = out / "WDL15-H512-init.pt"
    result = [tool("n6_widen_nnue.py", "--source", checkpoint, "--out", wide,
                   "--hidden", 512, "--seed", 6)]
    for name, width, init in (("A0",256,checkpoint),("B0",512,wide)):
        run = out / name
        result.append(tool("nnue_train.py", "--pack", pack, "--out", run,
            "--hidden", width, "--arch", 2, "--bucket-scheme", 1,
            "--init-checkpoint", init, "--epochs", 2, "--batch", 8192,
            "--lr", "3e-5", "--lr-final-ratio", "0.1", "--wdl-lambda", 0,
            "--qat", "--seed", 6, "--device", "cuda", "--owner-approved-gpu",
            "--threads", 4, "--stream-chunk-rows", 262144,
            "--checkpoint-every", 100, "--save-best"))
    for name in ("A0","B0"):
        result.append(tool("nnue_export.py", "--run", out/name,
            "--pack", pack,"--checkpoint","best.pt","--engine",engine,
            "--out",out/(name+".bnn"),"--report",out/(name+"-q3.json")))
    return result


def preflight(a):
    for p,h in ((a.checkpoint,a.checkpoint_sha), (a.engine,a.engine_sha),
                (a.pack/"manifest.json",a.pack_sha)):
        if sha(p)!=h.lower():
            raise ValueError(f"Hash mismatch: {p}")
    m=json.loads((a.pack/"manifest.json").read_text())
    if (m.get("status")!="pure-teacher experimental, not externally accepted"
        or m.get("old_validation_used") is not False
        or m.get("recommended_wdl_lambda") != 0
        or m.get("input_rows") != 2250000
        or m.get("network_duplicate_keys") != 0
        or m.get("train_validation_game_overlap") != 0):
        raise ValueError("Not the verified 2.25M native-score N6 pack")
    for e in m["files"]:
        p=a.pack/e["file"]
        if p.stat().st_size != e["rows"]*32 or sha(p)!=e["sha256"]:
            raise ValueError(f"Invalid shard: {p}")
    if a.out.exists():
        raise FileExistsError("Use a new campaign directory; preserve previous checkpoints")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("pack","checkpoint","engine","out"):
        p.add_argument("--"+name,type=lambda s:Path(s).resolve(),required=True)
    for name in ("pack-sha","checkpoint-sha","engine-sha"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--execute",action="store_true")
    p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    p.add_argument("--owner-approved-gpu",action="store_true")
    a=p.parse_args()
    plan=commands(a.pack,a.checkpoint,a.engine,a.out)
    if not a.execute:
        print(json.dumps({"execute":False,"commands":plan},indent=2))
        return
    if not (a.exclusive_cpu_confirmed and a.owner_approved_gpu):
        p.error("Wait for SPRT completion, confirm exclusive CPU and approval for GPU")
    preflight(a)
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable; do not silently use CPU")
    # Keep one local status file and all previous outputs on any failure.
    a.out.mkdir(parents=True,exist_ok=False)
    status={"state":"running","pack_sha256":a.pack_sha,"checkpoint_sha256":a.checkpoint_sha,
            "engine_sha256":a.engine_sha,"completed":[],"commands":plan}
    status_path=a.out/"launch-status.json"
    def save():
        # This is a progress report, never a resume cursor.
        status_path.write_text(json.dumps(status,indent=2)+"\n",encoding="utf-8")
    save()
    try:
        # Official checkpoint converter tests run in the actual PyTorch environment.
        subprocess.run([sys.executable,str(ROOT/"tests/test_n6_widen.py")],cwd=ROOT,check=True)
        for i,cmd in enumerate(plan):
            status["current_step"]=i
            save()
            subprocess.run(cmd,cwd=ROOT,check=True)
            status["completed"].append(i)
            save()
        q3={}
        for name in ("A0","B0"):
            r=json.loads((a.out/(name+"-q3.json")).read_text())
            q3[name]=(r["q3_gates"]["Q3_FID_max_abs_cp_le_1.1"] is True
                      and r["engine_cross_check"]["mismatches"]==0
                      and r["engine_cross_check"]["positions"]>0
                      and r["file_sha256"]==sha(a.out/(name+".bnn")))
        status["q3_pass"]=q3
        status["state"]="exports_checked" if all(q3.values()) else "q3_failed"
        save()
    except BaseException as e:
        status["state"]="stopped"
        status["error"]=str(e)
        save()
        raise
    print(json.dumps({"state":status["state"],"q3_pass":q3,"release_approved":False}))
    if not all(q3.values()):
        raise SystemExit(1)


if __name__=="__main__":
    main()
