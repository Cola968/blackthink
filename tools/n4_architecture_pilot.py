#!/usr/bin/env python3
"""Restart-safe, one-GPU learning-curve pilot for BT-A1/A2 on an already-QC'd own pack.

This compares training mechanics and held-out loss only; it is not a strength gate.
Each arm is hash-bound, uses the same pack and validation split, and is exported
through the engine's Q3 check before it is marked complete.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from n4_campaign import atomic_text, campaign_lock

TOOLS = Path(__file__).resolve().parent
ARMS = {
    "A1-H128-scratch": dict(hidden=128, arch=1, scheme=0, lr=1e-3),
    "A2-H128-king-scratch": dict(hidden=128, arch=2, scheme=0, lr=1e-3),
    "A2-H128-material-scratch": dict(hidden=128, arch=2, scheme=1, lr=1e-3),
    "A2-H128-teacher-widen": dict(hidden=128, arch=2, scheme=0, lr=1e-4, warm=True),
    "A2-H128-teacher-widen-lr3e-4": dict(hidden=128, arch=2, scheme=0, lr=3e-4, warm=True),
    "A2-H256-scratch": dict(hidden=256, arch=2, scheme=0, lr=1e-3),
    "A2-H512-scratch": dict(hidden=512, arch=2, scheme=0, lr=1e-3),
}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def event(path, rec):
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"utc": time.strftime("%FT%TZ", time.gmtime()), **rec}, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def check_gpu_idle():
    q = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader"],
                       capture_output=True, text=True, timeout=15)
    if q.returncode:
        raise SystemExit("NVIDIA process preflight failed; refusing to acquire the GPU")
    # On Windows WDDM, nvidia-smi reports desktop/browser rendering contexts in
    # this table too. Reject training-like contexts, not every C+G display client.
    busy = [line for line in q.stdout.splitlines()
            if any(word in line.lower() for word in ("python", "torch", "train", "nnue", "blackthink", "cuda"))]
    util = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                          capture_output=True, text=True, timeout=15)
    if util.returncode:
        raise SystemExit("NVIDIA utilization preflight failed; refusing to acquire the GPU")
    try:
        utilization = max(int(x.strip()) for x in util.stdout.splitlines() if x.strip())
    except ValueError as exc:
        raise SystemExit("NVIDIA utilization could not be parsed; refusing to acquire the GPU") from exc
    if busy or utilization > 5:
        raise SystemExit("GPU compute job is present or utilization is above 5%; refusing a second GPU job: " +
                         ("; ".join(busy) if busy else f"{utilization}% utilization"))


def run_logged(cmd, logfile, env):
    print("$ " + subprocess.list2cmdline([str(x) for x in cmd]), flush=True)
    logfile.parent.mkdir(parents=True, exist_ok=True)
    with logfile.open("a", encoding="utf-8", buffering=1) as f:
        p = subprocess.Popen([str(x) for x in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace", env=env)
        for line in p.stdout:
            print(line, end="", flush=True)
            f.write(line)
            f.flush()
        rc = p.wait()
        os.fsync(f.fileno())
    if rc:
        raise SystemExit(f"command failed ({rc}); see {logfile}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack", required=True, type=Path)
    p.add_argument("--engine", required=True, type=Path)
    p.add_argument("--init-checkpoint", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--runtime-dir", required=True, type=Path,
                   help="directory containing the LLVM-MinGW runtime DLLs used by the engine")
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--train-shard-limit", type=int, default=1)
    p.add_argument("--batch", type=int, default=16384)
    p.add_argument("--arms", nargs="*", choices=tuple(ARMS),
                   help="subset of architecture arms; the exact selection is frozen in pilot-config.json")
    p.add_argument("--owner-approved-gpu", action="store_true")
    a = p.parse_args()
    if not a.owner_approved_gpu:
        raise SystemExit("GPU training requires the owner's explicit approval")
    for path in (a.pack / "manifest.json", a.engine, a.init_checkpoint):
        if not path.is_file():
            raise SystemExit(f"required input missing: {path}")
    if not a.runtime_dir.is_dir():
        raise SystemExit(f"engine runtime directory missing: {a.runtime_dir}")
    a.out.mkdir(parents=True, exist_ok=True)
    selected_arms = {name: ARMS[name] for name in (a.arms or ARMS.keys())}
    cfg = {"kind": "exploratory-learning-curve-only", "pack_manifest_sha256": sha(a.pack / "manifest.json"),
           "engine_sha256": sha(a.engine), "n3_init_checkpoint_sha256": sha(a.init_checkpoint),
           "epochs": a.epochs, "train_shard_limit": a.train_shard_limit, "batch": a.batch,
           "qat": True, "wdl_lambda": 0.0, "seed": 2, "weight_decay": 0.1,
           "validation": "complete frozen N3 validation split", "gpu_processes": 1,
           "arms": selected_arms}
    cfg_path = a.out / "pilot-config.json"
    serialized = json.dumps(cfg, sort_keys=True, indent=2) + "\n"
    if cfg_path.exists() and cfg_path.read_text(encoding="utf-8") != serialized:
        raise SystemExit("pilot config differs from this run; refusing to reuse its checkpoints")
    if not cfg_path.exists():
        atomic_text(cfg_path, serialized)
    events = a.out / "events.jsonl"
    lockroot = a.out / "state"
    lockroot.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    env["PYTHONUTF8"] = "1"
    env["PATH"] = str(a.runtime_dir.resolve()) + os.pathsep + env.get("PATH", "")
    with campaign_lock(lockroot):
        for name, recipe in selected_arms.items():
            arm = a.out / name
            manifest = arm / "pilot-result.json"
            net = arm / f"{name}.bnn"
            if manifest.exists():
                result = json.loads(manifest.read_text(encoding="utf-8"))
                if result.get("net_sha256") != sha(net) or result.get("config_sha256") != sha(arm / "config.json"):
                    raise SystemExit(f"completed arm was modified: {name}")
                print(f"SKIP verified {name}", flush=True)
                continue
            arm.mkdir(parents=True, exist_ok=True)
            cmd = [sys.executable, TOOLS / "nnue_train.py", "--pack", a.pack, "--out", arm,
                   "--hidden", recipe["hidden"], "--arch", recipe["arch"], "--bucket-scheme", recipe["scheme"],
                   "--epochs", a.epochs, "--batch", a.batch, "--lr", recipe["lr"], "--lr-final-ratio", 0.01,
                   "--weight-decay", 0.1, "--wdl-lambda", 0.0, "--seed", 2, "--device", "cuda", "--threads", 1,
                   "--train-shard-limit", a.train_shard_limit, "--log-every", 10, "--checkpoint-every", 50,
                   "--qat", "--save-best", "--owner-approved-gpu"]
            if recipe.get("warm"):
                cmd.extend(["--init-checkpoint", a.init_checkpoint])
            event(events, {"stage": "train-start", "arm": name, "recipe": recipe})
            check_gpu_idle()
            run_logged(cmd, arm / "train.log", env)
            export = [sys.executable, TOOLS / "nnue_export.py", "--run", arm, "--pack", a.pack,
                      "--out", net, "--report", arm / "export.json", "--engine", a.engine, "--checkpoint", "best.pt"]
            event(events, {"stage": "export-start", "arm": name})
            run_logged(export, arm / "export.log", env)
            report = json.loads((arm / "export.json").read_text(encoding="utf-8"))
            if report["engine_cross_check"]["mismatches"] != 0 or report["fidelity_export_grid"]["max_abs_cp"] > 1.1:
                raise SystemExit(f"Q3 validation failed for {name}")
            result = {"arm": name, "recipe": recipe, "pilot_config_sha256": sha(cfg_path),
                      "config_sha256": sha(arm / "config.json"), "checkpoint_sha256": sha(arm / "best.pt"),
                      "net_sha256": sha(net), "export_report_sha256": sha(arm / "export.json"),
                      "validation_loss": json.loads((arm / "metrics.jsonl").read_text(encoding="utf-8").splitlines()[-1])["val_loss"],
                      "claim": "exploratory held-out loss and throughput only; no strength promotion"}
            atomic_text(manifest, json.dumps(result, sort_keys=True, indent=2) + "\n")
            event(events, {"stage": "arm-complete", "arm": name, "net_sha256": result["net_sha256"],
                           "validation_loss": result["validation_loss"]})
        atomic_text(a.out / "pilot-complete.json", json.dumps({"config_sha256": sha(cfg_path), "completed_utc": time.strftime("%FT%TZ", time.gmtime())}, indent=2) + "\n")
        print("N4 learning-curve pilot complete; results are not strength claims", flush=True)


if __name__ == "__main__":
    main()
