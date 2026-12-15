# N6 teacher budget consistency and eval-vs-search split (Claude, 2026-12-15 ~19:25)

## Exact-RC1 root-first run (Codex staging cb9a522, source ce2c46a, built by Claude, Codex files untouched)
H512 with the reference move forced first at the root, 25k nodes, 6 cases: **0 rescues** (138 f7f5, 251 e6b3, 396 c7e6, 13 f5g7, 464 c4b5 unchanged; 149 e6f7→e6c4, reference e6h3). Root move order is not the cause there (`artifacts/n6-budget-study/rootfirst_rc1.jsonl`).

## Study design
512 new human positions: Lichess 2026-09 (CC0, first 150 MB, same filter as the training pack; PGN sha 0e3474fd…), disjoint from dev-504, hist-515, sealed holdout and the whole training selection (exact+mirror keys), one position per game, 256 tactical-flagged (last move capture/check, or side-to-move piece attacked by a cheaper piece / undefended attacked) + 256 quiet. Teacher = N5.1 exe + C_R2 with the seven label flags at 40k / 400k / 1M nodes (1 thread, 128 MB, fresh state per search); RC1 exe + H512-25M at 25k / 400k / 1M; Stockfish 19 only as control (1M nodes) and judge (same `judge()` and gross definition as the 504 gate: judge-best ≥ −150 and loss ≥ 150 cp). Scores clipped to ±1000. Scripts: `tools/n6_budget_study*.py`. Observational, n = 512, single sample.

## 1. Do teacher scores differ systematically between 40k, 400k and 1M?
| teacher | mean diff (cp) [95 % bootstrap CI] | mean abs | \|Δ\|≥100 | \|Δ\|≥150 | sign flips (>50 cp) | bestmove changed |
|---|---|---|---|---|---|---|
| 40k − 400k | −6.4 [−11.4, −1.8] | 25.5 | 3.3 % | 2.5 % | 0 | 19.7 % |
| 400k − 1M | −0.9 [−2.7, +0.7] | 10.8 | 0.4 % | 0.2 % | 0 | 7.2 % |
| 40k − 1M | **−7.2 [−12.8, −2.2]** | 30.2 | 5.7 % | 3.5 % | 0 | 23.8 % |
| 40k − 1M, tactical (256) | **−12.8 [−22.2, −5.2]** | 37.2 | 7.8 % | 4.7 % | 0 | 19.9 % |
| 40k − 1M, quiet (256) | −1.7 [−8.0, +4.7] | 23.2 | 3.5 % | 2.3 % | 0 | 27.7 % |

Yes: 40k scores are systematically lower (more pessimistic for the side to move) than deeper scores, significantly so in tactical positions, and 3.5 % of positions differ by ≥150 cp; 400k→1M is stable. No sign reversals. Against Stockfish-1M the mean abs error is 111 cp (40k, tactical 134) → 96 (400k) → 92 (1M).

## 2. Move choice errors (gross, judged by SF19; n = 512)
| budget | teacher 40k / 400k / 1M | H512 25k / 400k / 1M |
|---|---|---|
| gross, all | 25 / 13 / 10 | 21 / 14 / 9 |
| gross, tactical (256) | 16 / 8 / 7 | 13 / 10 / 6 |
| gross, quiet (256) | 9 / 5 / 3 | 8 / 4 / 3 |

Gross rate on human positions (≈ 4–5 % at production-like budgets) is comparable to the engine-game 504 suite (24/504). H512 at 1M and teacher at 1M are both still wrong in 9–10 positions: those are **evaluation-limited** (more search does not fix them).

## 3. Eval vs search (gross picks at 40k teacher / 25k H512, SF-best move forced at the root at the same budget)
- Teacher 40k: 25 gross; forced SF-best scores ≥ chosen in **9** (search miss: the move is good by the engine's own eval but not found/prioritised), < chosen in **15** (eval or depth limit). Fixed by 400k / 1M nodes: 13 / 17.
- H512 25k: 21 gross; search miss **8**, eval/depth **12** (1 case chosen = SF best-type tie). Fixed by 400k / 1M: 9 / 13.
Hence roughly 40 % of gross errors at these budgets are search misses (largely cured by more nodes), ~60 % trace to evaluation or horizon, of which 8–10 positions persist even at 1M. Tactical positions carry ~60 % of all gross errors.

## Conclusions and limits
- Supported: 40k teacher labels are biased low in tactical positions vs deeper search (−12.8 cp mean, 7.8 % ≥100 cp); a student trained on 40k tactical labels inherits that noise; the earlier quiet-only filter removed the worst of it but also all tactical signal. Not shown: that this noise causes specific blunders.
- Not found: any code defect. The search-miss cases are budget effects (cured by 400k) — consistent with the earlier common-9 analysis (251: SEE king-deflection guard, no strength gain) and the 0/6 root-first result; no repair was proven, so none was made, and no parameters changed.
- Limits: one sample of 512 (≈10–25 gross per cell, wide uncertainty); tactical flag is a heuristic; SF-1M control is itself finite; budgets nodes not time.
- Evidence-based next step: label a larger independent pack (incl. tactical positions) at **≥400k nodes** (400k vs 1M differ by ≤11 cp mean abs, so 400k is the cost-effective floor; ≈10× the 40k cost: ~2.5 h for 70k positions with 6 workers), then repeat the guarded A/B with a lower LR. Needs owner approval; not started.
