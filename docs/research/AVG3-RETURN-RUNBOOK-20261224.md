# Runbook: when avg3.pt and the Mirror AVG3 .bnn are on a private branch. RESEARCH_ONLY

Tool: `tools/local_champion_ab.py` (checks the champion SHA-256 values, the holdout re-check and, for A/B, identical
positions; trains from the champion checkpoint; matches every arm against the unchanged champion at fixed nodes and under
time control; KEEP_CHAMPION unless both intervals are above zero). Dry run passed with a stand-in; not yet run on the champion.

| arm | owner's name | data | status of the data |
|---|---|---|---|
| reference | unchanged MAX-A2 | - | needs the two files |
| `A-old` | more high-quality data | new positions, original labels | positions to be agreed with Ram |
| `B-40k` | 40k teacher | the same positions as A-old, 40k labels | teacher of Ram's 40k labels not yet confirmed |
| `C-div` | diversity and epochs | few rows per game, many games; checkpoints 4/8/16 | generation recipe exists |
| `D-ext` | stronger external teacher | same positions, Stockfish labels | only after the pilot shows a gain; kept separate |

Order on arrival: 1) SHA-256 check of both files; 2) relabel the A-old positions with the champion itself as an extra
teacher (strongest own teacher available then); 3) holdout re-check of all packs; 4) run; 5) external calibration of any
arm that passes, same setup as `tools/research_scaling/calib.sh`.
Champion files are only read. Nothing is promoted or made a default.
