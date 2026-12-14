# N6 external match move-quality audit — 2026-12-14

48 games from the frozen H512 external calibration, both sides, excluding 8 fixed book plies/game: 6,644 analyzed moves, 3,321 by Blackthink. Independent judge Stockfish 11 SHA256 c3736d3eea3a860631db2b419b3ed97f3f9abae38b2318525e378548315abe1f, 1 thread, 32 MB hash, fresh position history and new game per search. All legal game moves after opening screened at 50k nodes, separate unrestricted and actual root-move searches (same node budget; identical move reuses score); 72 single-legal-move positions counted as non-errors without search. 254 moves with >=100 cp estimated loss screened again at 500k; 17 near practically relevant thresholds examined at 2M. Last available deeper judge result replaces earlier score. These are screened estimates, not exhaustive 2M searches. Mate scores mapped to signed +/-10000 only for classification (not a literal cp loss), same-sign mates do not count as a loss. Gross = loss >=200 cp. Practically relevant = gross and best > -300 cp and played < +300 cp; arbitrary explicit descriptive thresholds, not a standardized blunder definition. Not a direct comparison with the deliberately hard 504-position suite.

| Side | Moves | Gross after confirmation | Practically relevant | Games with practically relevant loss |
|---|---:|---:|---:|---:|
| Blackthink | 3321 | 30 (0.90%) | 7 (0.21%) | 7/48 |
| Opponents | 3323 | 26 (0.78%) | 3 (0.09%) | 3/48 |

Of 30 Blackthink gross losses, 20 were already <= -300 cp, 3 remained >= +300 cp. 41/48 games had no practically relevant loss by this gate. Opponent figures are not a fair comparative Elo-quality metric: SF11 is both judge and one opponent, and positions are not difficulty-matched.

Opponent breakdown (Blackthink moves, gross, practical):
Laser 1.3 835/0/0; Stash 27.0 495/1/0; Stockfish 11 516/13/1; Weiss 1.0 547/7/2; Weiss 1.3 928/9/4.

Seven deep-confirmed cases (scores from mover perspective):
- Game 5, Weiss 1.3, black 42...Rb4 vs ...f6: -194 to -441 cp, lost.
- Game 18, Weiss 1.3, black 66...Rd1 vs ...Nd2: -199 to -737 cp, lost.
- Game 19, Weiss 1.3, white 40.Kxg4 vs Ke2: +602 to +278 cp, still won game.
- Game 31, Weiss 1.3, black 126...Bd5 vs ...Bd1: mate in 16 to +95 cp, drew.
- Game 32, Stockfish 11, black 24...Ba3 vs ...c5: -161 to -713 cp, lost.
- Game 41, Weiss 1.0, black 62...Qc1 vs ...Qxf3+: mate in 3 to 0 cp, drew.
- Game 46, Weiss 1.0, black 13...Qb4 vs ...Qc7: +107 to -173 cp, lost.

The apparent Stash 52nd-ply blunder did not survive 2M confirmation (-74 vs -137 cp). The two missed mates are priority reproduction cases, especially mate in 3. No claim of shared search-code cause, or guaranteed exact blunder rate. No production modification; no new match games or training.
Evidence:
- [Audit code](artifacts/N6-external-game-blunder-audit-2026-12-14.py)
- [Complete compact move scores](artifacts/N6-external-game-blunder-scores-2026-12-14.csv)
- [Deep case traces](artifacts/N6-external-game-blunder-deep-2026-12-14.jsonl)
- [Match calibration](N6-EXTERNAL-ANCHOR-CALIBRATION-2026-12-14.md)
