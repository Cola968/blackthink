#!/usr/bin/env python3
"""N6 scaling planner (PLAN ONLY - starts nothing). Computes data/time/disk budgets for 50M and 100M unique-row campaigns from the
measured pilot numbers and the current free disk, for the baseline datagen rate and the acceleration targets (1,000 / 1,500 raw rows/s).
Measured inputs (25M campaign): ~750 raw train rows/s with 16 workers, unique yield 96.1 % (3.9 % duplicates), pack ~30.5 bytes per
unique row (train+val), raw root ~52 bytes per raw row incl. metadata (1.7 GB / 32.6M), train ~50 s/epoch per 25M rows on the RTX 4070
(3 epochs). Prints a Markdown table."""
import argparse, shutil

ap = argparse.ArgumentParser()
ap.add_argument("--have-raw", type=float, default=32.6e6, help="raw rows already generated (reusable, same teacher/params)")
ap.add_argument("--used-raw", type=float, default=26.07e6, help="raw rows consumed by the 25M pack")
ap.add_argument("--disk-path", default="C:\\")
a = ap.parse_args()
free_gb = shutil.disk_usage(a.disk_path).free / 2 ** 30
yield_, pack_b, raw_b = 0.961, 30.5, 52.0
print(f"free disk {free_gb:.1f} GiB; reusable raw rows {a.have_raw/1e6:.1f}M (of which {a.used_raw/1e6:.1f}M are in the 25M pack)\n")
print("| target unique | raw rows needed | new raw rows | rate raw/s | datagen h | raw disk GB | pack GB | train h (3 ep) | disk peak GB | fits free disk |")
print("|---|---|---|---|---|---|---|---|---|---|")
for tgt in (50e6, 100e6):
    raw = tgt / yield_
    new = max(0.0, raw - a.have_raw)
    for rate in (750, 1000, 1500):
        h = new / rate / 3600
        raw_gb = raw * raw_b / 2 ** 30; pack_gb = tgt * pack_b / 2 ** 30
        train_h = 3 * 50 * (tgt / 25e6) / 3600
        peak = raw_gb + pack_gb + 2.0
        print(f"| {tgt/1e6:.0f}M | {raw/1e6:.1f}M | {new/1e6:.1f}M | {rate} | {h:.1f} | {raw_gb:.1f} | {pack_gb:.1f} | {train_h:.2f} | {peak:.1f} | {'yes' if peak < free_gb * 0.9 else 'NO'} |")
