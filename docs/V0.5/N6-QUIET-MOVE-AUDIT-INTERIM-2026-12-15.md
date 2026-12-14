# Interim real-game quiet-move pattern
At the snapshot of 797 unique deeper Stockfish 11 500k move confirmations (out of 1,820 suspects selected by the complete 29,696-move 10k screen), all scored, the reference move is quiet if it is neither a capture, promotion, nor check. The practical criterion remains >=200cp loss, reference > -300cp and played < +300cp.

| Selected 500k-judged subset | Quiet reference | Tactical reference | Total |
|---|---:|---:|---:|
| Practical gross mistakes | 55 | 3 | 58 |
| Other selected cases | 599 | 140 | 739 |

94.83% compared with 81.06%. This suggests prioritizing quiet-move coverage, but these are selected suspects and clustered by game; no causal or statistical significance claim. Does not distinguish ordering, LMR, evaluation, or interacting mechanisms. Earlier 770-position raw compact snapshot records 53/55 practical quiet reference moves (21/21 baseline and 32/34 optimized RC) and is saved as N6-500-AUDIT-CONFIRM-770-CHECKPOINT.json. The 797 counts were a later live snapshot.

Next recommendation: instrument *all* legal root candidates across completed iterations on genuine quiet-reference mistakes, record actual depth, reduction, score bound, search-node expenditure, and first cutoff. Compare rank and coverage against matched neutral quiet positions and fresh non-overlapping games. Only then change root ordering/coverage. No targeted FEN heuristics. Existing root challenger/coverage, RFP variants and in-window partial-root variant did not deliver general quality improvements; do not promote them.
