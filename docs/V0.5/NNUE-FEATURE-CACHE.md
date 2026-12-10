# GPU decoded feature cache — experimental, not GPU-measured

Base research/n4-gpu-iteration at b9f754e. The 25M N4 run and its
acceptance were not touched. The existing GPU trainer stores raw 32-byte
positions once, but decodes each batch repeatedly on every epoch.

--decoded-cache validation or all decodes the frozen records once into
a device-resident int16 matrix: 64 feature indices per perspective, same
padding and order, 4 scalar columns (bucket, score, WDL, piece count).
At retrieval restore exactly the same long/float32 tensors. No feature
compaction, changed accumulation order, new target, optimizer, batch or
epoch schedule. No residual support; default none is unchanged and old
checkpoint configs keep the same keys. New mode is config-bound.

264 bytes/row. 25,008,047 rows = 6,602,124,408 bytes = 6.15 GiB cache.
Validation-only mode uses 264 bytes per validation row (e.g. 0.615 GiB
for 2.5M). Check free GPU memory after raw transfer, require cache plus
3 GiB reserve and reject instead of fallback if insufficient. This is
a conservative initial gate, not a proof of adequate peak VRAM for every
batch/H size. Existing data hash checks are unchanged. Cache is rebuilt
on resume rather than persisted (no stale data). Exact sample round-trip
at the beginning/end is mandatory.

Expected benefit is avoiding repeated bit shifts, cumsum, gathers,
king-bucket logic, and target metadata decoding. Extra memory bandwidth
and setup time can offset gains; measure end-to-end wall time, not just
a decode microbenchmark. With only 6 epochs, the cache may not amortize
setup. No claim of numerical equivalence or speed before running tests
on the target PyTorch. The memory test passes, syntax compiles, CPU/GPU
tensor tests are shipped but skipped here (Torch unavailable).

After ongoing acceptance and only on an exclusive approved GPU window:
```sh
python tests/test_feature_cache.py
python tools/bench_feature_cache.py --pack <frozen-pack> --out <new-dir> --exclusive-resources --owner-approved-gpu --cache-mode validation -- --epochs 2 --batch 16384 --hidden 256 --arch 2 --bucket-scheme 1 --qat --train-shard-limit 1 --wdl-lambda 0
```
Replace the architecture/recipe flags with the actual accepted N4 recipe.
Then test cache-mode all separately; do not combine fused AdamW or device
permutation in the first experiment. Compare exact model and optimizer
tensors/validation losses, repeat order-reversed timings, record peak
VRAM, verify mid-epoch resume, then Q3/export and same-time strength gates.
Do not enable in production unless it is demonstrably faster and passes
the above. The pilot computes identity and wall ratio including process
startup, load, cache setup, full validation and checkpoint writes.
