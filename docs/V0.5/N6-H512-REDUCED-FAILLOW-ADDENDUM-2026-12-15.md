# Reduced fail-low diagnostic addendum (same 2,072-search study, no new searches)

For the 107 practical quiet-reference and 107 matched quiet-control cases, examine the reference move's last visited successful aspiration attempt in the baseline (BadCaptOrder=0), excluding interrupted children. A strong reduced fail-low means initial reduction r >= 2, first returned score <= alpha, and no LMR confirmation. This is a search bound, not proof of an erroneous rejection or a counterfactual full-depth result.

| Budget | Practical strong fail-low | Matched control strong fail-low | Practical any reduced fail-low | Control any reduced fail-low |
|---|---:|---:|---:|---:|
| 100k | 46/107 | 33/107 | 57/107 | 52/107 |
| 500k | 28/107 | 33/107 | 38/107 | 47/107 |

All strong reduced fail-lows at the last visited successful attempt in each group were not final exact reference choices. That is expected given the condition and is not evidence that a deeper search would prove the reference best. Controls are selected suspects, game clustered; no causal claim. The 100k association disappears/reverses at 500k. Next step: controlled, state-isolated deeper trial on predefined reduced fail-low cases (not a blanket reduction change), checking whether the return crosses the original alpha at full depth; compare equivalent controls and record time cost. Avoid altering TT/history through the diagnostic itself.
