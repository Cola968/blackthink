#!/usr/bin/env python3
"""Freeze and sequentially execute a controlled WDL target ablation.

Designed for Codex's warm-start trainer (nnue-v05-windows). The only
training parameter changed relative to the archived recipe is wdl-lambda.
Compare the *final* checkpoints at equal training steps; the best mixed
validation losses are not comparable across different lambdas.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

ARMS = (("wdl000", 0.0), ("wdl010", 0.1), ("wdl025", 0.25))
KEYS = ("hidden", "seed", "batch", "epochs", "lr", "lr_final_ratio", "weight_decay")


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def manifest(path):
    m = read(path / "manifest.json")
    if m.get("format") != "BTDATA1" or m.get("record_bytes") != 32:
        raise ValueError("expected BTDATA1 pack")
    counts = {"train": 0, "validation": 0}
    names = set()
    for f in m["files"]:
        name, split, n = f["file"], f["split"], f["rows"]
        if Path(name).name != name or name in names or split not in counts or type(n) is not int or n <= 0:
            raise ValueError("invalid shard record")
        names.add(name)
        p = path / name
        if p.stat().st_size != 32 * n or sha(p) != f["sha256"]:
            raise ValueError(f"shard integrity failure: {name}")
        counts[split] += n
    if {p.name for p in path.glob("*.btd")} != names:
        raise ValueError("extra or missing shard")
    if counts != m["rows"] or min(counts.values()) <= 0:
        raise ValueError("invalid pack row totals")
    return counts


def make_plan(args):
    recipe = read(args.recipe)
    if recipe.get("arch") != "BT-A1" or recipe.get("qat") is not True or recipe.get("residual", False):
        raise ValueError("expected the archived non-residual BT-A1 QAT recipe")
    if recipe.get("train_shard_limit", 0) != 0:
        raise ValueError("reference recipe must use the full training pack")
    pack_hash = sha(args.pack / "manifest.json")
    init_hash = sha(args.init_checkpoint)
    if recipe.get("pack_manifest_sha256") != pack_hash:
        raise ValueError("recipe does not match pack manifest")
    if recipe.get("init_checkpoint_sha256") != init_hash:
        raise ValueError("recipe does not match initial checkpoint")
    for k in ("hidden", "seed", "batch", "epochs"):
        if type(recipe[k]) is not int or recipe[k] < (0 if k == "seed" else 1):
            raise ValueError(f"invalid {k}")
    for k in ("lr", "lr_final_ratio", "weight_decay"):
        if type(recipe[k]) not in (int, float) or not math.isfinite(recipe[k]) or recipe[k] < 0:
            raise ValueError(f"invalid {k}")
    if recipe["lr"] <= 0 or recipe["hidden"] % 16 or not 16 <= recipe["hidden"] <= 512:
        raise ValueError("invalid learning rate or hidden size")
    if args.device == "cuda" and not args.owner_approved_gpu:
        raise ValueError("GPU training requires explicit approval")
    if recipe.get("device_type") != args.device:
        raise ValueError("match reference device type; do not mix CPU and GPU in this ablation")
    counts = manifest(args.pack)
    steps = counts["train"] // recipe["batch"] * recipe["epochs"]
    if not steps:
        raise ValueError("training split smaller than one batch")
    trainer, exporter = args.tools / "nnue_train.py", args.tools / "nnue_export.py"
    arms = []
    for name, lam in ARMS:
        run = args.out / name
        train = [sys.executable, str(trainer), "--pack", str(args.pack), "--out", str(run),
                 "--init-checkpoint", str(args.init_checkpoint), "--qat",
                 "--wdl-lambda", str(lam), "--device", args.device, "--threads", str(args.threads)]
        for key in KEYS:
            train += ["--" + key.replace("_", "-"), str(recipe[key])]
        if args.device == "cuda":
            train.append("--owner-approved-gpu")
        export = [sys.executable, str(exporter), "--run", str(run), "--pack", str(args.pack),
                  "--out", str(run / "final.bnn"), "--report", str(run / "export.json"),
                  "--engine", str(args.engine)]
        arms.append({"name": name, "lambda": lam, "train": train, "export": export})
    return {"schema": 1, "purpose": "equal-step WDL ablation, final checkpoint only",
            "recipe_sha256": sha(args.recipe), "pack_manifest_sha256": pack_hash,
            "initial_checkpoint_sha256": init_hash, "trainer_sha256": sha(trainer),
            "exporter_sha256": sha(exporter), "engine_sha256": sha(args.engine),
            "rows": counts, "steps": steps, "recipe": {k: recipe[k] for k in KEYS},
            "reference_lambda": recipe.get("lambda"), "device": args.device,
            "reference_torch": recipe.get("torch"), "arms": arms}


def atomic_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def run_logged(command, path):
    with path.open("a", encoding="utf-8") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)


def execute(args, plan):
    # Local directory lock: don't launch concurrent copies of this sweep.
    # Also require the operator to check all other training/match jobs first.
    lock = args.out / ".running"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("sweep already running or interrupted; verify no process before clearing lock")
    try:
        for arm in plan["arms"]:
            if make_plan(args) != plan:
                raise ValueError("frozen inputs changed")
            run = args.out / arm["name"]
            run.mkdir(exist_ok=True)
            done = run / "complete.json"
            if done.exists():
                d = read(done)
                if (d["network_sha256"] != sha(run/"final.bnn") or
                        d["checkpoint_sha256"] != sha(run/"checkpoint.pt") or
                        d["export_sha256"] != sha(run/"export.json") or
                        d["config_sha256"] != sha(run/"config.json")):
                    raise ValueError("completed artifacts changed")
                continue
            run_logged(arm["train"], run/"train.log")
            cfg = read(run/"config.json")
            if (cfg.get("lambda") != arm["lambda"] or cfg.get("torch") != plan["reference_torch"] or
                    cfg.get("init_checkpoint_sha256") != plan["initial_checkpoint_sha256"] or
                    cfg.get("pack_manifest_sha256") != plan["pack_manifest_sha256"] or
                    cfg.get("device_type") != plan["device"] or cfg.get("qat") is not True or
                    any(cfg.get(k) != v for k,v in plan["recipe"].items())):
                raise ValueError("actual training config differs from frozen recipe")
            run_logged(arm["export"], run/"export.log")
            report = read(run/"export.json")
            if (report.get("trained_steps") != plan["steps"] or
                    report.get("file_sha256") != sha(run/"final.bnn") or
                    report.get("pack_manifest_sha256") != plan["pack_manifest_sha256"] or
                    report.get("engine_cross_check", {}).get("positions", 0) <= 0 or
                    report.get("engine_cross_check", {}).get("mismatches") != 0):
                raise ValueError("export did not meet final-step/hash/engine parity gate")
            atomic_json(done, {"network_sha256": sha(run/"final.bnn"),
                               "checkpoint_sha256": sha(run/"checkpoint.pt"),
                               "export_sha256": sha(run/"export.json"),
                               "config_sha256": sha(run/"config.json"),
                               "steps": plan["steps"], "lambda": arm["lambda"],
                               "strength_status": "not measured"})
    finally:
        lock.rmdir()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("recipe", "pack", "init-checkpoint", "engine", "out"):
        p.add_argument("--"+flag, type=Path, required=True)
    p.add_argument("--tools", type=Path, default=Path(__file__).parent)
    p.add_argument("--device", choices=["cpu", "cuda"], default="cpu")
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--owner-approved-gpu", action="store_true")
    p.add_argument("--execute", action="store_true", help="otherwise only freeze and print commands")
    a = p.parse_args()
    for key in ("recipe", "pack", "init_checkpoint", "engine", "out", "tools"):
        setattr(a, key, getattr(a, key).resolve())
    if a.threads < 1:
        p.error("threads must be positive")
    plan = make_plan(a)
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / "sweep-plan.json"
    if path.exists():
        if read(path) != plan:
            raise ValueError("refusing to modify frozen sweep; choose a new output")
    else:
        # Exclusive creation prevents replacement of a competing plan.
        with path.open("x", encoding="utf-8") as stream:
            json.dump(plan, stream, indent=2, sort_keys=True)
    print(json.dumps(plan, indent=2), flush=True)
    if a.execute:
        # Reject a mismatched torch install before starting any training.
        import torch
        if str(torch.__version__) != plan["reference_torch"]:
            raise ValueError("torch version differs from the archived recipe")
        if a.device == "cuda" and not torch.cuda.is_available():
            raise ValueError("CUDA unavailable")
        execute(a, plan)


if __name__ == "__main__":
    main()
