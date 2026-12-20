# Existing time-management / instability mechanisms (read-only code review, 0.6.0 source 81a32c7; for the ChatGPT ORACLE research, nothing implemented or tested)
All in `src/search.cpp` iterative-deepening loop (~lines 876-910), parameters in `src/search.hpp`/`src/uci.cpp`:
| Mechanism | Default in 0.6.0 | What it does |
|---|---|---|
| Soft limit + `TMStopPct` (50) | on | an iteration is not started once elapsed >= soft budget x pct/100 x tm_scale; `TMMtg` (30) = assumed moves to go |
| `NodeTM` | **0 (off)** | scale = (1.6 - 0.8 x best-move root-node share) x (1.25 - 0.05 x stable iterations, max 8), clamped 0.5..1.5 -> "easy" moves stop earlier, split-node moves/changing best moves get more time (root node counts per move, stable-iteration counter) |
| `TM07` (N5.1) | **0 (off)** | from depth 5 only extends the soft limit (x<=1.8): score drop >=40 cp x1.25 / >=100 cp x1.5, root best move changed x1.2 (x1.1 if it changed one iteration earlier), aspiration fail-low x1.15; never the hard limit, never mate scores, not in helper threads |
| Mate/forced-move stops | on | stop when only one root move (timed) or a mate score |
| Hard limit / movetime / ponder | on | unchanged by the above |
So existing signals: best-move change across consecutive iterations, one-iteration-earlier change, score drop, fail-low, root-node share of the best move, stable-iteration count. NOT present: comparison of best moves across widely different node budgets (the ORACLE signal 2,500 vs 10,000 nodes), root-move score gap/second-best margin, a learned predictor of the benefit of extra time, any use of eval variance across iterations. Both TM07 and NodeTM exist but are default-off (they were screening arms of the N5.1/N7 queues; their TC results should be looked up in the N5.1 result archive before a new design is started). The Elo claim for any of this is untested; the ORACLE pilot (199 cases) is a prediction result, not a strength result.
