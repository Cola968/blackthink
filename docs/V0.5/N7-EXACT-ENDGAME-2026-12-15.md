# N7 exact endgame pilot (KPK / KQK / KRK), 2026-12-15

**Experimental, default OFF, not an N6 release fix.** Parent: ce2c46a22b145a1c72c045e2d48e13d146b188cf (exact RC1). No foreign engine code, neural weights, training labels or external tablebase files were incorporated into Blackthink. Independent finite-state retrograde construction. Public background: https://www.chessprogramming.org/KPK and https://www.chessprogramming.org/Retrograde_Analysis. Stockfish 11's historical KPK bitbase is only an external test oracle; separate comparator is not linked into Blackthink.

## Modules
- KPKBitbase (spin 0/1, default 0): finds the least winning attractor for K+P vs K; other legal states draw. Conversion distance in plies, not distance-to-mate. All promotions checked, avoiding immediate capture or stalemate. Direct root move selection and main/qsearch probes.
- KXKBitbase (spin 0/1, default 0): separately computes K+Q vs K and K+R vs K using exact retrograde distance-to-mate. Root policy minimizes winning mate distance or maximizes losing mate distance. Also probes main/qsearch.
- Unrestricted graph solutions ignore the halfmove counter, so actual use is deliberately conservative near rule 50 and with reversible repeated positions; terminal conditions take priority. No probe with excluded move or explicit mate-search request. Root respects searchmoves; options clear search state. Tables generated in memory before search (no external downloads), only if enabled.
- KPK uses a high synthetic WDL score below mate band, not cp magnitude or a mate prediction. KXK returns mate scores with ply adjustment. Impact on aspiration, TT, timing and larger positions is not established; candidate remains opt-in.
- Exactly three pieces, no castling rights. Does not solve 8-piece case 442 or the general N6 tactical/quiet-defense errors.

## Verification
Linux g++ 14.2.0, C++20, -O3 -march=native -pthread, local isolated Linux environment. Both new exhaustive tests, existing C++ search and UCI tests passed. No Windows, match, holdout or time-based promotion claim.

| Family | Legal normalized graph states | Strong-side wins | Max distance (plies) | Legal root checks across both colors | Terminal checks |
|---|---:|---:|---:|---:|---:|
| KPK | 331352 | 222564 | 38 to conversion | 662660 | 44 |
| KQK | 368452 | 345404 | 20 to mate | 734432 | 2472 |
| KRK | 399112 | 376868 | 32 to mate | 797656 | 568 |
| Total | 1098916 | 944836 | — | 2194748 | 3084 |

For KPK all 331352 legal normalized states matched the separate Stockfish 11 KPK reference, 0 mismatches. KQK and KRK compared against production legal move generation and graph WDL/DTM Bellman conditions and known maximum mate lengths; not compared with an external tablebase. No exhaustive repetition-history simulation.

## Reproducible sample from game graphs
Seed 20261215; 90 legal nonterminal positions per family, 30 each winning, drawing and losing for side to move; all 270 FENs unique. H512 RC1 net 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9, one thread, 128 MiB hash, 25000 nodes, search cleared between positions/arms. Same binary; both flags off vs on. Moves scored by exact game graph, not Stockfish estimates. Distance differences counted only when WDL was nonzero and preserved. See sample.tsv.

| Family | RC1 WDL errors | Both on WDL errors | RC1 nonoptimal conversion/mate distance | Both on nonoptimal distance |
|---|---:|---:|---:|---:|
| KPK | 0 | 0 | 0 | 0 |
| KQK | 0 | 0 | 30 | 0 |
| KRK | 0 | 0 | 19 | 0 |

49 suboptimal mate-distance choices corrected, no WDL win/draw/loss improvement in this sample. Stratified game-graph sample, not a population or Elo estimate.

## N6 504 development suite (unchanged H512 net)
Fixed 25k node screen, 1 thread, 128 MiB, no move overhead, cleared search state. Exact RC1 moves reproduced for 504/504 with both flags off. All returned moves legal. Official gross verdicts reused only for previously judged exact FEN/move pairs from Claude's existing 2x2 results. No new official judge run; unknown cases explicitly separated.

| Mode | Known gross | New unjudged | Changed moves | Known rescued | Known new gross |
|---|---:|---:|---:|---:|---:|
| 0 off | 24 | 0 | 0 | 0 | 0 |
| 1 KPK | 24 | 1 | 3 | 0 | 0 |
| 2 KXK | 24 | 1 | 2 | 0 | 0 |
| 3 both | 24 | 3 | 6 | 0 | 0 |

Combined changes: position 79 b1b3 -> b1b6 (unjudged), 109 c3c2 -> c3c4 (known non-gross), 174 e6f5 -> f2a7 (known non-gross), 214 e6f5 -> e6d7 (unjudged), 220 g3f4 -> g3h4 (unjudged), 253 f5d7 -> e7d7 (known non-gross). **No original 24 errors repaired.** Combined official total could be 24–27. No claim of solving N6, no default enablement, no change to main or bot.

## How to reproduce
Build as usual with CMake, run ctest -R '^(kpk|kxk|search|uci)$' --output-on-failure. Optional tools can be compiled with the bt_core static library and its includes (same flags as engine):
- tools/n7_endgame_sample.cpp: run with the pinned H512 .bnn.
- tools/n7_endgame_screen.cpp: run with net, mode 0/1/2/3, TSV of index + FEN (no header), and budget 25000 or 12ms.
- tools/n7_kpk_dump.cpp: emits normalized legal KPK states. The separate sf11-reference-compare.cpp artifact can be compiled against Stockfish 11's own bitboard/bitbase objects in an independent external checkout; pipe the dump into that comparator. This is a test-only link, not an engine dependency.

Next gate: independently judge 3 changed unknown moves, fixed-time checks, Windows and paired matches plus fresh holdout before considering enablement. No CPU/GPU work on the user's Windows machine and no changes to Claude/Codex branches.
