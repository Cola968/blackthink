# Second direct calibration: V11+N3 at 10+0.1 (2026-12-09)

**Historical provisional result 2455.1 Elo, 95% paired bootstrap CI 2377.3–2525.0.** 120 games, 67/28/25 W/D/L, 81/120 points (67.5%). Same six CCRL Blitz reference binaries, verified frozen V11 binary and N3 net, same opening/color pairs, Hash=16 MB when exposed, one thread, same concurrency=7 and Xeon 8573C. Time control doubled to 10+0.1. Reference ratings and exact runner in parent directory. One reference (Robocide) time forfeit, zero Blackthink forfeits. All 120 PGNs legal and matching records.

| Engine | Anchor | W/D/L | Score |
|---|---:|---:|---:|
| BadChessEngine | 1927 | 16/4/0 | 90.0% |
| Zugblitz | 2182 | 13/6/1 | 80.0% |
| Robocide | 2180 | 11/3/6 | 62.5% |
| Cinnamon | 2324 | 9/5/6 | 57.5% |
| Loki | 2426 | 13/5/2 | 77.5% |
| Supernova | 2679 | 5/5/10 | 37.5% |

Matched clock comparison to prior provisional 2432.8 Elo at 5+0.05: +22.2 Elo, 95% opening-block bootstrap interval [-72.3,+115.8]. No statistically established clock effect. Same engine and model, not an engine-strength improvement. Neither value is an official CCRL or Lichess rating; reference hardware and clock mismatch not accounted for by these statistical intervals.

**Protocol defect discovered:** the old loop `board.outcome(claim_draw=True)` automatically claimed draws on hypothetical next moves. All 24 repetition draws and the one fifty-move draw ended before actual occurrence/100 halfmoves; 3 insufficient material draws were legitimate terminal draws. The original 5+0.05 run likewise had 29 early claims. The effect on rating direction or magnitude is not known. These two raw result sets are preserved but not accepted as corrected calibration. The corrected runner uses actual third occurrence/100 halfmoves. A fresh complete run is required, not selective rescoring or relabeling historical games.

PGNs are partitioned into three 40-game files; join them with one extra newline between parts to reconstruct original SHA256 762ceec30e1d23da9da1a740f3d7279d025ca31c7111cc8d31e3b2769a0a75f5. JSONL SHA256 ae928ee1942aa26334534893800e2d7a322f16185f66b62a1430aab7754004ff. Calculation: parent `calibrate.py` with parent ratings and this directory's manifest/JSONL. All production processes untouched.
