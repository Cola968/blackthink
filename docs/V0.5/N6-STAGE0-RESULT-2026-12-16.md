# Stage 0 result: is data quantity the bottleneck? (2026-12-16)

Data: 800,000 selected own-teacher-labelled human positions (progressive labeling, rule T=60; cost-cap waiver owner-approved 2026-12-16, quality criteria all passed), packs 64k / 250k / 648,197 train + common 20k validation; byte reconciliation PASS, game overlap 0, suite-key hits 0. Training: H512 BT-A2 warm start from C_R2, guards on, score-only (S) and wdl-control (W) arms; no search/engine change; RC1 exe with swapped nets, Threads 1, Hash 128, Move Overhead 0.

## Validation loss (lambda 0, common validation file; teacher C_R2 = 0.006880)
64k 0.006846 | 250k 0.006437 | 648k 0.006258. Falls with data (-9 % vs teacher at 648k), but slowly.

## Gross blunders (A = RC1/H512-25M baseline; exact McNemar vs A)
| set / budget | A | C_R2 | S64 | S250 | S648k | W64 | W250 | W648k |
|---|---|---|---|---|---|---|---|---|
| 504 @25k | 24 | 18 | 19 | 19 | 25 | 20 | 19 | 23 |
| 504 @12ms | 23 | 19 | 19 | 19 | 24 | 22 | 20 | 22 |
| 515 @25k | 16 | 19 | 17 | 24 | 20 | 22 | 19 | 16 |
| 515 @12ms | 15 | 15 | 17 | 23 | 18 | 20 | 18 | 16 |
All McNemar p >= 0.18. Every net rescues 8-16 and breaks 9-19 positions: churn, no net gain.

## Conclusion (measured only)
- Within 64k-648k human-position labels there is NO learning curve in gross blunders: counts stay 16-25 and do not fall as validation loss falls. More data of this kind (up to ~0.65M) is not the measurable bottleneck for the blunder suites.
- Not shown: that 25M+ or on-policy self-play data cannot help; strength (Elo) was not measured for these nets (none passes the suite filter that justifies a SPRT). Pre-registered expectation (18-28, <=8 unlikely) held.
- Together with the Stockfish control (SF 2-8 vs 15-25) the suites measure something the label-regression loss does not reduce; the primary criterion for Gen 2 is therefore game strength (SPRT/gauntlet), as decided by the owner.
- No net here is a release or SPRT candidate on blunder evidence; they remain `eligible_for_offline_chess_tests_only`.
Artifacts: artifacts/n6-stage0/ (dev-504.json, suite-515.json, reconcile.json, verify.json, gate-pilot100k.json); tool tools/n6_stage0_summary.py.
