# Backup of the two best H512 research nets (2026-12-24). RESEARCH_ONLY, no champion candidate.

Owner approved this backup to the private repository. Do not publish.

- Nets: nets/n4000-v64m-s{1,2}.bnn (engine format), .model.pt (weights and config only), .json (export report). Hashes: SHA256SUMS.
- Architecture: BT-A3 (8 king buckets, mirrored), H512, 8 output buckets, bucket scheme 1.
- Recipe: 4,000,000 training rows drawn at random from the pool (seed_data 1), 16 epochs (64M positions seen), batch 8192,
  lr 1e-3 -> 1e-4, QAT, wdl_lambda 0, training seeds 1 and 2, cold start. Recipe file tools/research_scaling/recipes/9-visits.json.
- Data: 200,000 self-play games, 2,000-node classical teacher, sample step 3, chunk seeds 2026122400..407 (data/gen-chunk*.config.json),
  MAX-A2 engine options; holdout filter (committed holdouts only, partial coverage) and data audit. Validation: 38,176 positions at 30k nodes.
  The rows themselves are not in this backup; data/pool.sha256 identifies them.
- Results, 5000 nodes per move, 95 % intervals (matches/):
  - against the same data at 4 epochs: +56.5 [+41.8, +71.4], 800 pairs, both seeds pooled
  - against 2M rows at 16 epochs: +65.2 [+50.7, +80.1], 800 pairs
  - no time-control test and no test against the champion net yet.
- Caveat: paths inside manifests and reports point to the temporary cloud container.

Added 2026-12-24 18:30 UTC: n8000-e8 seeds 1,2 (8 M rows, 8 epochs, classical 2k teacher, cold start; +83 [+69,+97] against n4000-v64m at 5000 nodes; external interim about 2830, see CALIBRATION-GAP). checkpoint.pt is the training checkpoint. RESEARCH_ONLY.
