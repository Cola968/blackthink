# Optional compact decoded cache (N4b performance candidate)

Based on research/n4-decoded-feature-cache (149833cb3e2af74d18200a63bfbcc4b400770d47).
The existing default and 64-slot modes are unchanged. No engine, network layout,
dataset, label, export or search change. No automatic deployment or promotion.

BTDATA1 stores at most 32 pieces. Decode once, keep active features in ascending
square order and put padding at the end. Feature IDs and all scalar fields
(bucket, score, WDL, piece count) are unchanged; both perspectives share the
same occupancy. Reject inconsistent masks and >32 pieces. The new
`--decoded-cache compact-validation` and `compact-all` modes store 68 int16
columns (136 bytes per record) instead of 132 (264 bytes). The raw pack remains
32 bytes per record. Same batch order, optimizer and loss, same checkpoint
configuration discipline. Floating-point reduction implementation may depend
on padded shape, so exact numerical equivalence is NOT assumed.

For 25,008,047 rows:
- 64-slot cache: 6,602,124,408 bytes (6.149 GiB)
- 32-slot cache: 3,401,094,392 bytes (3.168 GiB)
- difference: 3,201,030,016 bytes (2.981 GiB, 48.48% smaller cache).
These are arithmetic payload sizes, not measured peak VRAM or training speed.
Model, raw data, permutation, workspace and allocator consume additional VRAM.

## Gate before local RTX 4070 trial
Only on an exclusive resource window after the owner's approval. Keep the
accepted N4 and its artifacts immutable. Run `python tests/test_feature_cache.py`
on the actual PyTorch/python-chess setup with BT_OWNER_APPROVED_GPU=1 for CUDA.
The tests compare original ordered nonpadding IDs and scalar fields and demand
exact loss and parameter gradients on legal positions for BT-A1/A2, QAT and
float, SCReLU and pairwise/factorization. If any mismatch occurs, do not adopt.
Then run a representative 1–3 epoch A/B in a new directory, e.g.:

```
python tools/bench_feature_cache.py --pack PACK --out NEW_PILOT --exclusive-resources --owner-approved-gpu --cache-mode compact-all -- --arch 2 --bucket-scheme 1 --hidden 256 --qat --wdl-lambda 0 --batch 16384 --epochs 2 --seed 2 --weight-decay 0.1 --train-shard-limit 2
```

Pilot enforces checkpoint, optimizer, loss and config equivalence; also compare
exported quantized tensors and the engine's own export validation gates. Repeat
with representative shard subsets, then with full pack; report total elapsed
time including cache build, peak allocated/reserved VRAM, and positions/s.
Compare against existing 64-slot and no-cache runs; only adopt after measured
gain and exact parity. If shape changes reductions, retain the original path.

## Scratch verification (2026-12-10)
Python syntax compilation passed. Two arithmetic/memory gate tests passed.
CPU and CUDA tensor parity and malformed mask tests skipped: PyTorch unavailable.
No GPU training, Elo test or runtime performance result. Existing confirmed
N4 net, live games and calibration are untouched.
