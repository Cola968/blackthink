# V17 results — independently verified 2026-12-09

336 attempted games. 323 ended, 13 unfinished. All moves and results independently checked. Seven screens, no confirmation or promotion.

| Network | Candidate | Test | Games | Elo (exploratory 95% paired bootstrap CI) |
|---|---|---|---:|---|
| N2 | bad2 | 12k nodes | 48 | 0.0 [0.0, 0.0] |
| N2 | margin12 | 12k nodes | 48 | 0.0 [0.0, 0.0] |
| N3 | moves24 | 3+0.03 | 48 | 30.3 [-30.3, 92.8] |
| N2 | moves24 | 3+0.03 | 48 | 21.7 [-43.7, 88.7] |
| N2 | soft100 | 3+0.03 | 48 | -84.7 [-180.9, 0.0] |
| N3 | soft75 | 3+0.03 | 48 | 15.1 [-61.0, 84.7] |
| N2 | soft75 | 3+0.03 | 48 | 33.2 [-50.0, 120.4] |

Degenerate [0,0] in fixed-node screens reflects all complete pairs scoring 0.5 in the observed sample, not proof of equivalence or true zero uncertainty. No aggregate N2/N3 Elo. TimeMoves=24 is the most promising small N3 screen, +30.3 [-30.3,92.8]; SoftUse=75 is +15.1 [-61.0,84.7]. Neither is confirmed. Next: held-out 10+0.1 test for TimeMoves=24. No change to main or Lichess bot.
