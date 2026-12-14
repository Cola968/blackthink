# N6: independent short-clock SMP startup optimization – 2026-12-14

Status: independently measured Linux candidate; **not merged** into main or Claude's correctness RC. No local Windows CPU, training, Lichess or official acceptance changes.

## Finding and narrow patch

Source baseline 4e362dbc7bc46daf894ace680e2f42e33888a8b1. H512-25M SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9.

In `src/uci.cpp::cmd_go`, each SMP helper unconditionally rebuilds its two 64x64 LMR tables via `apply_params()` and reallocates/zeros its NNUE stack and Finny cache via `set_network(net_)` every move, before the main search starts and after the clock starts. This wastes budget particularly in time trouble. The patch changes only these two calls: rebuild on changes to LMRBase, LMRDiv or ContHist; reset the helper network only on changed network identity. Search::run still refreshes the root accumulator. New helpers have initialized tables from their constructor. The current Claude RC uci.cpp block and apply_params implementation were checked remotely and match this code.

No changes to evaluation arithmetic, network, search heuristics, time limits, UCI options, or one-thread path. Keeps warmed Finny caches (which must be bit-exact); does not claim deterministic SMP tree parity. LMR and NNUE reload/hybrid semantics must be checked again after integration.

## Test

Linux x86-64-v3, GCC -O3 -DNDEBUG, H512 above, one main + three helper threads, Hash=64MB, Move Overhead=0, TM07=1, ThreatOrdering=1, ThreatLMR=1, NodeTM=0, HistGravity/Futility/SEEPrune=1, other tunables at defaults. These were the local test options, not a claim about latest RC settings. Both arms instrumented identically with a microsecond setup timer immediately after prepare_clock and before thread launch. Setup excludes timer reporting and OS thread creation. Fixed movetime (not actual 1+0 games). CPU affinity 0-3. 101 positions (every fifth row of the 504 development suite), three repeated rounds, randomized arm order by seed 44, each arm/round one persistent engine, 1/3/10ms budgets in order. 303 searches per arm per budget, 1818 total. Includes cold first setup per process. All returned bestmoves, ponder moves, and emitted PVs checked with python-chess; no illegal moves or PVs. Additional six depth-3 positions each after ContHist=1, LMRBase=125 and ContHist=0 on each arm/round, with scalar accumulator verification: all six reported zero mismatches (108 searches). No time-control SPRT or official holdout.

| movetime | metric | baseline | cache patch |
|---|---|---:|---:|
| 1 ms | median helper setup (us) | 256 | below 1 us |
| 1 ms | mean completed depth | 1.386 | 2.673 |
| 1 ms | no completed iteration | 112/303 | 23/303 |
| 1 ms | median external wall (ms) | 0.796 | 0.719 |
| 3 ms | median helper setup (us) | 253 | below 1 us |
| 3 ms | mean completed depth | 5.449 | 5.845 |
| 3 ms | no completed iteration | 0/303 | 0/303 |
| 3 ms | median external wall (ms) | 2.537 | 2.470 |
| 10 ms | median helper setup (us) | 277 | below 1 us |
| 10 ms | mean completed depth | 8.528 | 8.657 |
| 10 ms | no completed iteration | 1/303 | 0/303 |
| 10 ms | median external wall (ms) | 9.912 | 9.939 |

At 1ms, 79.5% fewer incomplete depth-1 searches vs baseline. This is a startup-efficiency result, not a measured reduction in gross chess errors or an Elo gain. External wall exceedances by >2ms at 1/3/10ms were 10/17/8 vs 7/1/13; Linux scheduling still causes tails and the candidate is not a guarantee of zero time losses. The 10ms tail was worse in this sample. Verify on the Windows RC in real clocks, particularly low clock, thread-count changes, net reload, SIMD parity, and UCI stop/ponder. Single thread path unaffected; if production uses Threads=1, do not claim a bullet gain from this patch.

Uninstrumented Linux binary hashes baseline 5f4b3abb3e49104f485291487136ab2af1b42c19d79b988a5a85e6ada0cdb9b8, candidate 28d9d6cfb6c1dfecae8fcad2a05e345f362f50caa4f73ffd8179e07dde524824.
Probe hashes baseline ebc40ddf0b959c03c8efc52c002c0779900dfe9328ceeded4a23ec0cc37958cc, candidate c0fd5612d5f71ed081ccb7d08eacd93d4a37f0be272f4ab724a84167831a1dd4.

## Rejected microoptimizations

Moving construction of post-move piece bitboards into the king-bucket refresh branch, and avoiding the second king_state call when unchanged, produced exact 504/504 parity in selected bestmove, nodes, score, depth, and PV (25k nodes) and zero checked accumulator mismatches. However, the eight paired fixed-work bench-12 CPU-NPS ratios had median 0.92666 (−7.33%). Reject. Inlining feature-index and king-state helpers alone versus original had median paired CPU-NPS ratio 0.99133 (−0.87%), mixed signal; reject. No NNUE arithmetic changes recommended on this evidence.

## Handoff

Apply the separately provided `N6-smp-cache-2026-12-14.patch` only after Claude's correctness gates, if the team wants to evaluate SMP. It is not a required release gate. Keep the 25k and 515 holdout rules unchanged. Because the current work is time-critical, do not interrupt a running match or delay the single-thread release for this optional candidate.
