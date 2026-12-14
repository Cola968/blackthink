# N6 gross-miss diagnosis – first findings (6 priority positions, 2026-12-14, PRELIMINARY)

Tool: `tools/n6_miss_diagnosis.py` (Stockfish MultiPV3 1M/3M nodes as assessment reference only; Blackthink regular/forced searches at 25k/100k/500k, fresh game state per call; verified single-rule switches). Evidence per position: `docs/V0.5/n6-diagnosis/PRIORITY6-analysis-preliminary.md`. Full 28-position run still in progress; the hint strings in that file are mechanical, **not conclusions**.

| idx | cat | A0 (H512) 25k/100k/500k move (SF loss) | B0 (×0.78) | N5.1 |
|---|---|---|---|---|
| 138 | convert | f7f5 (522) / b5d3 ok / b5d3 ok | f7f5 (522) / f8g8 (not in SF list) / b5d3 ok | b5d3 → f8g8 → f8g8 |
| 149 | convert | e6f7 (570) / a1e1 (27) / a1e1 | h2h3 (584) / e6c4 (354) / e6c4 (354) **persistent at 500k** | a1e1 (27) / e6c4 (354) / a1e1 |
| 251 | quiet_def | e6b3 (508) / d8c8 ok / d8c8 | same as A0 | d8c8 at all budgets |
| 396 | draw_def | c7e6 (599) / c7a6 ok / c7a6 | same as A0 | f6e7 (10) / f6e7 / c7a6 |
| 13 | draw_def (rescued) | f5g7 (569) / b7g7 ok / b7g7 | b7g7 at all budgets | b7g7 at all budgets |
| 464 | quiet_def (new in B0) | c4b5 at all budgets | c4c5 (166) at 25k, c4b5 from 100k | c4b5 at all budgets |

## What the data supports so far
1. **All six 25k errors disappear with 4× more nodes** (100k) in A0 and, except idx 149, in B0; so none of these six is a pure evaluation blind spot (category D not supported). Position 13's "rescue" by ×0.78 is therefore a *threshold-timing* effect at 25k, not a repaired judgement: A0 itself finds b7g7 at 100k.
2. Forced-search scores (own search restricted to one move) put the reference move at or above the miss move at 25k in most cases (e.g. idx 138 A0: forced ref +391 vs forced miss +130), yet the regular 25k search selected the miss move → the failure arises in root move selection/search dynamics, not in the final value of the forced lines. Which rule is responsible (A/B/E) is **not yet established**.
3. Rule switches (RFP/Futility/NMP/SEEPrune off, weak LMR) flip many of these at 25k/100k – but at ~25k nodes **any** tree change can flip a root move. A neutral-perturbation control (node budgets 18k–35k, Hash 64/256) is queued to give the noise floor; until then **no switch is implicated** (SEEPrune_off appears most often for 149/251 and is only a lead).
4. idx 149 B0 is a persistent miss (e6c4 −354 up to 500k); N5.1 also plays e6c4 at 100k → shared weakness of the search/eval, not specific to the scaling.
5. ×0.78 creates idx 464 (c4c5 at 25k and 12 ms, c4b5 from 100k) – again a budget-timing flip.

Pending: remaining 22 positions, neutral control, regular-vs-forced score comparison, time-budget (12 ms) node counts. Codex: relevant candidates for instrumentation are the root decision at idx 138/251/396/13 (A0, 25k): why is the best forced line (+391/−68/−119/+52) not chosen although it scores ≥ the chosen move's forced score.
