# N6 – engine-code comparison and TT-informed RFP veto (2026-12-15)

## Decision

A specific, reproducible RFP false fail-high from original gross-error case 13 is corrected. The free 25k root search changes from the cached-rejected move f5g7 (563 cp loss) to the cached-accepted b7g7 (0 cp loss). Case 180 is also rescued (211 -> 25 cp loss). The same restricted intervention rescues H256 case 20 (184 -> 51 cp). This is not a solution to all 24 errors. No release recommendation, no main merge, no Windows or GPU jobs, no claim of Elo gain.

Two branches: exact RC1 `ce2c46a22b145a1c72c045e2d48e13d146b188cf` + one default-off UCI option `TTRFPVeto` (`chatgpt/n6-rfp-tt-veto-rc1-20261215`, source head 176d09e80f22cc69fb63840205c38e8a4667ee35); experimental comparison stack based on `c6fcc2dce2388c29e548c2e852393c620f52d5cf` (`chatgpt/n6-engine-comparison-20261215`, source head 71e05e707d9d7b3ea5106f0e2bd1a1283aaf8169). The latter includes the previous separately tested SEE-promotion and rule50 fixes. No third-party code or network weights copied. Current license undecided.

## Source comparison (read through GitHub/Composio)

- [Stockfish search.cpp](https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp), blob d439f453deda2cf30f05e24117d7e1028f840d6e: upcoming-repetition at main/Q entry (~787,1737), corrected static evaluation (112,888–904), protection for TT contexts near rule50 (~948), RFP checks quiet TT move (~1055).
- [Stormphrax search.cpp](https://github.com/Ciekce/Stormphrax/blob/main/src/search.cpp), blob 9101fded72e1a59889a1efa11ba6d17341357c26: upcoming repetition (~635,1487); correction history in main and qsearch; directional TT score substitution in qsearch (~1544–1556); complexity-dependent RFP margin (~840–855).
- [PlentyChess search.cpp](https://github.com/Yoshie2000/PlentyChess/blob/main/src/search.cpp), blob 608de3414fbc4c8f21aff19605d741afe9d606d9: upcoming repetition (~335,618); corrected static evaluation in both search domains (~477–498,738–758); correction value can influence LMR (~1108).
- Berserk search source was also inspected for qsearch TT, RFP and LMR behavior; no implementation imported.

Blackthink's previous main search uses a simple static eval minus depth margin for RFP even when a recent TT search supplies contradictory evidence. The experimental veto does not alter the raw NNUE, margin, training, TT layout, move order or search budget. For a non-mate upper/exact bound at depth >= max(1, requestedDepth-2), use the smaller of the raw/corrected static evaluation and TT score as the optimistic pruning input; do not use a lower bound to manufacture evidence that the eval is too high. This is a conservative heuristic, not a proof of minimax soundness for every position. No-FEN, move or suite-specific logic is present. `TTRFPVeto=1` affects RFP only. The comparison branch `TTEvalVeto` modes 0 off, 1 RFP+NMP, 2 RFP-only, 3 NMP-only, 4 RFP decision-only (original fail-soft score unchanged). `CorrHist=2` applies existing correction history consistently in qsearch; `QPVTTGuard=1` suppresses open-window qsearch cutoffs. All new options default off. Prior q-PV-only intervention from earlier audit was reconfirmed, not a wholly new hypothesis.

## Causal witness: case 13

During the actual 25k search, first recorded veto at node 4068, ply 8, depth 1, window [526,527], position `8/7k/6N1/p2p4/P7/7P/1P1p2P1/6K1 w - - 2 50`. Static eval = 622; margin 80; old RFP return 542 >= beta 527. TT upper=529 at depth 1, which cannot directly cut at alpha 526 but contradicts static eval. Independent legal full-window depth-1 negamax with unpruned captures/promotions/check evasions at the horizon, no TT/RFP/NMP/LMR/SEE/history, returns exact 503 for that finite model (71 nodes). Not a chess oracle. Controlled C++ witness seeds that same TT bound: mode 0 returns 542 from 1 node; mode 1 exact-RC1 candidate returns 510 from 35 nodes (< beta). Control with no TT entry, wrong-direction LOWER score 500, or too-shallow UPPER score 529 (depth 0) all still return 542 from 1 node. Therefore this is specifically the recent contradictory upper bound, not indiscriminate no-RFP. Mode 4 in comparison branch produces the same witness and all 504 root moves as mode 2 on both nets; a score-only dampening control does not rescue either H512 case. The veto decision itself is causal. In a deduplicated sample of 17 shallow d1/d2 vetoes from case 13, independent finite depth reference gives fail-low in 9 (2/5 d1, 7/12 d2), no abort. Not all vetoes are false cutoffs; the same test for case 180 has finite depth score +9 >= beta -9, so its root rescue is a search-policy effect, not proof of a locally false cutoff. Case 206 also not a demonstrably false cutoff (reference +473 vs beta +363).

## All 504 positions (25k nodes, 1 search thread, 128 MB hash, cleared per position)

Original net SHA256 H512 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; H256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`. Linux g++ 14.2.0, C++20 -O3 -march=native -DNDEBUG -pthread. Cached official move verdict reused only when exact move has a verdict. Unknown never assumed non-gross. Counts stay incomplete if unknown. All 504 legal moves. No fresh holdout or official SF19 judge available here.

| Arm | H512 known gross / unknown | H256 known gross / unknown | Known rescues H512 / H256 | Known new H512 / H256 |
|---|---:|---:|---|---|
| Exact RC1 | 24/0 | 18/0 | – | – |
| Exact RC1 + RFP veto | 22/2 | 17/0 | 13,180 / 20 | none / none |
| Previous invariant stack | 24/1 | 18/1 | – | – |
| RFP+NMP veto | 21/17 | 17/9 | 13,180 / 20 | none cached / none cached |
| RFP-only veto | 22/3 | 17/1 | 13,180 / 20 | none cached / none cached |
| NMP-only veto | 23/16 | not run | none / – | none cached / – |
| RFP decision-only | 22/3 | 17/1 | 13,180 / 20 | none cached / none cached |
| Score-only dampening | 24/1 | not run | none / – | none cached / – |
| Old correction history | 25/7 | not run | none / – | 110 / – |
| Correction in main+Q | 23/18 | not run | 138,180 / – | 56,110 / – |
| Q PV TT guard | 23/5 | 19/4 | none confirmed / none | none / 347 |
| Upcoming repetition + full taint | 16/38 | 16/38 | 138,180,211,318,361,420 / 20,251 | 5,62,110,304 / 149,290,347 |
| Upcoming repetition + only zero-dependent store suppression | 24/12 | 18/11 | 180 / 20 | 110 / 71,149 |
| Quiet TT move blocks RFP (alone) | 24/3 | not run | none / – | none cached / – |
| Quiet TT move guard + RFP veto | 24/3 | not run | none / – | none cached / – |

Exact RFP changes six H512 moves vs original RC1: 8,13,138,149,180,206; 138 and 149 remain gross. H256 changes exactly one. Unknown 8/206 on H512. Supplemental SF11 (not official) 5M nodes: case 8 free, old and new -13 cp; case 206 free +5330, old f7e6 +4796, new f7f6 +1297. Both look winning but the new move is materially worse by this finite judge; **potential regression**, not proof of non-regression. Official SF19 must judge it. Combined RFP/NMP also produces a new alarming 464 (SF11 1M old +3, new -310); split RFP-only avoids it. No use of SF labels to train engine. 354 unknown on previous invariant stack, not exact RC1. Local 12ms single sequential screen is noisy and incomplete (stack comparison H512 off 24 known/24 unknown vs RFP-only 22/28; H256 19/11 vs 19/9). Not official Windows 12ms, not a demonstrated time-budget win. Mean completed depth at 25k approximately unchanged (exact RC1 candidate H512 8.488, H256 8.268).

## GHI analysis and rejection

The existing two-history legal witness is an actual TT history-dependence bug. Own sorted immutable reversible Zobrist-delta lookup and upcoming draw recognition repair both directions main/Q in that witness. 375024 eligible legal and 174545 ineligible legal moves checked against actual make/key, zero mismatches; captures/pawns/castling-right changes excluded. Full taint avoids storing history-dependent scores but fails Fine70, zugzwang mate16, and pawn ending Kb1. Move-only TT hints still fail those three. Suppression limited to history-dependent zero returns keeps Fine70 and Kb1 but fails mate16 and creates new gross errors; not a full GHI solution. All rejected, stored as experiment patches only (not active in either branch). The draw detection is not by itself a validated fix to all 24 cases. An earlier strict context-key experiment likewise failed the three endgames. Preserve move ordering and exact score context as separate properties in any future attempt.

## Regression and handoff

Exact source branch: `test_search`, `test_n6_correctness`, `test_perft`, `test_uci` direct Linux builds/runs all pass with default off; UCI option smoke passes (`TTRFPVeto` 0..1). Witness includes on/off and three negative controls. Previous invariant-stack builds with RFP-only enabled by default passed `test_search`, `test_n6_correctness`, `test_perft`; comparison branch default off passed all four. Baseline default repeated 504 moves identical on H512. Some alternatives regress, so not combined or enabled by default. Windows owner: first adjudicate exact-RC1 cases 8 and 206 at official SF19 config, then paired 504@25k/12ms, 515 and independently sealed 600, throughput and non-regression SPRT, keeping CPU/GPU coordination. If 206 is gross, reject release and investigate the difference instead of adding a FEN exception. Case 13 passes a local causal test but global threshold <=8/504 is still unmet. Do not tune on sealed holdout. No GPU jobs or user PC touched.
