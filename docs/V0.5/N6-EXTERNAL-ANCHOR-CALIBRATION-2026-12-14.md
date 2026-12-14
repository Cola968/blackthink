# N6 external anchor calibration — 2026-12-14

## Result
48 completed games at 10+0.1 seconds against five independent engines, 17 wins, 13 draws, 18 losses. All games ended in checkmate or threefold repetition; no time losses or unscored games. 6,644 plies recorded; minimum remaining clock 8.475 ms.

| Opponent | CCRL Blitz 1 CPU anchor (2026-12-12 list) | W/D/L from Blackthink perspective | Points |
|---|---:|---|---:|
| Weiss 1.0 | 2896 ±17 | 4/1/3 | 4.5/8 |
| Laser 1.3 | no comparable current entry | 5/5/2 | 7.5/12 |
| Stash 27.0 | 3049 ±16 | 4/4/0 | 6/8 |
| Weiss 1.3 | 3138 ±15 | 4/3/5 | 5.5/12 |
| Stockfish 11 | 3564 ±15 | 0/0/8 | 0/8 |

Conditional external-anchor estimate (36 rated games): 3085.8569782240456 Elo. Opening-cluster bootstrap 95% sample interval [2969.7094894322845, 3228.565736628374] with 10,000 resamples and reported anchor uncertainty. This is NOT a CCRL rating or a formal demonstration of >3000 CCRL Elo. The interval does not capture time-control/hardware/engine-configuration transfer bias. Laser is excluded from fitting, not from reported games. Current reference list: https://computerchess.org.uk/404/rating_list_all.html (CCRL Blitz, calibrated 2+1; this run deliberately used ultra-fast 10+0.1 instead).

## Reproducibility
- Frozen engine source: 4e362dbc7bc46daf894ace680e2f42e33888a8b1
- Linux binary SHA256: d283c8c5de660a2fbbe1bd743405ce334a7390a3b0ba96f83164e2d751ba5ac1
- H512-25M SHA256: 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9
- Tested prepared configuration HistGravity=1, Futility=1, SEEPrune=1, TM07=1, ThreatOrdering=1, ThreatLMR=1, NodeTM=0, no tablebases, own book and ponder off; 1 thread and 64 MB hash per engine; 20 ms Move Overhead where advertised. Source builds of original opponent releases; Laser default BufferTime and Weiss internal defaults retained.
- Color-paired six generic opening lines, four for eight-game opponents. Actual elapsed wall time charged. Fresh UCI processes; legal board outcomes only, claim_draw=True. Up to nine simultaneous single-thread games on cloud/Linux; not owner Ryzen/Windows hardware; possible scheduling variation.
- Fit uses expected score logistic with draws as 0.5 and fixed external anchor ratings. Opening-cluster bootstrap is conditional on model assumptions. Laser's archived ratings from different lists are not substituted.
- No changes to engine or main, live configuration, training, or user's CPU. New Claude PGO/performance work is not included in this match. The existing 25k quality gate remains separate.
- Recommended next gate: 200–400+ games against independent near-strength anchors with matched time controls and calibrated hardware; CCRL submission separate.

## Evidence
- [Match harness](artifacts/N6-external-anchor-match-2026-12-14.py)
- [Rating estimator](artifacts/N6-external-anchor-rating-2026-12-14.py)
- [40 game records](artifacts/N6-external-anchor-games-40-2026-12-14.jsonl)
- [8 Weiss 1.0 game records](artifacts/N6-external-anchor-games-weiss10-2026-12-14.jsonl)
