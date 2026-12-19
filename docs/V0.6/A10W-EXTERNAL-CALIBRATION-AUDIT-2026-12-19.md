# A10W + Singular external-calibration reconciliation (preliminary)

**Reviewed:** 2026-12-19, Europe/Berlin  
**Binary:** `ecee1183d9cbc03639902d5387fb18e13397ceddd98608e6b2a961ac47b8bb50`  
**Net:** `7bba17ce3bacee802fc81a84745efeb7240405ad581ce93fbb2245603938dcc3`  
**Manifest conditions:** 10+0.1, one thread, 64 MB hash, paired openings, Singular=1. The published results are internal local calibration, not official CCRL Elo.

## Count reconciliation

The issue report states **2,500 games**, while the seven enumerated opponent rows sum to **1,900**:

| Opponent | W/D/L (Blackthink perspective) | Games | Relative Elo (95% interval) |
|---|---:|---:|---:|
| Fable 5.2 | 1/48/151 | 200 | −338 [−393,−294] |
| Opus 5.5 | 11/99/190 | 300 | −239 [−275,−207] |
| Sonnet 5.5 | 22/135/143 | 300 | −149 [−179,−120] |
| Koivisto 8.0 | 0/29/171 | 200 | −443 [−519,−388] |
| Stash 30 | 150/117/33 | 300 | +143 [+112,+177] |
| Stash 33 | 99/124/77 | 300 | +26 [−2,+53] |
| Stash 37 | 22/146/132 | 300 | −134 [−162,−107] |

Listed subtotal: **305 wins, 698 draws, 897 losses = 1,900 games**. The report's claim of 2,500 therefore leaves **600 games unexplained**. Do not treat the pooled report value (−8 [−20,+3]) as fully reconciled until the remaining 600 results, PGNs or an explicit exclusion are supplied. The accessible workspace contains no corresponding `.pgn` or `calib-night-20261218` raw-data file, so game-by-game loss analysis cannot be independently reproduced here.

The reported Sonnet `invalid ponder move` messages were examined in the existing issue note: the parser retained the legal bestmove, the match summary recorded zero forfeits. This is a protocol warning, not a demonstrated forfeit.

## Stash-anchor proxy

The three listed Stash rows account for 900 games. Current CCRL 40/15 entries report Stash 30.0 = 3153 ±16, Stash 33.0 = 3273 ±14, and Stash 37.0 = 3419 ±11. Adding the corresponding local relative Elo point estimates gives anchor-implied values of 3296, 3299 and 3285. Their unweighted mean is about **3293**, with sample standard deviation about **7 Elo**. Combining the per-row match intervals with the CCRL anchor uncertainties gives a simple independent-error weighted center around **3292 ±23 Elo (approx. 95% statistical interval)**.

This is only an **unofficial CCRL-anchor proxy**, not an official or directly comparable rating:
- local matches were 10+0.1; CCRL 40/15 uses a very different time control and test pool;
- engine build/hash-at-test-time and opponent hashes were not captured in the original manifest (the opponent hashes are post-run checks only);
- paired openings and relative-Elo estimation choices need raw manifests/PGNs to audit;
- the 600-game discrepancy and missing PGNs may change both the pooled result and causal loss analysis;
- the three Stash anchor errors are correlated through the CCRL list and are not truly independent samples.

Do not convert this proxy into product copy or claim a certified rating. A full calibration requires exact per-game results, PGNs, contemporaneous hashes, versions and a predeclared rating model.

## Loss diagnosis status

No PGNs were found in the accessible workspace, and the issue summary does not contain move-by-move game records. Therefore the loss causes against Fable, Opus, Sonnet and Koivisto remain **NOT ANALYZED**. The current evidence gives only aggregate losses; it cannot distinguish tactics, slow strategic drift, endgames or time management.
