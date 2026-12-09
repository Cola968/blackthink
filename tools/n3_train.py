#!/usr/bin/env python3
"""Frozen N3 training + export run for the owner's GPU (docs/V0.5/N3-GPU-RUN.md). PLAN mode by default: verifies every input hash and prints the
exact commands; nothing is trained. `--execute` runs them in order (sequential, one GPU process at a time; resumable: rerun the same command).
The GPU is only used with `--owner-approved-gpu` (the trainer enforces it as well).

  python tools/n3_train.py --recipe recipe.json --pack PACK_DIR --init-checkpoint N2_best_checkpoint.pt --out RUN_DIR \
        --engine blackthink[.exe] --device cuda --owner-approved-gpu [--execute]

recipe.json (frozen by the plan/amendment, hashes mandatory):
  {"name": "N3-A", "hidden": 128, "batch": 16384, "epochs": 40, "lr": 1e-4, "lr_final_ratio": 0.01, "weight_decay": 0.1, "seed": 2, "qat": true,
   "wdl_lambda": 0.0, "pack_manifest_sha256": "...", "init_checkpoint_sha256": "...", "engine_sha256": "..."}
Steps: (1) `nnue_pack.py verify`, (2) hash checks, (3) `nnue_train.py ... --save-best --init-checkpoint`, (4) `nnue_export.py --checkpoint best.pt --engine` (Q1/Q2/Q3 v2:
FID <= 1.1 cp, DMG vs the integer MSE; engine cross-check), (5) writes `<out>/n3-run-report.json` with the hashes of net, checkpoint, config. A mismatch of any
hash stops before training.
"""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--recipe", required=True, type=Path)
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--init-checkpoint", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--owner-approved-gpu", action="store_true")
    ap.add_argument("--execute", action="store_true", help="run the steps (default: plan only)")
    a = ap.parse_args()
    r = json.loads(a.recipe.read_text())
    for key in ("name", "hidden", "batch", "epochs", "lr", "lr_final_ratio", "weight_decay", "seed", "qat", "wdl_lambda", "pack_manifest_sha256"):
        if key not in r:
            sys.exit(f"recipe lacks {key}")
    if a.device.startswith("cuda") and not a.owner_approved_gpu:
        sys.exit("GPU use needs --owner-approved-gpu (owner's explicit go-ahead)")
    problems = []
    if sha256(a.pack / "manifest.json") != r["pack_manifest_sha256"]:
        problems.append("pack manifest hash differs from the recipe")
    if r.get("init_checkpoint_sha256") and (not a.init_checkpoint or sha256(a.init_checkpoint) != r["init_checkpoint_sha256"]):
        problems.append("init checkpoint missing or hash differs from the recipe")
    if r.get("engine_sha256") and sha256(a.engine) != r["engine_sha256"]:
        problems.append("engine hash differs from the recipe")
    if problems:
        sys.exit("refusing: " + "; ".join(problems))
    py = sys.executable
    train = [py, str(TOOLS / "nnue_train.py"), "--pack", str(a.pack), "--out", str(a.out), "--hidden", str(r["hidden"]), "--batch", str(r["batch"]),
             "--epochs", str(r["epochs"]), "--lr", str(r["lr"]), "--lr-final-ratio", str(r["lr_final_ratio"]), "--weight-decay", str(r["weight_decay"]),
             "--wdl-lambda", str(r["wdl_lambda"]), "--seed", str(r["seed"]), "--device", a.device, "--threads", str(a.threads), "--save-best"]
    if int(r.get("arch", 1)) >= 2:  # BT-A2 (N4): king buckets, optional material output buckets; BT-A3 (N5): + pawn-structure features
        train += ["--arch", str(int(r["arch"])), "--bucket-scheme", str(int(r.get("bucket_scheme", 0))), "--activation", "pairwise" if int(r.get("activation", 1)) == 2 else "screlu"]
        if r.get("factorize"):
            train += ["--factorize"]
    if r["qat"]:
        train.append("--qat")
    if a.init_checkpoint:
        train += ["--init-checkpoint", str(a.init_checkpoint)]
    if a.owner_approved_gpu:
        train.append("--owner-approved-gpu")
    export = [py, str(TOOLS / "nnue_export.py"), "--run", str(a.out), "--pack", str(a.pack), "--out", str(a.out / f"{r['name']}.bnn"),
              "--report", str(a.out / f"{r['name']}-export.json"), "--engine", str(a.engine), "--checkpoint", "best.pt"]
    verify = [py, str(TOOLS / "nnue_pack.py"), "verify", "--pack", str(a.pack)]
    steps = [("verify pack", verify), ("train", train), ("export + Q1-Q3", export)]
    for name, cmd in steps:
        print(f"[{name}] " + " ".join(cmd))
    if not a.execute:
        print("PLAN ONLY (add --execute to run)")
        return
    a.out.mkdir(parents=True, exist_ok=True)
    for name, cmd in steps:
        print(f"== {name}", flush=True)
        if subprocess.call(cmd):
            sys.exit(f"step failed: {name}")
    net = a.out / f"{r['name']}.bnn"
    report = {"recipe": r, "net": str(net), "net_sha256": sha256(net), "best_checkpoint_sha256": sha256(a.out / "best.pt"),
              "config_sha256": sha256(a.out / "config.json"), "export_report": json.loads((a.out / f"{r['name']}-export.json").read_text())}
    (a.out / "n3-run-report.json").write_text(json.dumps(report, indent=1, sort_keys=True))
    print("net sha256", report["net_sha256"])


if __name__ == "__main__":
    main()
