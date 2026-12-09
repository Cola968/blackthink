# Corrected direct experimental N3 calibration (2026-12-09)

**Accepted corrected quick estimate: 2487.4 Elo [2432.2,2552.0], paired bootstrap 95% CI.** 120 fresh completed games, 75 wins, 19 draws, 26 losses, 84.5/120 points (70.42%). This supersedes both provisional runs for the quick 5+0.05 baseline; it is not an official CCRL or Lichess Elo. Reference hardware/time mismatch and local build differences are not covered by the statistical interval. Do not equate this directly with the old 2627 extrapolation or use the earlier two runs as accepted strength measurements.

| Engine | CCRL anchor | W/D/L | Score |
|---|---:|---:|---:|
| BadChessEngine 0.4.4 | 1927 | 18/2/0 | 95.0% |
| Zugblitz 1.3.2 | 2182 | 14/4/2 | 80.0% |
| Robocide 0.4 | 2180 | 13/3/4 | 72.5% |
| Cinnamon 2.4 | 2324 | 9/3/8 | 52.5% |
| Loki 3.0.0 | 2426 | 14/3/3 | 77.5% |
| Supernova 2.4 | 2679 | 7/4/9 | 45.0% |

Gate: 120 fresh games, six informative opponents, 60 complete color pairs, legal and matching PGNs and results. Blackthink clock forfeits 0, Supernova 1. Sensitivity if the reference forfeit were a draw: 2482.7 Elo. Outcomes: 100 checkmates, 14 actual threefold repetitions, 5 actual 50-move draws, one time forfeit. Original first and second runs were not selectively corrected or merged. Exact same V11+N3 binary/net, reference binaries, opening seed and 5+0.05 clock as initial calibration; corrected loop uses actual threefold occurrence/100 halfmoves, with checkmate precedence. Three unit regression tests pass. Same 7-concurrency, 1-thread, 16 MB Hash where supported, Xeon 8573C. Full-strength UCI refs; official CCRL source list 2026-12-05, https://computerchess.org.uk/404/. This is a fixed 120-game exploratory gauntlet, not a 400-game formal release gate or an official CCRL submission.

Artifacts: corrected runner `sprt.py` and `gauntlet.py`, `test_adjudication.py`, original `../calibrate.py`, `../ratings.json`, `../openings.txt`, this manifest and JSONL, `audit.txt`, `result.txt`, and split PGNs. Reconstruct PGNs with one extra newline between parts. SHA256 original PGN: 9a068c2e49640f64c37d4728067555c3079c2a4ef7ef17b15695094f0465d9d2. JSONL SHA256 fa0051251a70afbce7b6b3c3d5c8e5da7e3bbbaaeb95bb6d53a2cb8603e11e7a. Calculation: `python ../calibrate.py --games games.jsonl --ratings ../ratings.json --manifest manifest.json --boot 10000`.

No production or N4 training resources used or changed. The endgame audit in `../endgame/HOLDOUT-RESULT.md` independently demonstrates a targeted conversion weakness and offline tablebase remedy. It is not a measured Elo improvement and the prototype is not integrated into the production engine. For N4, compare with this corrected runner and separate matched N3-vs-N4 strength tests, followed by longer clock calibration.
