#!/usr/bin/env python3
"""Frozen N4 recipes (BT-A2) for tools/n3_train.py on the owner's RTX 4070 + a run script that executes them one after the other (one GPU process at a time).

  n4_make_recipes.py --pack MIX_PACK --engine ENGINE [--init-checkpoint N3_best_checkpoint.pt] --out DIR [--shell ps1|sh] [--engine-sha256 skip]

Arms (one factor against the named reference; lambda 0 and own Blackthink labels only; every arm is exported by nnue_export.py with the Q3 contract and the engine cross-check):
  A1-scratch        BT-A1 H128 from scratch, lr 1e-3, 40 ep   control: N3's architecture on the new data without warm start
  A2-scratch        BT-A2 H128 scheme 0 from scratch          factor: king buckets (vs A1-scratch)
  A2-mat-scratch    BT-A2 H128 scheme 1 (material buckets)    factor: output-bucket scheme (vs A2-scratch)
  A2-widen          BT-A2 H128 warm start from N3 (exact widening), lr 1e-4   (needs --init-checkpoint)   factor: new data/capacity at N3 strength
  A2-widen-lr3e-4   same, lr 3e-4                                                  (needs --init-checkpoint)
  A2-h256-scratch   BT-A2 H256 scratch                         factor: width (vs A2-scratch); adopted only if it wins at equal time (N3-PLAN section 5 rule)
  A2-h512-scratch   BT-A2 H512 scratch                         factor: width
  A2-factor / A2-mat-factor                             feature factorization (shared un-bucketed table, folded at export) vs A2-scratch / A2-mat-scratch
  A2-pairwise / A2-h256-pairwise / A2-h512-pairwise   pairwise multiplication instead of SCReLU (vs the scratch arm of the same width)
  A2-mat-h256-scratch / A2-mat-h256-pairwise           material buckets at H256, SCReLU vs pairwise
Learning rates for H256/H512 are NOT tuned (taken from the H128 scratch arm); a poor result there is a recipe result, not an architecture verdict.
"""
import argparse
import hashlib
import json
from pathlib import Path

BASE = dict(hidden=128, batch=16384, epochs=40, lr=1e-3, lr_final_ratio=0.01, weight_decay=0.1, seed=2, qat=True, arch=2, bucket_scheme=0, activation=1, factorize=False, init=False)
ARMS = {
    "A1-scratch": dict(arch=1),
    "A2-scratch": {},
    "A2-mat-scratch": dict(bucket_scheme=1),
    "A2-widen": dict(lr=1e-4, init=True),
    "A2-widen-lr3e-4": dict(lr=3e-4, init=True),
    "A2-h256-scratch": dict(hidden=256),
    "A2-h512-scratch": dict(hidden=512),
    # Activation variants (one factor each against the SCReLU arm of the same width/scheme; pairwise needs hidden % 32 == 0 and halves the L1 input count)
    "A2-pairwise": dict(activation=2),
    "A2-h256-pairwise": dict(hidden=256, activation=2),
    "A2-h512-pairwise": dict(hidden=512, activation=2),
    # N5 (docs/V0.5/N5-DESIGN.md): A3 = A2 + 276 pawn-structure features; one factor against the A2 arm of the same scheme
    "A3-scratch": dict(arch=3),
    "A3-mat-scratch": dict(arch=3, bucket_scheme=1),
    "A2-factor": dict(factorize=True),
    "A2-mat-factor": dict(bucket_scheme=1, factorize=True),
    "A2-mat-h256-scratch": dict(hidden=256, bucket_scheme=1),
    "A2-mat-h256-pairwise": dict(hidden=256, bucket_scheme=1, activation=2),
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--init-checkpoint", type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--prefix", default="N4")
    ap.add_argument("--engine-sha256", help="'skip' = unbound (e.g. a Windows build); default: hash of --engine")
    ap.add_argument("--shell", choices=("ps1", "sh"), default="sh")
    ap.add_argument("--arms", nargs="*")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    lines, skipped = [], []
    for name in a.arms or list(ARMS):
        r = dict(BASE, **ARMS[name])
        if r["init"] and not a.init_checkpoint:
            skipped.append(name)
            continue
        rec = {"name": f"{a.prefix}-{name}", "hidden": r["hidden"], "batch": r["batch"], "epochs": r["epochs"], "lr": r["lr"], "lr_final_ratio": r["lr_final_ratio"],
               "weight_decay": r["weight_decay"], "seed": r["seed"], "qat": r["qat"], "wdl_lambda": 0.0, "arch": r["arch"], "bucket_scheme": r["bucket_scheme"], "activation": r["activation"], "factorize": r["factorize"],
               "pack_manifest_sha256": sha256(a.pack / "manifest.json")}
        if a.engine_sha256 != "skip":
            rec["engine_sha256"] = a.engine_sha256 or sha256(a.engine)
        if r["init"]:
            rec["init_checkpoint_sha256"] = sha256(a.init_checkpoint)
        (a.out / f"{rec['name']}.json").write_text(json.dumps(rec, indent=1, sort_keys=True))
        init = f" --init-checkpoint {a.init_checkpoint}" if r["init"] else ""
        lines.append(f"python tools/n3_train.py --recipe {a.out / (rec['name'] + '.json')} --pack {a.pack}{init} --out runs/{rec['name']} --engine {a.engine} "
                     f"--device cuda --owner-approved-gpu --execute")
    script = a.out / ("run_all.ps1" if a.shell == "ps1" else "run_all.sh")
    script.write_text("\n".join(lines) + "\n")
    print(f"{len(lines)} recipes + {script}" + (f"; skipped (need --init-checkpoint): {skipped}" if skipped else ""))


if __name__ == "__main__":
    main()
