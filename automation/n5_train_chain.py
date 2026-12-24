#!/usr/bin/env python3
"""N5 capacity experiment: train an A2 net of the given hidden size from scratch with the exact N4 recipe on the same 25M own-label pack, then export.
usage: n5_train_chain.py NAME HIDDEN [EPOCHS] [ARCH 2|3]   (GPU only; restartable: trainer resumes from the run directory)"""
import subprocess, sys, time
from pathlib import Path
WORK = Path(__file__).resolve().parents[2]; CAMP = WORK / "blackthink-n4-fast-v5-2026-12-09"; TOOLS = Path(__file__).resolve().parents[1] / "tools"
PY = WORK / "pytorch-v05-cu132/Scripts/python.exe"
name, hidden = sys.argv[1], sys.argv[2]; epochs = sys.argv[3] if len(sys.argv) > 3 else "40"; arch = sys.argv[4] if len(sys.argv) > 4 else "2"
OUT = WORK / "n5-experiments" / name; OUT.mkdir(parents=True, exist_ok=True)
def log(m): (OUT / "chain.log").open("a").write(time.strftime("%H:%M:%S ") + m + "\n")
pack = CAMP / "d2clean-v1" / "pack"   # same pack as N4 (manifest sha 479e428c...)
cmd = [str(PY), str(TOOLS / "nnue_train.py"), "--pack", str(pack), "--out", str(OUT / "run"), "--arch", arch, "--hidden", hidden, "--bucket-scheme", "1",
       "--activation", "screlu", "--epochs", epochs, "--batch", "16384", "--lr", "1e-3", "--lr-final-ratio", "0.01", "--weight-decay", "0.1",
       "--wdl-lambda", "0", "--qat", "--save-best", "--seed", "2", "--device", "cuda", "--owner-approved-gpu", "--threads", "2"]
log("train start " + " ".join(cmd[2:]))
with (OUT / "train.log").open("a") as f: rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
log(f"train rc={rc}")
if rc == 0:
    eng = WORK / ("bt-v5-a3/out/bt-v5a3-static.exe" if arch == "3" else "bt-v5-clean/out/bt-v5-static.exe")
    r = subprocess.run([str(PY), str(TOOLS / "nnue_export.py"), "--run", str(OUT / "run"), "--pack", str(pack), "--out", str(OUT / f"{name}.bnn"),
                        "--report", str(OUT / f"{name}-export.json"), "--engine", str(eng), "--checkpoint", "checkpoint.pt"], capture_output=True, text=True)
    (OUT / "export.log").write_text(r.stdout + r.stderr, encoding="utf-8"); log(f"export rc={r.returncode}")

