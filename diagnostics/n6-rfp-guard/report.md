# RFP cutoff guards — experimental screen, 2026-12-15

Exact H512-25M SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9, engine SHA256 16de4fc660e56388228d77e394db10643eebb5219ed7aed75bc544a2dd418b15. G++ 14.2 C++20 O3 DNDEBUG pthread. Parent cb87a3e5653c243e0f4cc4c59d575d154cc765f3. Source defaults unchanged. Causal witness in `chatgpt/n6-rfp-witness-20261215`, commit f723033415f45487ebf00cde50950b8f1d1ad455. The witness is a counterfactual full-depth child after the original 100k budget, not proof of rescue of the original final root move.

## Experiments

RFPGuardSlack adds a requirement to the cutoff threshold, preserves the original fail-soft return value. RFPForkGuard checks a symmetric pawn/knight attack on at least two own non-pawn non-king pieces, including a queen/rook. It disables RFP only for this shape. No extra full move generation in the predicate. The guard generalizes a specific witnessed false cutoff; no position-specific lookup is used. It is not a general tactical safety test. Both default off. RFP depth caps and cutoff-only slack tested separately. 504 dev FENs fixed 25k nodes, Threads 1, Hash 128, fresh game before every FEN. New default-off build preserves baseline move/depth/score/reported nodes on 504/504. Seven fresh arms (3528 searches); 54 newly forced SF11 scores at 200k nodes, using original exact cached ref/forced-move scores on identical FENs where available. Supplemental judge definition reference >= -150 and loss >= 150 cp. Official SF19 judge unavailable; retain only verified original position/move labels. Not a holdout.

| Arm | Supplemental gross /504 | Saved/new vs H512 | Known official gross / unknown |
|---|---:|---:|---:|
| H512 baseline | 12 | 0/0 | 24/0 |
| BadCaptOrder=2 | 11 | 2/1 | 18/42 |
| RFP depth cap 2 | 14 | 1/3 | 22/8 |
| RFP depth cap 4 | 13 | 0/1 | 23/1 |
| RFPGuardSlack=33 | 13 | 1/2 | 17/28 |
| RFPGuardSlack=97 | 15 | 2/5 | 18/27 |
| RFPForkGuard | 12 | 0/0 | 23/3 |
| BadCaptOrder=2 + RFPForkGuard | 10 | 2/0 | 17/43 |

Combination changes six choices vs standalone BadCaptOrder=2; one supplemental gross rescued, zero added, no officially confirmed net rescue. Index 127 reference loss 170->19 in SF11, 130->0 official (neither official gross); index 169 old move official gross 243 cp, candidate unknown. Even if all 43 unknown candidate labels were favorable, official gross count >=17, missing target <=8. List of 43 pending FEN/move pairs included. 

## Practical/control exact-history replication

120 historical practical events, 107 matched controls; clustered, mostly reused from prior experiments; 454 100k and 227 500k new searches. Reference agreement counts (not actual mistake numbers):

| Arm | 100k practical | 100k control | 500k practical | 500k control |
|---|---:|---:|---:|---:|
| H512 baseline | 47 | 36 | 70 | 46 |
| BadCaptOrder=2 | 55 | 43 | 78 | 47 |
| RFPForkGuard | 46 | 34 | not tested | not tested |
| BadCaptOrder=2 + RFPForkGuard | 54 | 42 | 76 | 46 |

Supplemental 1M-node SF11 changed-decision judge (fresh unrestricted and fresh forced searches with exact history, Threads1 Hash32, SHA c3736d3eea3a860631db2b419b3ed97f3f9abae38b2318525e378548315abe1f). Only the 46 changed choices vs BadCaptOrder=2 over both budgets (39 historical cases) need reevaluation; unchanged choices cancel. Scores are not official and forced scores may exceed unrestricted score; loss clamped to zero.

| Cohort | Changed decisions | Old gross | New gross | Saved | Newly gross |
|---|---:|---:|---:|---:|---:|
| 100k practical | 8 | 4 | 2 | 3 | 1 |
| 100k control | 8 | 0 | 3 | 0 | 3 |
| 500k practical | 16 | 4 | 6 | 2 | 4 |
| 500k control | 14 | 0 | 0 | 0 | 0 |
| Total | 46 | 8 | 11 | 5 | 8 |

Net three new gross errors overall. Relative to standalone BadCaptOrder=2, practical saved/new 5/5, control 0/3. Reject fork guard as release candidate.

## Paired match smoke test

24 rule-adjudicated complete games, same binary and frozen network; 12 existing openings with both colors, fixed 25k nodes/ply, 1 thread Hash128; candidate BCO2+fork vs BCO2. W/D/L 5/15/4, score 52.08%, point estimate +14.5 relative Elo; paired bootstrap (20k repetitions, seed 20261215) illustrative 95% score interval 39.58–66.67%, Elo -73 to +120. Insufficient for strength/equivalence claim, not time-control SPRT.

## Decision

4209 fresh fixed-budget candidate searches, 54 newly forced 200k SF11 scores, 39 supplemental 1M reference/forced batches (46 changed decisions), 24 paired games. No release change. BadCaptOrder=2 alone remains better justified, but not accepted: still 18 known official gross errors and 42 unjudged choices. H256 net and exact original official SF19 judge missing. No valid claim about retained +52 Elo. Further experiments must be anchored in causal evidence; distinguish RFP cutoff eligibility from its returned score.

JSON summaries, CSV decisions, changed-move full judge output, pending official worklist and complete game trajectories supplied. Reuse parent `tools/n6_candidate_screen.py`, `n6_candidate_judge.py`, `n6_candidate_match.py`, `n6_candidate_pack.py` and `n6_candidate_practical_summary.py`, new `tools/n6_changed_judge.py`. Use exact prior suite and practical-controls manifest; all arms and budgets shown in CSVs and summaries.
