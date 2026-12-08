#!/usr/bin/env python3
"""Write the frozen recipe files (one per arm) for tools/n3_train.py and a run script that executes them one after the other.
Arms = the one-factor grid of tools/n3_ablate.py (same factors; epochs are the full-scale values). Hashes of the pack, the init checkpoint and the engine are bound.

  n3_make_recipes.py --pack PACK --init-checkpoint N2_best_checkpoint.pt --engine blackthink[.exe] --out DIR [--arms base lr3e-4 ...] [--shell ps1|sh]
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import n3_ablate as ab  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--init-checkpoint", required=True, type=Path)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--prefix", default="N3")
    ap.add_argument("--epochs-base", type=int, default=40, help="epochs of the base arm at full scale (ablation arms scale relative to ab.BASE epochs=20)")
    ap.add_argument("--engine-sha256", help="expected hash of the engine used for the Q2 cross-check on the training machine (default: hash of --engine; 'skip' = unbound, e.g. a Windows build)")
    ap.add_argument("--arms", nargs="*")
    ap.add_argument("--shell", choices=("ps1", "sh"), default="sh")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    scale = a.epochs_base / ab.BASE["epochs"]
    lines = []
    for name in a.arms or list(ab.ARMS):
        r = dict(ab.BASE, **ab.ARMS[name])
        rec = {"name": f"{a.prefix}-{name}", "hidden": r["hidden"], "batch": r["batch"], "epochs": max(1, round(r["epochs"] * scale)), "lr": r["lr"],
               "lr_final_ratio": r["lr_final_ratio"], "weight_decay": r["weight_decay"], "seed": r["seed"], "qat": r["qat"], "wdl_lambda": 0.0,
               "pack_manifest_sha256": sha256(a.pack / "manifest.json"), }
        if a.engine_sha256 != "skip":
            rec["engine_sha256"] = a.engine_sha256 or sha256(a.engine)
        init = a.init_checkpoint if r["init"] else None
        if init:
            rec["init_checkpoint_sha256"] = sha256(init)
        (a.out / f"{rec['name']}.json").write_text(json.dumps(rec, indent=1, sort_keys=True))
        cmd = (f"python tools/n3_train.py --recipe {a.out / (rec['name'] + '.json')} --pack {a.pack}" + (f" --init-checkpoint {init}" if init else "") +
               f" --out runs/{rec['name']} --engine {a.engine} --device cuda --owner-approved-gpu --execute")
        lines.append(cmd)
    script = a.out / ("run_all.ps1" if a.shell == "ps1" else "run_all.sh")
    script.write_text("\n".join(lines) + "\n")
    print(f"{len(lines)} recipes + {script}")


if __name__ == "__main__":
    main()
