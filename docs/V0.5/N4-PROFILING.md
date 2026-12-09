# N4 throughput investigation (read-only)
The frozen production generator already searches in C++ in-process, without UCI per move, and BTDATA1 already uses 32-byte records. The remaining pipeline writes game JSON and statistics, replays and validates games in python-chess, exports JSONL and then converts and deduplicates. No assumption about which stage dominates has been established.
 
Use the new bounded reader on already completed game indices (choose an interval with few missing sidecars):
 
    python tools/n4_profile_stats.py PATH_TO_CAMPAIGN/data --start 0 --stop 10000 --sample 1000
 
Optionally add `--workers 8 --games-per-min VALUE` using throughput measured over the same interval. This yields a rough worker-capacity residual, NOT a direct measurement of Python or disk time. Native per-game search fraction is measured by the existing sidecars. Keep the two separate. The reader does not launch a generator or trainer, change any file or scan every game.
 
If search dominates, prioritize equivalent-search speedups and equal-compute ablations (2000/3500/4000 or 5000 nodes, sample frequency and adjudication separately). If host overhead is large, add phase timers around opening construction, native process start/work, JSON parse, Python replay/validation, and atomic writes on a separate short run; time export, verification, packing and dedup separately. Use the same frozen teacher, openings, seeds and policy as baseline; validate byte-equivalence for storage-only changes. Only after these measurements consider writing packed shards directly instead of per-game JSON. Do not lose independent verification, game provenance, stable split, deduplication, or resumability. No new label sources.
 
The ongoing 25M campaign remains untouched. Train on sealed, quality-checked subsets if desired; a stronger teacher must be confirmed by matches before any later generation changes teacher. Do not replace the original production manifest in-place. Report raw samples/s, unique accepted rows/s and downstream time-to-ready. A lower loss alone is not a strength gain.
 
Tests: `cd tools; python -m unittest -v test_n4_profile_stats` (six simulated cases passed). Actual production timing requires the Windows host's local stats.

## Independent campaign measurements (2026-12-09)

The requested branch was fetched at commit `76b27c61b512cfdd47f838c3288dcdba9059de8b`.
The six unit tests passed on Windows. The read-only profiler sampled 1,000 fixed
indices from `[0,10000)` (seed 4): 999 native games, one recorded Python
fallback, no missing or malformed sidecars. The policy was 4,000 nodes on
sampled plies, 400 on intervening plies, sample every 3 plies.

| Measurement | Result |
|---|---:|
| Native game time, sampled 999 games | 526.328 s |
| Native search time | 515.785 s (97.997% of measured native game time) |
| Other time inside native game timing | 10.543 s (2.003%) |
| Search throughput per worker | 350,378 nodes/s |
| Mean sampled positions per game | 38.13 raw samples; not filtered rows |
| Mean game length | 121.49 plies |
| Contemporaneous production throughput | 815 games/min, 8 workers |
| Estimated capacity residual | 0.0621 worker-s/game, about 10.5% of available worker capacity |

Search is the measured dominant cost in self-play. The capacity residual combines
Python opening/launch/replay/validation/writes, scheduling and worker idle time;
the available sidecars cannot separate Python CPU from filesystem or scheduling.
The measured native timings exclude those host phases. This model is an estimate,
not a per-phase trace.

To measure the downstream stages without touching the live campaign, an immutable
snapshot of its first 1,000 completed game records was exported and packed in a
separate temporary run with two export workers while production generation
continued. The exporter validated/replayed games, applied all existing filters,
opened/deduplicated positions, and wrote the same JSONL shards; pack and verify
then produced BTDATA1. Both dataset verification and pack verification passed.

| Stage | Result |
|---|---:|
| Python export/filter/dedup, 1,000 games | 32.634 s; 22,720 accepted rows (about 696 rows/s) |
| BTDATA1 pack (including source dataset verification) | 10.720 s; 22,720 rows (about 2,119 rows/s) |
| Export filter counts | check 4,251; duplicate 41; large score 3,118; mate 761; tactical best move 7,230; unfinished 98 |
| Packer drops | network duplicates 0; teacher mate 0 |
| Train / validation rows | 20,512 / 2,208 |
| Position phases, combined | opening 7,649; middlegame 8,111; endgame 6,960 |

These are a bounded sample under concurrent CPU load, not a full-scale linear
forecast. At observed self-play throughput, accepted-row production is about
385 rows/s using this sample's 22.72 accepted rows/game, below measured export
and packing rates. Therefore a native binary-export rewrite is not a measured
critical-path optimization yet. This branch contains no native direct exporter;
the current verified Python export/BTDATA1 path remains the baseline. Do not
replace it until a candidate proves byte-identical accepted records, split,
deduplication and manifests and beats the baseline at representative scale.

Filtering and full-scale export/packing have not run in the production campaign;
the sample metrics do not replace its eventual D1-D6 gate. Full raw profiler
output: `docs/V0.5/N4-PROFILE-SAMPLE-2026-12-09.json`.
