# FutMargin=85: positive at fixed nodes, negative at time control (analysis of existing data, no new campaign)

Local relative measurements; nothing promoted. Candidate FutMargin=85 is **discarded** (owner order 2026-12-19); not to be re-tested unchanged.

## Data (A10W + Singular, same exe/net/hash, paired openings, reference FutMargin=110)
| Test | Result | Pairs | Stop |
|---|---|---|---|
| fixed 25 000 nodes, SPRT [0,15] | **+21.6 [+5.1, +38.2]**, W/D/L 136/378/98, LLR +2.99 (H1) | 306 | early stop H1 |
| 10+0.1, 4 games parallel, SPRT [0,15] | **-17.7 [-40.1, +4.5]**, W/D/L 21/144/31, LLR -2.94 (H0) | 98 | early stop H0 |
Earlier screen on A8F (fixed 25k): +32.7 [+11.5, +54.1] H1.

## Statistics
- Standard errors (from CI half-widths): fixed 8.4, TC 11.4 Elo. Difference 39.3 Elo, SE 14.2, z = 2.8: the discordance is unlikely to be pure noise, **but both runs stopped early**, and early-stop point estimates overestimate the effect in the stopping direction, so the true gap is smaller than 39 (probably 15-30). Neither result alone proves a real effect; the TC result is the one that matches the target condition.
- The A8F fixed-node screen (+32.7) and the A10W fixed-node run (+21.6) agree with each other: the fixed-node signal is reproducible, so the question is why fixed nodes and time differ, not whether the fixed-node number was luck.

## Hypotheses (ranked, none measured yet)
1. **Depth regime.** 25 000 nodes/move is a very shallow search (roughly depth 11-13). At 10+0.1 an engine reaches ~0.3-0.5 M nodes/move (estimate: ~0.35 s/move x ~1.4 M NPS single thread, NPS from n6_profile run on the busy machine), i.e. ~15-20x more. A smaller futility margin (more pruning) trades accuracy for depth; in a shallow tree the reached extra depth is worth more than the pruning error, in a deeper tree the pruning error at the (then more important) tactical horizon costs more. The optimum of pruning margins is depth dependent; tuning at 25k nodes systematically favours aggressive pruning.
2. **Time per node differs.** Fixed-node tests ignore the cost of a node. If the option changes nodes only slightly but changes time/node (e.g. more staticeval calls, worse cache behaviour), fixed nodes cannot see it. Unlikely to be large for a margin change, but unmeasured (needs NPS of both settings on an idle machine).
3. **Time management interaction** (stability/soft limits use node-independent timing): fewer nodes per depth can change iteration timing and the instability heuristics; affects TC only.
4. **Selection/early-stop bias** (see statistics).

## Consequences for the decision automation (no relaxation of statistical quality)
- A fixed-node H1 is only a *screen*; adoption always requires a TC confirmation (already the rule). The FutMargin case is the evidence that this rule is necessary: 1 of 1 fixed-node H1 search candidates tested at TC so far failed (LMRDiv=175 TC test still running).
- Parameter/pruning screens should run at **>= 200-400 k nodes** (matching the TC regime) or at TC, not at 25 k. The fixed 25k screens in tools/n6_param_screen.py are therefore of limited value for pruning margins (they remain useful for eval/net comparisons, where the gap is much smaller: net SPRTs fixed vs STC agree in sign in all Gen chains except small effects).
- SPSA (prepared on branch claude/n6-spsa) must tune with nodes >= 200 k or TC for the same reason.

## Cheap follow-up (not run; needs a quiet window, no campaign)
1. tools/n6_profile.py `features` mode on an idle machine: nodes and time to depth 9-11, FutMargin 85 vs 110 on 12 FENs (1 thread, <1 min) -> checks hypothesis 2.
2. One fixed-node test at 300 k nodes, 100 pairs [0,15], only if hypothesis 1 should be confirmed; otherwise skip.
