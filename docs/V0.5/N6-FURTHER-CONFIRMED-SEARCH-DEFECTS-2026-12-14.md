# N6 further confirmed search defects — 2026-12-14

Scope: independent Linux research on frozen source 4e362dbc7bc46daf894ace680e2f42e33888a8b1, H512 SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9. No production changes or owner CPU processes. Experimental candidates separate; no claim of Elo gain or release approval.

## A. SEE prunes legal mate captures

Frozen see.cpp attackers_to / see_ge uses pseudo-legal capture sequences; does not exclude pinned recapturers or account for all illegal recaptures. qsearch search.cpp:252 unconditionally discards captures with negative SEE even if checking/mating. Deterministic FEN 7k/R6p/1K3n2/8/7Q/6r1/8/B7 w - - 0 1: h4h7 (Qxh7#) legal mate in one; f6 knight is pinned along diagonal a1-h8. SEE=-850 cp. H512 unrestricted full-window qsearch returns +2172 cp, not mate, 19 nodes. Independent legal board checks and generated search fixture verify actual mate. Another FEN 8/8/8/4r3/2Kp4/4p3/3R4/1k1N1Q2 w - - 0 1, Nxe3# SEE=-210, qsearch +1142 rather than mate in 1. Random deterministic valid positions: 7 selected mating captures all negative SEE. Full-window qsearch found mate in 2/7 positions (alternative mating moves), missed 5/7. This selected witness suite is NOT prevalence evidence.
Experimental candidate exempts checking captures from SEE and QDelta in qsearch; 7/7 correctly recognize mate. Existing test_search passes. In 10 constructed predecessor cases at depth 1 original root chose a move allowing opponent immediate mate and candidate avoided it. All 10 original positions corrected at 500 nodes, hence no demonstrated high-budget root gain. Real match scans: 3321 Blackthink roots, 785 legal non-promotion captures with no immediate legal recapture checked; 2 negative SEE inconsistencies. One was Blackthink's actual correct Nxe6+ in game 19 vs Weiss 1.3, judge +485. Another Rxd4 in game 18 was not chosen or judge-best. No proven contribution to the seven practical match blunders.
504 development gate at 25k nodes (source defaults, hash128, overhead 0, cold each root): reference 504/504 movements reproduce, 25/504 gross. QSEE check candidate changes 22 moves; 22 known gross, 9 unjudged => actual range 22–31; two known rescued (180,251), one known new (62); two formerly gross moves among unknown (149,416). This is not a quality pass. No holdout/SPRT. This broad check exemption can change efficiency; consider exact targeted pin/king/SEE handling instead; don't treat it as final optimized implementation.

## B. Rule-50 boundary invalidates speculative RFP/NMP bounds

Frozen search.cpp:438 RFP and 466 NMP have no rule-50 safety guard; position.cpp:377 sets halfmove=0 in null move, so NMP explores a counterfactual far from the real draw boundary. In FEN 7k/8/8/8/8/8/R7/K7 w - - 99 50, 15 legal moves, all nonzeroing, none mate. The defender can claim a draw after any move. H512 static eval +562. Direct nonPV negamax null window alpha=99 beta=100 at ply1: depth 2 with RFP returns +402 after 1 node versus 0 when RFP disabled; depth 7 with RFP disabled NMP returns +593 after 4 nodes versus 0 when NMP also disabled. Same incorrect bounds at halfmove98. Real game 31 vs Weiss 1.3 at ply286 FEN 8/8/8/8/4b3/4r3/R4k2/K7 b - - 97 143: independently verified White can force no-reset draw before boundary; H512 RFP +347 vs +50 with RFP disabled; isolated NMP +388 vs +94 with disable (all using same null window; scores below +100 are fail-low, not exact evals). Actual game ended draw by repetition; not proved this issue caused lost win. Experimental guard pos_.halfmove+depth+2<100 for RFP/NMP: synthetic both 0, real position +96/+90 below cutoff. Existing test_search passes; 504 choices exactly unchanged (25/504). Buffer chosen as diagnostic, not full mathematical solution for extensions, TT, qsearch, and claims. Do not blanket-disable pruning.

## C. Smaller independent edge cases

- Recapture promotion missing in SEE (see.cpp: balance update for recapturing pawn): 4k3/8/8/8/8/8/pR6/1r2K3 w - - 0 1, Rxb1 evaluated SEE=0. Legal axb1=Q+ leaves no recapture; correct material difference -850 cp given engine piece values. Correct this separately with exact regression.
- Dead position recognition position.cpp:200–205 only handles <=1 minor, not all bishops on same square color and no other material. FEN b7/k2B4/8/8/2K5/8/8/8 w - - 0 1 is dead; insufficient_material returns false; 25k search score +39cp. Lower urgency: both bishops on same-colored squares, no mating possible. Extend dead-material rule without incorrectly treating opposite-colored bishops or KNN vs K as dead.

## Handoff
Separate these from earlier TT mate repetition defect. Port regressions first. Test minimal fixes individually, Linux/Windows, mate/repetition/50-move, perft and NPS, 504 unchanged gate, independent holdout and time SPRT if promising. Do not combine speculative patches or retrain H512. 
Files:
- [SEE mate regression](artifacts/N6-further-SEE-mate-regression-2026-12-14.cpp)
- [SEE mating fixtures](artifacts/N6-further-SEE-mate-fixtures-2026-12-14.txt)
- [SEE root traces](artifacts/N6-further-SEE-root-reproductions-2026-12-14.jsonl)
- [SEE real game cases](artifacts/N6-further-real-SEE-cases-2026-12-14.jsonl)
- [SEE check guard experimental](artifacts/N6-further-SEE-check-guard-experimental-2026-12-14.patch)
- [Rule-50 regression](artifacts/N6-further-rule50-regression-2026-12-14.cpp)
- [Rule-50 guard experimental](artifacts/N6-further-rule50-guard-experimental-2026-12-14.patch)
- [Promotion SEE / dead material regression](artifacts/N6-further-misc-rules-regression-2026-12-14.cpp)

Build C++ regression probes from pinned source with -std=c++20 -O3 -march=x86-64-v3 -DNDEBUG -pthread -Isrc and core sources excluding main.cpp; include bits/stdc++.h before private/public macro. Pass H512 BNN as argv[1] to first two; SEE-mate fixture file via stdin. Misc probe requires position.cpp, movegen.cpp, see.cpp and no network.
