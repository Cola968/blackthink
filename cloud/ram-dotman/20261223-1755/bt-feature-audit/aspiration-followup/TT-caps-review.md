# Independent review, previous TTQuietHist screen caps
Replayed recorded moves using python-chess 1.11.2, no engine runs, no result changes. All five final boards were legal, non-terminal, had no actual threefold or currently claimable 50-move termination. They reached predeclared 300-ply cap; no crash or forfeiture.
| Pair | Candidate color | Final White vs Black material excluding kings | Halfmove clock |
|---|---|---|---:|
| 25 | Black | Q vs R | 96 |
| 47 | Black | B+P vs B+P | 98 |
| 52 | White | R+N vs R | 20 |
| 59 | White | B+P vs B+P | 1 |
| 63 | Black | Q vs bare king | 1 |
Some endgame material advantages are pronounced but outcome cannot be rewritten using heuristic evaluation or material; no retroactive adjudication. Pair25/47 were approaching actual rule-50 claims. The original 47W/30D/46L/5 censored and 48.4375–52.34375% score bounds remain valid. No replay or extension of those original match games for tuning/training.
