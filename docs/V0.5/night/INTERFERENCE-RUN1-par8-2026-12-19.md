# Interference benchmark: GPU training vs CPU engine tests

- started 2026-12-19 13:59:29, engine `C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\calib-night-20261218\blackthink-frozen.exe` (sha256 ecee1183d9cbc036), net `C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\champions\h512-a10w.bnn`
- 8 parallel single-thread engines x 12 FENs, movetime 3000 ms, fixed nodes 200000 x 3 reps; blocks: I G T I G T I G T I G T I
- GPU load: `C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run\pack-auto-11-train` stop-after-steps 1500; engine priority below

| condition | blocks | n | NPS mean | NPS median | NPS SD | nodes/s median |
|---|---|---|---|---|---|---|
| idle (B) | 5 | 480 | 1,204,422.6 | 1,099,913.0 | 289,253.8 | 950,186.0 |
| GPU training (G) | 4 | 384 | 1,141,146.1 | 1,043,618.0 | 267,035.2 | 856,553.9 |

| test | metric | loss % | 95 % CI % |
|---|---|---|---|
| TC | NPS median | 5.1 | [0.5, 7.6] |
| TC | NPS mean | 5.3 | [0.7, 9.3] |
| fixed-node | nodes/s median | 9.9 | [4.4, 16.2] |
| fixed-node | nodes/s mean | 9.2 | [2.8, 15.7] |

## Verdict

- **TC (3+0.03 / 10+0.1)**: INCONCLUSIVE (invalid GPU-load block(s) or fewer than 3 blocks per condition); raw: NOT ALLOWED (median loss 5.12 %, 95 % CI [0.52, 7.62] %)
  - rule: TC tests may overlap with GPU training only if median NPS loss < 2 % and CI upper bound < 4 %
- **fixed-node SPRT**: INCONCLUSIVE (invalid GPU-load block(s) or fewer than 3 blocks per condition); raw: NOT ALLOWED (median loss 9.85 %, 95 % CI [4.39, 16.16] %)
  - rule: fixed-node tests may overlap with GPU training only if median NPS loss < 5 % and CI upper bound < 5 %

## Per block (sampler every 5 s)

| # | cond | valid | CPU % mean | GPU % mean | GPU W mean | GPU C max | NPS median | note |
|---|---|---|---|---|---|---|---|---|
| 0 | idle | False | 81.8 | 40.2 | 22.6 | 51.1 | 1,077,269.0 | (GPU not idle in an idle block!) |
| 1 | gpu | True | 80.4 | 84.6 | 115.4 | 68.3 | 1,069,568.0 |  |
| 2 | tonly | False | 33.7 | 75.9 | 101.8 | 74.9 | n/a | training process ended before the block ended (raise --steps) |
| 3 | idle | False | 81.5 | 29.5 | 28.2 | 61.6 | 1,026,304.0 | (GPU not idle in an idle block!) |
| 4 | gpu | True | 84.6 | 84.8 | 117.4 | 71.3 | 1,033,809.0 |  |
| 5 | tonly | False | 34.3 | 74.1 | 108.4 | 77.0 | n/a | training process ended before the block ended (raise --steps) |
| 6 | idle | False | 72.0 | 32.9 | 23.1 | 62.6 | 1,106,246.5 | (GPU not idle in an idle block!) |
| 7 | gpu | True | 83.3 | 83.5 | 112.4 | 69.8 | 1,062,686.5 |  |
| 8 | tonly | False | 35.3 | 74.6 | 97.4 | 76.0 | n/a | training process ended before the block ended (raise --steps) |
| 9 | idle | False | 74.4 | 31.0 | 23.1 | 60.8 | 1,125,907.5 | (GPU not idle in an idle block!) |
| 10 | gpu | True | 81.4 | 82.8 | 114.3 | 69.7 | 1,026,524.0 |  |
| 11 | tonly | False | 31.7 | 70.4 | 90.9 | 74.9 | n/a | training process ended before the block ended (raise --steps) |
| 12 | idle | False | 74.1 | 39.4 | 24.1 | 60.6 | 1,109,375.5 | (GPU not idle in an idle block!) |

Training throughput (optimizer steps/s): with 8 engines 26.0 vs training alone 26.6 -> training loss 2.2 % (blocks: [25.788, 24.854, 26.385, 26.171] / [25.641, 24.742, 27.46, 27.714])


Notes: relative loss = 1 - stat(G)/stat(B); two-level bootstrap (blocks, then searches) with 4000 resamples; with few blocks the interval is coarse - use >= 5 block pairs before relying on a borderline verdict.
