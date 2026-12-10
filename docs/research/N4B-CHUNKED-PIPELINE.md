# N4b bounded own-label pipeline
Based on #29. Keep raw source and original teacher immutable. Use --num-shards,
--shard-index and --max-positions on nnue_rescore_par.py to select deterministic
whole-shard partitions; invoke one writer at a time per output directory.
Partial status is explicitly not a final manifest; rerun the same arguments
to continue. Every completed receipt is reverified. A budget smaller than
every remaining shard fails rather than silently exceeding it.
Optional --diverse-openings uses a deterministic shared 8–10 ply opening
generator/replayer, own development/centre weights and material balance.
Optional export capture exclusion is additional to existing tactical gates.
n4_pretrain_audit.py inspects finalized packs, train/validation integrity,
teacher provenance, score and WDL distribution before GPU training. Zero-label
and mate-score guards are quality gates, not guarantees of Elo.
Measure actual positions/hour at target nodes before budgeting the night;
do not assume 25M positions can be rescored overnight. Keep validation frozen.
No foreign scores or nets. No new defaults in the generator.
