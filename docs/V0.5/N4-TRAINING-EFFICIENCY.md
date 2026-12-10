# N4 trainer efficiency: independent candidate (2026-12-09)

Base: `codex/n4-release-finalization` at `1d09dba797c5e4a27f87c867a9b55f8480d3d75e`. No production process or Lichess bot was touched; no GPU or Elo gain is claimed.

Three independent hypotheses:
1. Generate the same seeded CPU permutation only once per epoch. Every batch (including a resumed mid-epoch batch) retains the legacy order.
2. Skip the classical positional evaluation in train/validation decode for pure NNUE. Hybrid/residual mode and existing decoder callers retain the default classical value.
3. Read each BTDATA shard directly into its final contiguous buffer and hash the exact read bytes. Check lengths before allocation, reject short/trailing/corrupted data, preserve manifest order and shard limits.

## Evidence

Local Linux sandbox: Intel Xeon Platinum 8573C, PyTorch 2.15.0+cpu, four torch CPU threads for timing; no RTX 4070 timings. Synthetic fixtures intentionally are not representative strength datasets. Interleaved repeated runs; timings in seconds; no CPU exclusivity guarantee.

| Fixture | Baseline trials | Candidate trials | Median ratio |
|---|---|---|---:|
| 5M-row epoch permutation, first 16 batches, 16,384 each | 1.1700 / 1.1563 / 0.9650 | 0.0644 / 0.0623 / 0.0824 | 17.96x |
| A2 decode, 16,384 records x 8, no residual | 0.3314 / 0.2874 / 0.2929 / 0.3878 / 0.2967 | 0.1968 / 0.2012 / 0.1668 / 0.1842 / 0.3035 | 1.51x |
| Entire one-epoch H16 QAT CPU training, 131,073 train rows + 8,192 validation rows, batch 4,096 (first two changes) | 2.0614 / 0.9109 / 1.0478 | 0.6726 / 0.7227 / 0.7073 | 1.48x |
| 256 MiB shard loading (8 x 32 MiB), separate interpreter per trial | 0.4954 / 0.4091 / 0.4679 | 0.2305 / 0.3263 / 0.2856 | 1.64x |

Loader peak extra RSS: 512.1–512.2 MiB baseline vs 255.9–256.0 MiB candidate (Linux ru_maxrss delta after imports). Full training model and optimizer tensors were bit-identical across old and new six runs, with exactly the same validation loss. The first 16 batch index arrays were identical across shuffle timing trials.

The six focused regression tests passed (including exact legacy order, mid-epoch resume, pure and hybrid decode, shard limits and corruption). The baseline produced 8 shuffles vs 2 expected, called the classical evaluator 10 times for pure NNUE, and re-read shards. The Release AVX2 build succeeded. Full CTest and final trainer retest may be independently repeated with:
```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS="-march=x86-64-v3" -DBT_PYTHON=/path/to/python
cmake --build build -j 8
ctest --test-dir build --output-on-failure
python tests/test_nnue_train_efficiency.py
```

## Owner-PC adoption

Use a separate worktree and the exact fixed pack and recipe. Do not edit the running trainer in-place or start a competing GPU trainer. At the next safe training boundary, compare the pre/post code on a short fixed recipe with identical input, device, seeds and GPU budget. Compare exact parameter tensors, validation loss, Q3, examples/sec, GPU utilization and CPU shuffle stalls. The changes do not modify training hyperparameters, search, data labels, architecture or checkpoint format. Claude's newer factorization/pairwise trainer has the same original overheads; apply the small independent hunks and repeat tests on that branch instead of replacing its source with an older trainer. Do not treat isolated microbenchmarks as full GPU throughput or Elo evidence.

**Final verification:** Release CTest passed all 10/10 tests (473.30 s). The final loader version's affected trainer tests were repeated: 2/2 CTest targets (105.07 s), including the six targeted regressions. C++ source was unchanged.
