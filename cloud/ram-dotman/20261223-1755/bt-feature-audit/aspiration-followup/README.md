# AdaptiveAspiration follow-up: fixed-node screen
Source: MAX `39f631be163c849088ffe4aa9b77fdf59b7fd0fe` + isolated prototype patch `6d42528c3549794142f17f52733fcc64b2b3ef26487ddbf3b36590707dfe74a7` (SHA-256). Same executable toggles one parameter between arms. C++20/g++14.2.0 -O3 -DNDEBUG, 16 MiB private TT, one thread, pinned CPU2. Separate evaluation strata; classical and deterministic synthetic mirrored H512 A3, not champion. Experiment plan frozen in PLAN.md. Completed all 512 planned games, no outcome stopping, 2m56.071s wall. Independent python-chess 1.11.2 checked 67,292 played moves, all outcomes, distinct 256 opening FENs and no exact normalized overlap with 84 previous screen starts. Sealed historical inventory unavailable, so no full contamination claim.

| Stratum | Games | W/D/L/censored | Score bounds | Pair-bootstrap 95% including caps |
|---|---:|---|---|---|
| Classical | 256 | 105/66/81/4 | 53.91–55.47% | 49.22–59.96% |
| Synthetic A3 H512 | 256 | 82/67/90/17 | 45.12–51.76% | 40.23–56.64% |

Both intervals cover 50%, no established benefit. Bounds assign each unknown capped result 0 or 1; interval uses 100,000 pair resamples of lower and upper scores separately. No Elo conversion; neither evaluator is the production champion.

## Classical: strict fixed-node screen
- Zero node overruns. Candidate 85,882,886 nodes across 17,361 moves, control 85,854,532 across 17,348. Mean completed-depth candidate 7.969, control 7.955.
- Adjusted 19,804 / 46,759 aspiration iterations, 254/256 games; OFF 0 / 46,531.
- Failed attempts 5,527 vs 6,831; failed-attempt nodes 3,326,756 vs 3,907,537 (candidate 14.86% lower). Different trajectories confound interpretation; descriptive mechanism evidence, not speed measurement.
- WDL point direction encouraging but uncertainty still crosses neutral; prioritize independent actual champion fixed-node confirmation once weights available.

## Synthetic: node-cap stress finding, not strict fixed-node evidence
- 365 moves exceeded 5000 nodes, every one at completed depth 1. The source's intentional first-iteration-depth1 exemption means a costly QSearch can exceed nominal fixed-node limit; random weights expose this. No illegal moves or invalid terminations, but 67 games contain at least one node overrun. Control 185 overruns, maximum excess 524,555 nodes, total excess 4,008,413; treatment 180 overruns, maximum excess 214,381, total excess 2,484,557. This asymmetry invalidates strict equal-budget comparisons; do not silently discard overrunning games or repeat with new rules tuned after outcome.
- Candidate 83,096,053 nodes across 16,288 moves, control 84,640,775 across 16,295 moves. Mean completed depths 7.385 vs 7.337. Candidate 29,091 / 38,206 adjusted iterations, 254/256 games; OFF 0 / 37,631.
- Failed attempts 82,724 vs 119,924; failed-attempt nodes 19,115,520 vs 22,485,559; descriptive only because of budget violations and different trajectories.
- Recommend separate review of depth1 node-budget exception for node-limited benchmark mode; do not change production search unilaterally. Reuse authenticated champion weights for confirmation. No synthetic winner or promotion.

Files: PLAN.md, paired.cpp, run.sh/log, validate_analyze.py, validation-summary.log, classical/synthetic games and move TSVs, summary JSONs, TT-caps-review.md and SHA256SUMS. No external sharing, GitHub writes, local-PC use or GPU use.
