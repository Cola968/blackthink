# N4 fast generator V5 — fixed-node parity pilot, not production release

Base: codex/n4-fast-generator-v4. N3 teacher remains unchanged.

## Changes
- Pass already computed check state between negamax, qsearch and legal generation.
- Prove non-stalemate cheaply when an unaligned pawn can make a single legal push; otherwise use the complete existing legal filter. In-check positions retain the full evasion path.
- Initialize the fresh self-play TT once with its requested capacity rather than default allocation, resize and clear. Continuation history is allocated only when that option is enabled via apply_params; default search remains unchanged.
- No changes to search policy, nodes, samples, adjudication, network or filters.

## Linux evidence
GCC -O3 -march=x86-64-v3 -DNDEBUG -flto, PGO built with a 64-opening native fixture. The 8-game timing fixture uses 4000/400 nodes, 16 MiB hash, 8 opening plies, 300 maximum plies, sample every 3. Three interleaved repetitions, single CPU affinity; this is a short native benchmark, not a production or Ryzen throughput benchmark.

- PGO V4 median 0.366493 s; PGO V5 median 0.334861 s: 1.09446x.
- Original median 2.809684 s; V5 median 0.330668 s: 8.49699x. Candidate had a slow outlier (0.724687 s), so retest locally.
- All non-timing records exact across 64 openings: 7,984 plies and 2,513 raw samples.
- Move-order and tactical digest: 125,184 positions / 3,669,315 legal moves / 466,582 tactical moves, digest 462090131095bdf1, including independent known-check path tests.
- C++ test_search all passed.
- No Elo gain claimed. No effect claimed on live Lichess engine or ongoing production.

## Local activation, mandatory
1. Fetch this branch and codex/n4-fast-export into separate worktrees. Never patch a running generator or exporter in place. Keep the existing snapshot, QC, GPU supervisor and data intact.
2. Build the production recipe on the Ryzen using the exact frozen teacher, settings and input openings. Baseline and candidate must match complete records excluding timing only. Run CTest and at least 64 distinct openings, including restart / fallback tests.
3. At a controlled resource boundary, compare original / V4 / V5 wall-clock throughput using the actual production settings, with 8/12/16 workers (tools/benchmark_worker_scaling.py). Do not benchmark under other CPU load. Preserve the hash/TT size if exact game parity is required. Measure accepted unique positions/hour through export, pack and D1–D6, not simply raw samples/hour.
4. Only if the new complete pipeline is faster and gates pass: finish old generator at a safe checkpoint, retain all existing shards, and create a new campaign root with frozen source, executable, network and configuration hashes and a demonstrably disjoint opening/seed/index domain. Never append different producer identities to the old manifest or overwrite its records. If no approved safe transition is available, retain old generation. Do not interrupt an active Lichess game.
5. For training, combine validated datasets through provenance-aware deduplication and leakage-safe splits, then re-run D1–D6 on the actual pack. Keep prior 5/10/15/20/25M checkpoints; early GPU pilot proceeds as already authorized when its independent quality gate passes. No changes to main, N2/N3 or production deployment without strength approval.

25M unique positions in 2 hours requires >208,333 unique positions/min (12.5M/hour), including filtering if measured end-to-end. At 22.72 accepted positions/game this is ~9,170 games/min. Linux kernel speedup cannot establish this on Windows; use measured integrated throughput.
