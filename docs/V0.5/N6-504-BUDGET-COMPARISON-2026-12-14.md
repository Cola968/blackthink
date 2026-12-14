# N6 504-position node-budget comparison — 2026-12-14

## Pinned inputs and method

- Suite: `tests/n5-recovery-504.csv`, 504 unique FENs, SHA-256 `a5cf5878d24c7022cad6be3ce2b9b290a29238755ebff1926cb5c3e640f7df76`.
- Engine: frozen N5.1 production binary SHA-256 `5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410` for both nets.
- N5.1 C_R2 SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`; unchanged H512-25M SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`.
- One thread, Hash=128 MB, OwnBook=false, Move Overhead=0. One engine/search process at a time. Search budgets: 25k, 100k and 500k. All 3,024 Blackthink searches completed; exact 25k bestmove reproduction against the existing report was 504/504 for each net.
- `actual_nodes`, depth, seldepth, UCI-reported NPS, elapsed wall time, cp score and PV were saved for each search. Actual nodes are below the node ceiling when the last completed iterative-deepening iteration ends before the limit.
- To compare move losses at the deeper budgets, Stockfish (binary SHA `45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0`) searched each FEN at 500k nodes and each distinct selected root move at 500k with `searchmoves`. The common-reference loss is `max(0, Stockfish best score − forced-move score)`; gross means ≥150 cp. This supplemental fixed-budget judge is distinct from the original official 25k gate. It does not redefine or waive the ≤8/504 target.

Local raw records: `_n6-acceptance/budget-compare-504.jsonl` and `_n6-acceptance/budget-compare-504-stockfish.jsonl`. Reproduction command: `qa-venv/Scripts/python.exe _n6-acceptance/run_504_budget_compare.py`.

## Results

| Net | Budget | Gross, common SF-500k judge | Mean loss cp | Mean depth / median | Mean actual nodes / median | Median NPS | Median wall ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| N5.1 | 25k | 23/504 | 22.1 | 8.28 / 8 | 18,635 / 18,815 | 2.88M | 8.84 |
| H512-25M | 25k | 29/504 | 27.7 | 8.49 / 8 | 18,703 / 19,104 | 2.51M | 10.13 |
| N5.1 | 100k | 20/504 | 19.9 | 11.03 / 11 | 75,698 / 79,441 | 2.99M | 33.72 |
| H512-25M | 100k | 16/504 | 17.8 | 11.27 / 11 | 75,186 / 77,652 | 2.55M | 39.51 |
| N5.1 | 500k | 11/504 | 13.6 | 14.52 / 14 | 384,042 / 398,029 | 2.92M | 171.97 |
| H512-25M | 500k | 4/504 | 10.3 | 14.71 / 14 | 374,267 / 393,839 | 2.50M | 200.19 |

The existing official 25k results remain authoritative: N5.1 18/504, H512 25/504; mean losses 25.6/32.2 cp. The common SF-500k judge gives different 25k counts (23/29), so those figures are explicitly supplementary. The existing official 12ms gate is 16/504 vs 25/504, with Move Overhead=0. The official H512 quality gate remains failed.

H512 median NPS relative to N5.1 was 0.869 at 25k, 0.852 at 100k and 0.861 at 500k. Median fixed-node wall time was about 14–16% higher for H512. This is whole-search throughput, not an isolated NNUE-only microbenchmark. Per-node quality improves with budget: under the common judge H512 has 29 gross at 25k, 16 at 100k and 4 at 500k; this points to depth/budget sensitivity and a real time-throughput cost, not a universal LMR defect.

At 500k, the common judge's remaining H512 cases are indices 169, 196, 304 and 442. N5.1 has 11 common-judge misses: 62, 81, 138, 169, 209, 293, 371, 389, 442, 458 and 484. These are diagnostic candidate sets, not gate changes.

## Decision and next step

No production change is justified by this comparison alone. The verified No-LMR diagnosis found no case meeting the criterion for an LMR-caused miss; GuardRootLMR also rescued none of the earlier focus positions. Next, inspect only the remaining H512 500k misses for ordering, TT, qsearch and aspiration behavior; then use an exact-root, diagnostic-only root-order test on those cases if needed. No reference move will be used in production. Continuation History on H512 will be considered only if those traces show a quiet-move-ordering limitation.

No holdout was opened, no SPRT was started, and no training or datagen ran. The +52.6 Elo H1 result against N5.1 is unchanged.
