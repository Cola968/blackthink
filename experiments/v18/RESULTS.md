# V18 results — N3, 2026-12-09

304 attempted games, 292 ended and 12 unfinished. All recorded moves, board-terminal outcomes and flag evidence independently checked. No candidate accepted; all intervals cross zero.

| Candidate | Control | Games | Elo (exploratory paired 95% bootstrap CI) | W/D/L + unfinished |
|---|---|---:|---|---|
| corr | 12k nodes | 48 | 7.2 [-43.7, 58.5] | 18/13/17 + 0 |
| counter | 3+0.03 | 80 | 19.9 [-24.9, 65.3] | 26/27/22 + 5 |
| counter | 12k nodes | 48 | 33.2 [-33.2, 102.1] | 18/14/13 + 3 |
| qcheck | 12k nodes | 48 | 0.0 [-58.5, 58.5] | 17/14/17 + 0 |
| moves24 | 10+0.1 | 80 | 24.2 [-43.7, 93.9] | 28/25/23 + 4 |

TimeMoves=24 reproduced a positive point estimate on fresh openings at 10+0.1 (+24.2) after +30.3 in the prior 3+0.03 screen. CounterMove +33.2 fixed nodes and +19.9 timed. Neither is statistically confirmed. Do not mix timing controls or add effects to calibration ratings.
QCheckCapture correctly identifies forced mate in all four symmetry variants and reports no mate in four matched nonmate controls; old version missed the four mates. Classical and N3 regression passed. The fixed-node pilot has 0.0 Elo; keep as optional experiment, not a strength promotion. Default-off fixed-depth bench exact. Resume unit and runtime no-op tests passed (remaining pairs=0).
No main / bot changes.
