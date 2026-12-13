# N6 CR07: reliability-weighted correction feedback

Experimental option `CorrReliable=1`, default off. Separate from the running
N5.1 acceptance and A0/B0 CUDA campaign. No production changes or deployment.

Correction history learns the residual between the search result and raw NNUE
evaluation from quiet best moves; it subsequently shifts static evaluation for
pruning. But reduced/shallow/null-move searches and fail-soft bounds are not
equivalent to fully searched exact results. Unreliable samples can bias the
heuristic in positions requiring careful defence or conversion.

CR07 is a conservative test of whether improving feedback quality helps:

* Reject depth < 3 and direct null-move children as correction-training samples.
* Deep exact results retain the old depth-scaled weight, capped at 16.
* Upper/lower bounds get half weight. A reduced probe (parent reduction >=2)
  gets another factor of two discount. Integer nonzero weights floor at 1.
* For bound updates, compare against corrected rather than raw static
  evaluation so a bound that does not contradict the current estimate
  cannot train it in the wrong direction.
* Existing quiet/noncapture, non-excluded, non-check, non-mate and
  non-aborted filters remain. No change to NNUE weights, clocks, TT bounds,
  move legality, evaluator scale or history allocation.
* This intentionally rejects only the direct null child, not all descendants
  of any null move. It is not a claim that every remaining search result is
  unbiased. The heuristic is experimental, not a proven correctness fix.

## Isolated verification

Built in Linux with GCC C++20, -O3 -DNDEBUG -mavx2, using classical evaluation
for bench parity (not owner's Ryzen or live WDL15). Existing production
training and SPRT were not touched.

| bench 8 | Parent nodes | CR07 off nodes |
|---|---:|---:|
| defaults | 303458 | 303458 |
| CorrHist enabled | 311315 | 311315 |
| CorrHist, CorrBoundSafe, CorrQSearch, CorrMinor, CorrLimit=127 | 293717 | 293717 |

All printed per-position bestmoves, scores and node counts matched in
each off comparison. CR07 on + CorrHist completed bench 8 with 303673 nodes;
not evidence of Elo gain. N6 search: 60 checks passed (including new
weight and actual fixed-point accumulator checks plus combined smoke).
Threat v2: 51 checks passed. Search, N5 search context, futility check, perft,
UCI tests also passed.

## Next evaluation, after N6 NNUE selection

Keep CR07 default-off until actual strength data. Use the same selected
network, engine and equal thread/time settings for both arms. CorrHist must
be enabled on both arms when isolating CR07; otherwise CR07 is inactive.
If CorrHist has not been accepted versus the frozen N6 reference, first
screen the CorrHist+CR07 package on 504 and equal-time matches vs the
reference. Do not treat package gain as an isolated CR07 gain. Avoid
changing multiple other knobs in the comparison. Track new/rescued
errors by category with the established N6 quality gate. Holdout opens
only for the selected end candidate after ancestry audit. If no clear
benefit, leave CR07 off and proceed with the higher-priority data scaling.
