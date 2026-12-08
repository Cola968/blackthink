#!/usr/bin/env python3
"""Controlled one-factor recipe ablations for N3 on CPU (docs/V0.5/N3-PLAN.md section 5). Restart-safe: an arm whose result file exists is skipped.

  n3_ablate.py --pack MIX_PACK --new-pack NEW_PACK --old-pack OLD_PACK --init-checkpoint N2_best_checkpoint.pt --engine BIN --out DIR [--threads 4] [ARM ...]

Every arm is trained with `tools/nnue_train.py` (QAT, lambda 0, deterministic) on the SAME mixed pack, exported with `tools/nnue_export.py` (Q1-Q3 v2, engine cross-check) and
measured by the INTEGER net on (a) the validation split of the new-teacher pack and (b) the frozen validation split of the old N2 pack (measured here with the exporter's integer reference). Nothing is selected here:
the table is evidence for the dated recipe amendment (the MSE is a weak strength proxy, see N3-PLAN section 5), finalists are decided by games.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import nnue_export as ex  # noqa: E402
import nnue_train as nt  # noqa: E402
BASE = dict(hidden=128, batch=16384, epochs=20, lr=1e-4, lr_final_ratio=0.01, weight_decay=0.1, seed=2, qat=True, init=True)
ARMS = {  # name -> overrides of BASE (one factor at a time)
    "base": {},
    "base_seed3": dict(seed=3),
    "scratch": dict(init=False, lr=1e-3, epochs=40),
    "scratch_h256": dict(init=False, lr=1e-3, epochs=40, hidden=256),
    "lr3e-4": dict(lr=3e-4),
    "lr1e-3": dict(lr=1e-3),
    "ep10": dict(epochs=10),
    "ep40": dict(epochs=40),
    "wd0": dict(weight_decay=0.0),
    "batch4096": dict(batch=4096),
}


def run(cmd, log=None):
    cmd = [str(c) for c in cmd]
    print(time.strftime("%H:%M:%S ") + "$ " + " ".join(cmd), flush=True)
    f = open(log, "a") if log else None
    rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT if f else None)
    if f:
        f.close()
    if rc:
        raise SystemExit(f"failed ({rc}): {' '.join(cmd)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--new-pack", required=True, type=Path)
    ap.add_argument("--old-pack", required=True, type=Path)
    ap.add_argument("--init-checkpoint", required=True, type=Path)
    ap.add_argument("--engine", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("names", nargs="*", help="arms (default: all)")
    a = ap.parse_args()
    names = a.names or list(ARMS)
    a.out.mkdir(parents=True, exist_ok=True)
    for name in names:
        r = dict(BASE, **ARMS[name])
        res = a.out / f"{name}.result.json"
        if res.exists():
            print(f"{name}: done, skipped")
            continue
        t0 = time.time()
        run_dir = a.out / name
        cmd = [sys.executable, TOOLS / "nnue_train.py", "--pack", a.pack, "--out", run_dir, "--hidden", r["hidden"], "--batch", r["batch"], "--epochs", r["epochs"],
               "--lr", r["lr"], "--lr-final-ratio", r["lr_final_ratio"], "--weight-decay", r["weight_decay"], "--wdl-lambda", 0, "--seed", r["seed"],
               "--threads", a.threads, "--save-best"]
        if r["qat"]:
            cmd.append("--qat")
        if r["init"]:
            cmd += ["--init-checkpoint", a.init_checkpoint]
        run(cmd, a.out / f"{name}.train.log")
        rep = a.out / f"{name}.export.json"
        net_file = a.out / f"{name}.bnn"
        run([sys.executable, TOOLS / "nnue_export.py", "--run", run_dir, "--checkpoint", "best.pt", "--pack", a.pack, "--out", net_file, "--report", rep,
             "--engine", a.engine])
        e = json.loads(rep.read_text())
        # the exporter measures the validation split of the TRAINING pack only; the integer net is measured on the two source validation splits separately
        q = ex.read_btnn(net_file)
        meas = {}
        for tag, pack in (("new", a.new_pack), ("old", a.old_pack)):
            val = nt.load_split(pack, "validation")
            meas[tag] = dict(integer_val_score_mse=ex.score_mse(val, lambda d: ex.quantised_cp_batch(q, d).double()), rows=int(val.shape[0]))
        meas["mixed"] = dict(integer_val_score_mse=e["integer_val_score_mse"], plain_forward_val_score_mse=e["plain_float_val_score_mse"])
        meas["export"] = dict(fid_max_abs_cp=e["fidelity_export_grid"]["max_abs_cp"], trained_steps=e["trained_steps"], file_sha256=e["file_sha256"],
                              engine_mismatches=e["engine_cross_check"]["mismatches"])
        res.write_text(json.dumps(dict(arm=name, recipe=r, seconds=round(time.time() - t0, 1), **meas), indent=1, sort_keys=True))
        print(f"{name}: new {meas['new']['integer_val_score_mse']:.6f}  old {meas['old']['integer_val_score_mse']:.6f}  ({time.time() - t0:.0f} s)", flush=True)
    rows = []
    for name in ARMS:
        p = a.out / f"{name}.result.json"
        if p.exists():
            d = json.loads(p.read_text())
            rows.append((name, d["new"]["integer_val_score_mse"], d["old"]["integer_val_score_mse"], d["seconds"]))
    (a.out / "summary.md").write_text("| arm | new-val integer MSE | old-val integer MSE | seconds |\n|---|---|---|---|\n" +
                                      "".join(f"| {n} | {x:.6f} | {y:.6f} | {s:.0f} |\n" for n, x, y, s in rows))


if __name__ == "__main__":
    main()
