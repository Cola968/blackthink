# N4 fast generator V2 — main-search move-list deferral

Based on codex/n4-fast-generator (916350f08ab97f9f43e4cf3a8854e6eeb2227f7e).
The frozen production source f2ac4c071718cf65f2e0eecb531b11c3fb6c11de and the
original comparison baseline c3faecf19740557668f902b92b8e998c373313f8 have identical
Git blobs for all 23 core .cpp/.hpp files checked (see N4-PRODUCTION-CORE-COMPARE.json).

Full legal generation in negamax is now deferred until after TT and reverse-futility
cutoffs. Early cutoffs still check that a legal move exists; mate/stalemate and
50-move precedence are preserved. No scoring weights, pruning margins, moves
ordering, node budgets or labels changed.

## Measurements
Same N3 network, Xeon Platinum 8573C, GCC 14.2 -O3 -march=x86-64-v3,
single CPU affinity. Six interleaved runs per variant, exact search output
other than timing. V1/V2 object builds use the same flags; original prebuilt
baseline also used -DNDEBUG, which has no conditional or assert usages in the
core sources.

| Comparison | Reference NPS | Candidate NPS | Median gain |
|---|---:|---:|---:|
| V2 vs V1, depth 8 | 1,840,118.5 | 2,267,531.5 | +23.23% |
| V2 vs V1, depth 9 | 1,972,529 | 2,190,431.5 | +11.05% |
| V2 vs original production core, depth 9 | 334,379 | 2,309,729.5 | 6.908x |

The depth-8 run has more host noise, so use the depth-9 result as the more
conservative incremental speed estimate. At depth 9, all six V2/V1 pairs
favored V2, with identical 763,364 nodes.

Native fixed-policy end-to-end benchmark versus ORIGINAL: 8 games, 3 runs,
median 2.86867 -> 0.54974 seconds (5.218x). Exact match of 918 plies and
288 samples per run. Additional 64-opening differential against original
again matched all 7,984 plies and 2,513 samples. Search and UCI test suites
passed, including mate over stalemate, zugzwang, rule-50 and horizon mate,
legal PV, stop and ponder. The full A1/A2 NNUE and perft tests were run on V1;
the unchanged move generation and evaluator are inherited by V2. Final
Windows CTest, an 8-worker throughput trial, and independent Ryzen results remain
required.

## A2 candidate not promoted
Also tested delaying construction of the post-move 12-bitboard snapshot until
a king bucket is actually crossed. A2 incremental/full-refresh and SIMD
tests passed. The same N3 H128 exactly widened into A2 showed +5.58% at depth
8 and +1.01% at depth 9, with some paired losses. This is too noisy to promote.
Raw medians are preserved; the evaluator change is NOT included in V2.

Do NOT overwrite the active frozen Windows generator. The direct sustained
native ratio on this small isolated Xeon pilot is promising but NOT a local
Ryzen 5700X or actual deduplicated-positions/hour guarantee. See V1's adoption
procedure: exact-policy local parity, isolated worker benchmark, safely finish
the active chunk, separate new campaign, all quality gates, preserve existing
data. The final-milestone path bug fix is separate: codex/n4-milestone-safety.
No Elo gain has been measured.
