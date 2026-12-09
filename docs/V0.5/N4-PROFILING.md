# N4 throughput investigation (read-only)
The frozen production generator already searches in C++ in-process, without UCI per move, and BTDATA1 already uses 32-byte records. The remaining pipeline writes game JSON and statistics, replays and validates games in python-chess, exports JSONL and then converts and deduplicates. No assumption about which stage dominates has been established.
 
Use the new bounded reader on already completed game indices (choose an interval with few missing sidecars):
 
    python tools/n4_profile_stats.py PATH_TO_CAMPAIGN/data --start 0 --stop 10000 --sample 1000
 
Optionally add `--workers 8 --games-per-min VALUE` using throughput measured over the same interval. This yields a rough worker-capacity residual, NOT a direct measurement of Python or disk time. Native per-game search fraction is measured by the existing sidecars. Keep the two separate. The reader does not launch a generator or trainer, change any file or scan every game.
 
If search dominates, prioritize equivalent-search speedups and equal-compute ablations (2000/3500/4000 or 5000 nodes, sample frequency and adjudication separately). If host overhead is large, add phase timers around opening construction, native process start/work, JSON parse, Python replay/validation, and atomic writes on a separate short run; time export, verification, packing and dedup separately. Use the same frozen teacher, openings, seeds and policy as baseline; validate byte-equivalence for storage-only changes. Only after these measurements consider writing packed shards directly instead of per-game JSON. Do not lose independent verification, game provenance, stable split, deduplication, or resumability. No new label sources.
 
The ongoing 25M campaign remains untouched. Train on sealed, quality-checked subsets if desired; a stronger teacher must be confirmed by matches before any later generation changes teacher. Do not replace the original production manifest in-place. Report raw samples/s, unique accepted rows/s and downstream time-to-ready. A lower loss alone is not a strength gain.
 
Tests: `cd tools; python -m unittest -v test_n4_profile_stats` (six simulated cases passed). Actual production timing requires the Windows host's local stats.
