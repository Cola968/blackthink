# Standalone bitboard attack probe

Base `f1ba35b1a310f4b1ac19bf691c8726d36d6e023b`. Replace the square-by-square attack scan for normal positions with constant pawn/knight/king masks and directional ray masks. Check only the first occupied square per ray. Keep the existing occupancy-independent board-array implementation for the hypothetical en passant position. Actual move generation and ordering are unchanged. Related fast-kernel experiments already exist in V20 and generator branches; this is a small standalone candidate for the TT safety branch, not an additive speed claim on those experiments.

## Correctness
- All 14 reference perft cases, search (including lazy legality), TT-clock, UCI, NNUE and NNUE-KB test executables pass.
- 593,792 square/colour checks against an independent piece-centric attack oracle, including fixed positions, make/unmake and 32 deterministic random games.
- Classical bench 8: 483,675 nodes, same per-position best moves, scores and nodes; N1 bench 6: 122,933 nodes, same per-position best moves, scores and nodes.

## Measurements
GCC 14.2.0, `-O3 -DNDEBUG -std=c++20 -pthread -Wall -Wextra`, Linux isolated AMD EPYC 9V74, one search thread, CPU affinity 3, 16 MiB default hash, alternating baseline/candidate order. Shared-host load fluctuated. N1 was the repository's `nets/blackthink-n1.bnn` (Git blob `aa4622936efacbf1419227361c84fd9ebccd4504`); not N3 or N4.

| Test | Baseline samples (NPS) | Candidate samples (NPS) | Median gain |
|---|---|---|---|
| classical bench 8 | 559161, 511284, 438906, 526305, 589129, 584854, 575803 | 782645, 895694, 627334, 689978, 771411, 928358, 933735 | +39.97% |
| N1 bench 6 | 593879, 624025, 657395, 457000, 483988 | 903919, 859671, 924308, 853701, 836278 | +44.76% |

Reproduce with release builds, `taskset -c 3 ./blackthink bench 8` and `taskset -c 3 ./blackthink bench 6 nets/blackthink-n1.bnn`, alternating binaries. Confirm on Ryzen 5700X with current N3/N4, compare with V20 fast kernels, no double-counting; use actual clock games and paired openings for Elo. No release or live bot change.
