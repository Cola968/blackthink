# Bounded A2/A3 H512 search runtime test

RESEARCH_ONLY. Source base: `6134f14e5235f13301ad5fed52c29d446e313f99` (HistPruneSafe research branch). No change to production code/defaults/weights. The new test uses deterministic **untrained** A2 and mirrored A3 H512 scheme-1 fixtures, both defaults and MAX-A2 option profile, five positions (start, castling, EP, endgame, promotion), 3000 requested nodes. Compares scalar/refresh, SIMD/refresh, SIMD/Finny; every evaluation checks accumulator consistency. Compare bestmove, score, depth, nodes, PV and verify stack balance and legal root move.

Linux direct build: GCC 14.2.0, `-std=c++20 -O2 -DNDEBUG -pthread`, no PGO, no real benchmark net. **60 searches / 40 exact tree comparisons, zero accumulator mismatches, 207,732 refresh counter increments across all test searches, SIMD enabled, PASS**. Refresh count is instrumentation, not speed or Elo. Existing classical bench at depth 5 is 34,256 nodes.

Existing C++ tests on the same base: perft, search, futility_check, histprune_check, uci, nnue_kb, nnue_mirror, tt_halfmove, n6_correctness passed (9/10 attempted). The full original test_nnue hit 60s then 150s timeout during its much longer search-accumulator suite; no failure observed before timeout, no final pass claim. This new bounded H512 test is an additional coverage check, not a replacement or a waiver. The CMake registration is prepared but not executed here (CMake unavailable); direct g++ build and execution passed.

No resource-intensive CTest options enabled, no new matches, no GPU use. On the local PC, run this test under the normal compiler and then run the original full NNUE suite separately. No speed or playing-strength inference.
