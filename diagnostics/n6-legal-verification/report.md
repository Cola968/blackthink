# N6: evaluation/horizon and root allocation isolation (2026-12-15)

Exact H512-25M SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9. Parent cdcc57b95ef5a5af2f8a211a6abdcbebec739050. All builds G++14.2 C++20 O3 DNDEBUG pthread. No production changes. Official SF19 binary still not locally present. This is diagnostic work on already selected dev/historical cases, not a held-out test.

## Independent output-head audit

Decode actual BTNN weights and independently evaluate all eight output heads using scalar Python/NumPy, correct side order and king bucket. 731 root cases (504 dev, 227 historical practical/control), each with played/known alternatives; 2193 board evaluations. Near an NPM bucket boundary (within 2 points), 19/24 official RC1 gross roots have median adjacent-head absolute difference 34 cp, zero >100; 348/480 nongross roots median 28.5 cp, 36 >100. Practical roots near boundary: 79/120 median 20, controls 74/107 median 28.5. This does not support a large discontinuity explaining the identified misses.

487 distinct exact prior single-cutoff replay rows (overlap sample/exhaustive deduplicated); independent Python raw eval equals C++ trace 487/487. Seven verified local false cutoffs (all from one exhaustive selected child, not seven independently sampled games); adjacent-head median gap 10 cp vs 37 in remaining 480. Hypothetical symmetric linear blending across 1/2/3/4 NPM points on either side of threshold would prevent 0/7 false cutoffs by their original beta/threshold; it would prevent 1/1/12/27 of remaining 480 cutoffs. The adjacent heads are counterfactual, potentially outside their own training domain. Side-to-move swapped output: false cutoffs median sum 70 cp vs rest 53; removing half the tempo excess above 60 cp would prevent 1/7 false and 18/480 other original cutoffs, NOT the root-crossing witness. No eval blend or tempo correction promoted or tested as a full engine; these localized diagnostics do not exclude every eval calibration problem.

## RFP with a check of a real legal move

Witness FEN `r4k1r/1pqb1B2/p3p3/3n2B1/PbNn4/5N2/2Q2PPP/R4RK1 w - - 1 20` local static evaluation +260, beta -243, full depth-1 fresh-FEN search (including qsearch) -248; depth2 -465. Important: FEN replay is not the full historical path. This suggests checking an actual playable move rather than relying solely on static eval. Candidate RFPLegalVerify=1/2 tests the first one/two ordinarily ordered legal moves only at depth>=3 eligible RFP nodes; null-window child qsearch at -beta,-beta+1; no TT reads/cuts/stores in the probe, all probe nodes count; if no candidate reaches beta, continue normal search. Accepted cutoff return unchanged. All new flags default off; no claim of mathematical beta validity beyond the heuristic.

Candidate binary SHA256 63114a288916142244000a2f869674730ba122f6188e38681d8b49eab981fdc2. 1512 fresh 25k searches across three arms, exact default-off parity 504/504 move/depth/score/reported nodes. Both verify modes change 10 root moves; official gross known minimum 24, 3 unknown. Supplemental SF11 (existing 200k reference/forced cache, same prior method): base 12, both verify modes 13, each 1 rescued and 2 new; mean capped loss 29.15 -> 29.04. Known official paired saved/new 1/1. Reject general guard as release candidate (official <=8 fails even if all unknown favorable). 

Official cache extension: 106 forced-judge rows published by Codex on `codex/n6-h512-search-diagnostics` (60 BCO2 + 46 Root History). 95 distinct FEN/move pairs with matching FEN, exact official reference, and original gross flag; 67 new labels, zero gross conflicts. Repeated forced evaluations can differ in centipawns, so only gross consistency claimed. BadCaptOrder=2 now 24/504 official, 0 unknown; BCO2+fork 23 known gross, 2 unknown. No retroactive SF19 claims based on SF11 scores. Original official score files and provenance are included as compact rows.

Exact-prefix child replay: apply `causal-replay.patch` on prior witness branch at f723033415f45487ebf00cde50950b8f1d1ad455; replay binary SHA256 e13bb412ce5914e59df46803559b7f1f7a887ff811eaaa9be5187a5615b68af5. Filter12/13 only verify inside target full-depth child, filter0 replay. 48/48 prefix-verified, 16/16 control exact score/cost. Both legal verification filters cross original alpha in 4/9 selected RFP-responsive practical child events, 0/3 unresponsive and 0/4 controls. Median cost ratio across responsive practical 1.54x/1.56x. Witness 500-382:34 at100k: normal full-depth root child return243, cost514; verify1/2 return244, cost3463/3361; original root alpha243. This is a counterfactual full-depth child after the original budget, not proof actual 100k final reference saved. Extra nodes and changed downstream trajectories mean global verification may hurt. 

## Forced-root evaluation depth curve

211 distinct decision rows with reference != played (120 practical, 91 controls; repeats by FEN possible); 16 controls already have identical moves so excluded. Both moves searched independently on SAME binary and full historical UCI position, fresh game before each, 1T Hash128, `go depth 6 nodes 50000 searchmoves <move>`. Forced scores can differ from unrestricted root choices; not exact minimax truth and reference choice is historical, not proof every alternative is wrong. Complete paired depths 1..6 on all rows, independently repeated depth1/2 844/844 score+reported-node parity. 844 fixed-depth/ceiling searches across two audit stages. Quiet practical subset 107:

| Depth | Reference higher | Tied | Reference lower | Median ref-minus-played cp |
|---|---:|---:|---:|---:|
| 1 | 22 | 0 | 85 | -72 |
| 2 | 26 | 0 | 81 | -65 |
| 3 | 32 | 0 | 75 | -57 |
| 4 | 32 | 2 | 73 | -44 |
| 5 | 29 | 1 | 77 | -43 |
| 6 | 35 | 1 | 71 | -35 |

Not a root-order issue alone: forced separate searches still favor played moves until these depths. Shallow full-window root ordering using the same evaluator may misrank these quiet references. Does not distinguish intrinsic eval miscalibration from selective subtree/search horizon; exact H256 paired comparison needed.

## Oracle root priority (diagnostic, never deploy)

Apply `root-oracle.patch` to parent cdcc57...; binary SHA256 4a27879b59562ad2cb89919ba02fce67892fe8d59a64461003c802019d849466. 642 fresh 100k searches (214 quiet historical events incl 107 practical/107 controls, three arms). Preserve move set, full search, all flags; from depth3 only promote known reference quiet to first or second (after hash/PV if available). This uses privileged reference data and is NOT accepted as a candidate. Default-off move/depth matches history-preserving archive 214/214.

| Cohort | Normal | Oracle first | Oracle second |
|---|---:|---:|---:|
| Practical | 40/107 | 59/107 | 48/107 |
| Control | 36/107 | 65/107 | 43/107 |

Practical gains/losses first 19/0, second 9/1; controls 29/0, 12/5. Oracle can bias selection of a control reference as strongly as practical; counts are reference agreement, NOT gross errors. 48 practical events still choose another move even when reference first. No point training simple root ordering from forced shallow score ranking alone.

## Next decisive test, needs exact original H256 (C_R2)

H256 SHA256 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5, exact official SF19 SHA256 45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0 (source: official acceptance/handoff). Neither binary/file present in this isolated workspace. Run `tools/n6_paired_net_curve.py` twice on identical RC1 executable and manifest, with respective --expected-net-sha. Compare within-case depth-dependent reference vs played delta, material phase, persistent error; preserve full histories and exact budget. Only if H256 sees references earlier, evaluate hybrid pruning/ordering with H256 uncertainty check while preserving H512 leaf evaluation, measure wall-clock cost and error tradeoffs. If both nets fail, prioritize deeper selective subtree evidence instead. No external judge labels used as training material. Do not waive original <=8 official gate or +52.6 Elo preservation test; no Lichess deployment. For immediate optional gameplay, user may decide to use already accepted N5.1 separately, not label it N6 repair.

Data: CSVs preserve decision-level results; source patches specify parent, scripts reproduce all stages with same hashed artifacts. No main / official release changes.
