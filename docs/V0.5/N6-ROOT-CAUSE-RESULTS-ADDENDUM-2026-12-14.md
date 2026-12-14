# Completed diagnosis addendum (after workspace reconnect)

Full 32 ablations over 4 real-game positions (500k nodes) and 18 forced/deep searches (6 positions) completed. The instrumented control reproduced the original clean diagnostic score, PV and nodes (time/NPS excluded); four root-trace builds reproduced the selected move. Data: [ablation and forced scores](independent-audit/N6-ROOT-ABLATION-FORCED-RESULTS.json), [root trace events](independent-audit/N6-ROOT-TRACE-FOUR-REAL-GAME-POSITIONS.json).

| Real game/ply | Good move | Played move | Total root subtree nodes good / played, up to 500k | Interpretation |
|---|---|---|---:|---|
| short-077/73 | b4b5 | e3d4 | 2,764 / 195,855 | Root candidate receives 0.55% of budget vs 39.17%; 71-fold difference. At depth 13 b5 ran 1 node; depth 15 397 nodes. At 2M root chooses b5. None of seven single-rule ablations rescues at 500k. |
| short-077/29 | d5b3 | d5f7 | 4,696 / 57,800 | No main SEE, no RFP, no LMR each rescue at 500k; no qSEE, no NMP and no futility do not. No-TT-cut changes to another poor move. At 2M still d5f7. |
| short-097/112 | b2c3 | e5d3 | 57,895 / 285,823 | All seven individual ablations retain Nxd3; no-LMR does not help. Still gives 0 cp with 2M. Exact 7-piece loss following Nxd3 Kxd3 independently verified. |
| short-023/35 | f4h6 | e5c6 | 124,801 / 145,889 | Removing qSEE, main SEE, NMP, RFP, LMR or futility can recover Bxh6; TT-cut ablation does not. Multiple interventions alter the tree; no unique cause isolated. |

Counts include repeated aspiration passes and incomplete last iteration; they are direct subtree node counts, not a proof of an erroneous pruning condition. The 500k trace did not finish its final started iteration in these cases. No proposed universal parameter fix.

The independent external match was resumed from 312 unique saved rows after reconnect. Last checkpoint: 340/500 valid, 0 own faults, 29 complete opponent/opening/color/variant blocks. Base raw score 70.22% (178 games), RC+filter 66.98% (162 games); unequal opponent mixes mean raw totals are descriptive only. Complete block paired delta -8.62 percentage points (cluster interval -16.38 to 0.0). Warning of possible regression; not final, no winner promoted. This comparison bundles correctness RC and a geometry prefilter whose prior fixed-node test was parity; it does not identify a single offending patch. Continue to 500, complete all game-move audits, split patches individually on independent tests. Do not remove sound correctness fixes simply to regain favorable scores. Fixed depth/node opponent conditions do not establish CCRL Elo. 

Priorities remain: exact in-tree WDL oracle (local data and safe guards), root ordering/coverage with an independent screen; verify correction RC separately. No production changes or CPU usage on owner's PC.
