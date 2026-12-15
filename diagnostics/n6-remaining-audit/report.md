# N6 remaining-error audit: promotion threat, forced mate, qSEE witnesses
Date 2026-12-15. Parent 9b59e32d809718cd743a630d283fd97ff9730dcf.
All release options default OFF. No main/Claude/Codex branch changes, no live deployment.

## Input and controls

H256 C_R2-calibrated.bnn SHA256 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5;
H512 h512-scratch-25m.bnn SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9.
Linux GCC 14.2.0, C++20 -O3 -march=native -pthread, 1 search thread, 128 MB TT, cold search per FEN, 25k node limit. Reuse only identical official SF19 FEN/move adjudications from parent diagnostics; new pairs remain pending. No new SF19 executable run, time-based test, holdout or SPRT in this session.

15 H512-only gross misses where H256's selected move is officially nongross: h512-unique.tsv. 195 free and 420 equal-depth root-restricted interventions. Baseline 15/15 exact parity (move/score/depth/nodes); all 420 completed requested depth (2M cap). Forced scores are selective-search values, not oracle minimax. Free intervention picks H256 known-good move in 9 of 15 across at least one arm (13,138,149,180,211,295,302,318,361; remaining 6 no such rescue). Forced scores should not be confused with original-budget free search.

## Case 13: verified repair

Root old f5g7 official gross, b7g7 official nongross. Free base f5g7, depth7 +361. Equal-depth forced old +331, good +175; no-RFP old +16, good unchanged.
Exact node FEN 8/1R6/4N2k/p2p4/P7/7P/1P1p1KP1/4r3 w - - 2 49
Key 10520871045819774174, depth3 ply6 alpha330 beta331 static628, RFP return388. Skipping ONLY this node/depth/window in forced bad search yields +99 (vs +175 forced good); baseline +331. Cold node replay RFP-off 301 (fail low), full-window RFP-off -809. At depths 1 and 2 likewise base 548/468 vs control 528/348, beta540/399. Counterfactual opponent's legal d2d1q SEE +850, larger than static surplus 297 at depth3. Do not equate full window with exact minimax.

New option GuardRFPPromotion=1: reject RFP when legal post-pass promotion SEE consumes entire static surplus over beta. Fast penultimate-rank pawn prefilter; no pass score, no FEN whitelist. Red/green test at all three windows plus free 25k root: green b7g7 depth8. Two-net 504 screen: H256 18 -> 18, H512 24 -> 23, no new gross, no pending pairs, 2/4 changed moves. This is the best isolated candidate here, not a release approval.

## Case 149: confirmed missed mate in two, NOT repaired at original budget

Forced a1e1 depth7 +124 vs old e6f7 +254; all main SEE pruning exemptions +281. Exact trace delta minimization from 4127 legal rejected sites to one key 13795973779189258420, raw move 3892 = e7e8, SEE -450. Single whitelist forced score +321, drop only site returns +124. Both depth7. FEN r6k/3rQ1pp/8/8/8/pBnq2P1/2R2P1P/4R1K1 w - - 0 48. Legal evasion enumeration proves e7e8+ a8e8 (sole legal reply) e1e8#; a real mating line pruned under SEE. The exact whitelist still picks old e6f7 at unrestricted 25k. A general experimental option GuardMainSEEMate2=1 protects SEE-negative checks with exactly one legal reply and actual mate in one thereafter; retains only, does not return artificial score. Forced good +237 (still below old +254), free root unchanged. Across 504 each net no confirmed savings and one shared pending regression pair 228 d6h6; do not enable. Correct misleading old comment claiming all checks are exempt (actual original check was mate-in-one only).

## Case 361: causal 3-site set, no general fix yet

Free 25k base c7e7 depth8 -107. Exempt all rejected qSEE captures -> c3d4 depth6 -139. Complete 10438 site whitelist reproduces all-off exactly. Reduce to three sites (dd361-witness.tsv and selected trace); joint exemptions c3d4 depth7 -119. Each drop-one control returns c7e7, at original 25k. F7g6 SEE -230 and F7e6 SEE -20 at two distinct boards; all are nonchecks. No single site asserted sufficient, no FEN-key whitelist as production fix, no universal SEE threshold change. Fixed-depth free-result and exact ranking remain different questions. Counterfactual pass has no imminent mate in one in these positions.

## Combined candidate and decision

GuardRFPPromotion=1 + previously isolated GuardQSEEKingDeflection=1:
H256 17 known gross + 1 previously gross pending (upper 18); H512 22 known gross + same previously gross pending (upper 23). Confirmed case13 saved H512, no confirmed new gross errors; pending exactly case251 d8c8. This is same pending adjudication as strict deflection in previous branch. If approved nongross, H256=17 and H512=22. If gross, H256=18 and H512=23. Recommend isolated promotion guard for next 12ms/holdout/SPRT; combined optional after official pair. Keep mate2 experiment off. Do not claim Elo or all errors solved.

## Reproduction

From repo root, for each runner (including tests), compile like:
```sh
g++ -std=c++20 -O3 -march=native -pthread -Isrc tools/n6_remaining_audit.cpp src/{search,position,movegen,see,tt,eval,evaluator,nnue,sha256}.cpp -o remaining-audit
# Set N512/N256 to verified network paths.
D=diagnostics/n6-remaining-audit
./remaining-audit "$N512" "$D/h512-unique.tsv" free
./remaining-audit "$N512" "$D/h512-unique.tsv" forced
# Compile tools/n6_rfp_remaining_witness.cpp with same engine sources:
./rfp-remaining-witness "$N512" "$D/case13.tsv" forced "$D/rfp13"
# Compile tools/n6_remaining_see_ddmin.cpp similarly:
./remaining-see-ddmin "$N512" "$D/case149.tsv" main forced "$D/dd149"
./remaining-see-ddmin "$N512" "$D/case361.tsv" q root "$D/dd361"
# Compile tools/n6_rfp_promo_screen.cpp similarly:
./remaining-guards-screen "$N512" H512 diagnostics/n6-eval-role/suite.tsv promo_guard
./remaining-guards-screen "$N512" H512 "$D/case149.tsv" mate2_guard 7
# Use arms mate2_guard, promo_and_see for the separate/combined screen.
# tests/test_n6_rfp_promotion.cpp same sources, run with H512 exactly.
```
Selected witness event rows, complete minimization runs, summary JSONs and all screen result moves/scores included; raw full trace hashes in raw-trace-sha256.txt. Only selected events committed to limit repo size; runners reproduce complete data. Naive sweeps stopped early in favor of successful delta minimization; those incomplete sweeps not used as evidence.
