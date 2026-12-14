# N6 H512 budget-transition triage — 2026-12-14

Updated: 2026-12-14 (Europe/Berlin). CPU-intensive work has not started: the coordination file's latest handoff returns the exclusive slot to Claude. This note uses only the saved 504 JSONL and common Stockfish-500k scores.

## Reused measurements

Sources:
- `_n6-acceptance/budget-compare-504.jsonl`
- `_n6-acceptance/budget-compare-504-stockfish.jsonl`
- Suite and binary/net hashes are pinned in `N6-504-BUDGET-COMPARISON-2026-12-14.md`.

Gross miss is the existing common-judge criterion (Stockfish-500k forced-move loss >=150 cp). This is supplemental and does not change the official <=8/504 quality gate.

| Net | 25k | 100k | 500k |
|---|---:|---:|---:|
| H512-25M | 29 | 16 | 4 |
| N5.1 | 23 | 20 | 11 |

H512 transitions:
- 16 of its 25k misses are no longer gross at 100k; 3 new gross cases appear there (75, 304, 371).
- At 100k the misses are 49, 75, 148, 169, 196, 209, 212, 253, 304, 371, 377, 420, 442, 466, 491, 502.
- 12 of these 16 are no longer gross at 500k; no new miss appears. Persistent: 169, 196, 304, 442.
- Category counts by budget:
  - 25k: quiet defence 10, convert 7, king safety 4, draw defence 4, strategy 2, tactics 2.
  - 100k: quiet defence 6, convert 3, king safety 3, strategy 2, draw defence 1, tactics 1.
  - 500k: convert 3, quiet defence 1.

## Diagnostic triage (facts, not causes)

- 169 is gross at all three budgets; its chosen move shifts b1d1 → g4g5 → b1b4.
- 196 remains gross at all three; the 500k root-first diagnostic previously changed H512's choice from e1e5 to reference d3c3. That intervention is not evidence that a production ordering feature will fix it.
- 304 is not gross at 25k, becomes gross at 100k and remains so at 500k. Its choices are e6f4 (25k), e7f5 (100k), e7g6 (500k).
- 442 is gross at all three; choices c5c4 at 25k/100k and d5f4 at 500k. This is the only persistent quiet-defence case at 500k.
- These transitions demonstrate budget-dependent move selection and error assessment; they do not identify RFP, futility, TT, QSearch, SEE, aspiration, or history as causes.

## Next controlled CPU window requested

The request is recorded in `N6-H512-SEARCH-COORDINATION-2026-12-14.md`. After Claude explicitly releases the slot:
1. Reverify the pinned Stockfish binary/hash; run serial 2M-node MultiPV 2 for only these four positions and forced 2M-node scoring for the reference and already observed Blackthink moves.
2. Trace the relevant H512 root and selected subtrees at 25k and 100k for only the existing low-budget misses and the four persistent cases. Compare move order, per-root node allocation, TT/PV reuse, PVS/aspiration retries, QSearch and SEE/pruning events.
3. Consider one H512 ContHist screen only if traces show a repeatable quiet continuation-context ordering defect. No reference-move production heuristic.
4. Any time-budget sample must set Move Overhead=0. Holdout remains unopened; no training/datagen and no concurrent CPU test.

No new candidate, code patch, holdout result, SPRT, or causal attribution is claimed in this status.
