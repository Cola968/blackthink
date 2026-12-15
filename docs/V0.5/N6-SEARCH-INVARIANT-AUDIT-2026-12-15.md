# N6 search invariant audit — 2026-12-15

## Scope and release status

Independent Linux audit of exact RC1 `ce2c46a22b145a1c72c045e2d48e13d146b188cf`. No Windows CPU/GPU job started, no training, no main merge, no bot change. Compiled with g++ 14.2.0, C++20, `-O3 -march=native -DNDEBUG -pthread`, one search thread, 128 MB hash, cleared per position, explicit original NNUEs. H512 SHA256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; H256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`. Original Linux baseline reproduces all 1008 cached official moves. This is not a Windows PGO or official 12-ms run. No Elo claim, SPRT, fresh holdout or release approval.

## A. SEE promotion recapture — confirmed incorrect arithmetic, fixed

Original `src/see.cpp`: ordinary threshold-swap early exits do not correctly handle a promotion on the opponent's recapture. In the legal FEN `7k/8/8/8/8/7K/p7/Rq6 w - - 0 1`, `a1b1` takes a queen (+950), and black's pawn takes a rook and promotes (-500-850), so the exchange is -400 cp. Original `see_value` returns -20000, and even threshold -1000 is incorrectly rejected. Green: -400 at threshold -400, false at -399. The fix uses bounded ordinary legal same-square capture recursion only when a potential pawn recapture exists on the promotion rank, with optional stopping, actual promotion gains and legal moves. No global pruning change. It remains a static same-square approximation, not complete tactical search.

Red/green test: `tests/test_see_promotion_threshold.cpp`, both colors, 2501 thresholds per color, and a subsequent recapture of the promoted queen (+550). Red exits 4, green 0. Independent Python-chess legal-capture oracle, seed 20261215, 1000 deliberately promotion-heavy valid generated boards/moves: red 360 mismatches, green 0. This is a targeted synthetic set (not representative of normal games; reachability of random FENs not proved). Reproduction: compile `tests/n6_see_promotion_batch.cpp` against `position.cpp movegen.cpp see.cpp` from each revision; run `python tests/n6_promotion_see_differential.py RED_DRIVER GREEN_DRIVER` with python-chess installed.

## B. Graph-history TT contamination — confirmed in both directions; experimental fix rejected for play

Two legal reversible three-ply paths from different roots converge on `8/8/8/8/8/8/2k5/Kr6 w - - 3 3`, with only `a1a2` legal. In one path this repeats the first search-path position, in the other it does not. Main search and qsearch incorrectly transfer cached scores between the two histories. RC1 full-window history result 0, subsequent no-repeat null-window warm 0 vs cold -442 (main); reversed sequence warm -523 vs cold 0. Qsearch warm 0 vs cold -522; reverse warm -522 vs cold 0. Both are concrete wrong-side-of-window outcomes. `tests/test_tt_history_context.cpp` on branch `chatgpt/n6-tt-context-control-20261215` reproduces both directions. Experimental context-key control incorporates known reversible path and game/search boundary in TT key; it passes both main/qsearch directions. Not a complete proof of 50-move, hash collision, missing game history, or arbitrary search soundness; existing rule50 buckets unchanged. It sacrifices transposition sharing.

A less invasive taint-propagation control (skip storing when a consulted subtree used repetition) fixes one direction but fails reverse qsearch: not sufficient. Strict context control fixes the two-direction test but fails three existing `test_search` checks: Fine #70 within 4M, zugzwang mate in 16, and pawn ending Kb1. It passes perft and N6 correctness. Do not merge either candidate. Preserve the regression witness for future efficient history-aware bounds; do not conclude GHI explains all suite blunders.

## C. Quiescence at 99 halfmoves — confirmed, fixed

Under RC1's convention (draw after 100 halfmoves unless mate), noncheck qsearch stand-pat at halfmove 99 can give a false winning cutoff although every legal nonzeroing move draws. It can also omit quiet pawn moves (reset clock) or quiet mate. FEN `7k/8/8/8/8/8/R7/K7 w - - 99 50` red full and null-window score +516, green 0. With extra pawn red +635, green +657; with mate-in-one red +532, green mate 31999. Fix treats the 99-halfmove horizon as a forced real move: generates all legal moves, disables stand pat and capture-only filtering there; preserves terminal checkmate vs stalemate. Four explicit checks `tests/test_qsearch_rule50.cpp` pass. All 1008 move/score/depth/node tuples in 504 suite unchanged (max root halfmove 69). This fixes a true boundary error but is not a solution to the original 24.

## D. Diagnostic switch defects — fixed, default parity

RC1 `diag_no_ttcut` disables main-search cutoff only; `qsearch` still accepts the cached score. Injected TT test: cold +516, enabled +1234, old disabled +1234, new disabled +516. `diag_no_lmr` is checked only in integer LMR branch; move the check outside fractional/integer fork. Fractional LMR is OFF in RC1 (no default effect). Separate diagnostic branches and tools sometimes already have explicit `no_qtt`; do not invalidate those experiments. New default precisely matches all 1008 move/score/depth/node tuples. Use the corrected option for future combined-cutoff comparisons.

## E. 504 position search screens, 25k nodes

Official cached verdicts only where the candidate move has a cached verdict; unknown remains unknown. Counts include known gross only (not definitive total if unknown). Original 24 H512 / 18 H256. All variants isolated from exact RC1 except final stack A+C+D. No candidate meets <=8/504. No judge substitution.

| Variant | H512 changed | H512 known gross / unknown | H256 changed | H256 known gross / unknown |
|---|---:|---:|---:|---:|
| SEE promotion | 1 | 24 / 1 | 1 | 18 / 1 |
| TT taint only (reject) | 45 | 24 / 16 | 56 | 20 / 19 |
| TT strict history key (reject) | 46 | 23 / 17 | 58 | 19 / 23 |
| Qsearch rule50 | 0 | 24 / 0 | 0 | 18 / 0 |
| Diagnostic default | 0 | 24 / 0 | 0 | 18 / 0 |
| Stack A+C+D | 1 | 24 / 1 | 1 | 18 / 1 |

TT taint H512 rescues 211, new 56; H256 rescues 20/380, new 10/149/347/453. Strict H512 rescues 138/302, new 306; H256 rescues 20, new 10/295/453. Strict context completed depth decreases 8.49->8.14 (H512), 8.28->8.01 (H256). Reject. A+C+D stack matches SEE-only screen in all 1008 depth/score/node/move tuples. The one changed position on both nets is 354: new g2f3. Supplemental SF11 5M scores g2f2 -60, g2f3 -85, b1d2 -197; not official SF19 verdict, no conclusion of gross regression from this comparison. Existing `test_search`, `test_n6_correctness`, `test_perft` all passed on SEE-only and combined stack. `test_uci` and all three new regression executables also passed on the combined stack (direct compilation/run, not full CTest).

Full diagnostic TT cutoff-off H512 504: old main-only off 24 known gross/21 unknown; new main+Q off 21/25 (74 moves changed, known rescues 13/295, known new 5/336/384/469). Case 209 g5e3->g5f4 (supplemental SF11 5M: -393 vs -156, reference g5d2 -77); not official verdict. Q-only off keeps g5e3, so cannot say Q-TT alone causes 209. Q-only off 24/16; q-PV-only cutoff guard 23/4 with 7 moves changed; 420 candidate b1f5 independent SF11 -277 vs original -280, no rescue shown. No generalized TT shutdown recommended.

## F. Independent reference search — core failure partition, not a single-bug explanation

New `tools/n6_reference_qsearch.cpp`: direct per-move full-window negamax with only alpha-beta cutoffs, no TT, RFP, NMP, LMR, Futility, SEE, history, aspiration, PVS, or check extensions; quiescence searches all legal captures/promotions and all check evasions, standard stand-pat when allowed, explicit terminal/repetition/rule50. This is exact only for the defined finite-depth NNUE + qsearch model, not ground-truth chess. 24 RC1 H512 gross moves paired with a previously known non-gross alternative (209,442,466 official stated reference), not new holdout. Per forced move at each depth cap 2M nodes; exact completed values only. At d6 23/24 pairs complete, known good move higher in 9, known bad higher in 14. 212 good move aborted (not treated as zero). At depth 1: 11 good/12 bad/1 tie; d2 11/13; d3 11/13; d4 8/16; d5 10/12/2 tie. This is evidence against selectivity alone, not proof of network-only defect or a quantified partition at identical node budgets: a full-depth good move can cost far more nodes, and finite horizon remains.

| Core case | H512 exact d6 bad / ref | H512 exact d8 bad / ref | Interpretation |
|---|---:|---:|---|
| 209 | -262 / -258 | -267 / -276 | Close, unstable; at d6 reference uses 143031 nodes vs bad 12934. Budget/horizon matters. |
| 442 | -41 / -115 | -53 / -135 | Wrong rank remains with all selective rules absent. d10 -136 / -215 (1.96M / 1.28M nodes). Prior official ref and SF11 root check differ. |
| 466 | -140 / -171 | both abort at 4M | d7 -142 / -145, almost tied, deeper selective search recovers reference; no precise single-bug claim. |

442 d10 reference PV comparison: after `d5f6 a4c2`, black's `f6e4` and `f6g8` tie -215 at independent d8; at d9 -208 vs -246. Earlier deep Stockfish11 comparison shows f6e4 draws, while Blackthink's chosen f6g8 continuation loses. At root d10 the d5f6 line selects the latter continuation, reaching a leaf where H512 gives -215 and SF11 finite search returns a very large negative upper bound. Conversely the c5c4 line selects a different White response from SF11 and reaches a pawn-only leaf where H512 -136, SF11 0. This is a concrete path/rank discrepancy, not evidence that the two chosen PV leaves are the objective root scores. Earlier broad pure-pawn-classical switch rescued 442 but regressed; a new independent transition-only two-ply extension at shallow material liquidation also fails (H512 25k/100k/400k all c5c4; H256 none d5f6). Reject.

## G. Public source comparison (concepts only, no code copied)

- Stockfish `src/search.cpp` blob `d439f453deda2cf30f05e24117d7e1028f840d6e`: 786+ upcoming repetition; 948-950 partial GHI workaround (high rule50 no TT cutoff); 1782-1785 non-PV Q TT guard. https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp
- PlentyChess `src/search.cpp` blob `608de3414fbc4c8f21aff19605d741afe9d606d9`: 275+ downgrades potentially false decisive TT scores near rule50; 460+ rule50 hashed buckets, 470 non-PV Q TT guard; 618+ anticipates repetition. https://github.com/Yoshie2000/PlentyChess/blob/main/src/search.cpp
- Berserk `src/search.c` blob `2185d71e9c40bd4b5690bd7713b405f472940738`: 577+ depth/bound and cut-node checks; 1018+ non-PV Q TT guard. https://github.com/jhonnold/berserk/blob/main/src/search.c

These are examples of safeguards, not proof that wholesale adoption helps Blackthink. Independent Q-PV guard screen above did not show a rescue and must not be merged on authority of other engines.

## H. Handoff and decision

Three independently validated fixes (A,C,D; two diagnostic switches in D) in `chatgpt/n6-search-invariant-audit-20261215`; context GHI control independently preserved but rejected. Keep RC1 as release freeze pending Windows build, official adjudication of changed case 354, 12ms check, and SPRT. Need not repeat broad sweeps. For the 14 wrong-rank pairs, inspect finite-depth PV leaf/path disagreement and independent data/feature representation beyond plain SEE/RFP. For the 9 correct-rank pairs, compare the earliest failing bound at identical completed depth and budget; prioritize 251, 138, 302 where reference margin is clear. No new training on the 504 suite. Do not label the complete N6 blunder problem solved; no <=8 outcome has been demonstrated.
