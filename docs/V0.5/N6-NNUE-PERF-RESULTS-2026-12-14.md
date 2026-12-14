# N6 NNUE performance – measured results on the Ryzen 7 5700X (Claude, 2026-12-14 21:19–21:50)

Exclusive CPU slot (no other test running), Windows, llvm-mingw clang++, production flags (`-O3 -march=znver3 -mavx2 -flto -static`), builds at below-normal priority, benchmarks at normal priority. H512-25M net sha 38f96fad…. Reference source = commit 4e362db; perf source = `claude/n6-nnue-perf` (lazy accumulators default OFF, cheaper push, 2-accumulator dense kernel, the three diagnosis corrections from the independent verification). Raw data: `artifacts/n6-nnue-perf/`.

## Parity (hard gate) – PASSED
- `test_nnue_opt_identity`: 0 mismatches (AVX2 vs scalar incl. H not multiple of 32; eager vs lazy vs independent refresh, Finny and non-Finny, extreme weights).
- `test_n6_diag_tt` (TT enabled 1234 / DiagNoTTCut 0) and `test_n6_diag_lmr` (no-LMR integer = fractional: 80,375 and 268,709 nodes) pass.
- Exe-vs-exe with the frozen H512 net, PGO builds (reference vs perf), fixed 25,000 nodes, 1 thread, 512 positions (dev suite 504 + 8 extra; the 515 holdout not used): **0 differences** in eval integer, bestmove, depth, nodes, score and PV – both for eager and for `NNUELazy=1`.

## Cost split (perft-style walk, not a search)
| | H256 | H512 |
|---|---|---|
| update, hot rows / cold random rows (ns) | 16.3 / 29.0 | 22.4 / 55.5 |
| evaluate (ns) | 17.8 | 28.4 |
| per node in the walk: updates / evaluate (ns) | 57.4 / 23.1 | 76.5 / 36.9 |
Cold rows cost 2.5× hot rows at H512 (6.3 MB table > L2): updates, not the evaluate kernel, are the larger H512 cost.

## Speed A/B (`bench 14`, 8 positions, 9 alternating repetitions, same H512 net, identical node counts in all arms = same tree)
| arm | median NPS | CV % | vs production-recipe build |
|---|---|---|---|
| reference, PGO trained with H256 net (production recipe) | 2,384,030 | 4.1 | 1.000 |
| reference, PGO trained with H512 net | 2,368,698 | 4.8 | 0.994 |
| perf, H256 profile, eager | 2,407,403 | 2.3 | 1.010 |
| perf, H256 profile, lazy | 2,433,916 | 1.8 | 1.021 |
| perf, H512 profile, eager | 2,395,227 | 5.4 | 1.005 |
| perf, H512 profile, lazy | 2,405,656 | 2.7 | 1.009 |

## Conclusion (no more than the data show)
- **No measurable speed-up is demonstrated.** All differences (−0.6 % … +2.1 %) lie within the run-to-run scatter (CV 2–5 %, 9 reps → standard error ≈ 1–1.7 %). **H512-specific PGO: no benefit shown (−0.6 %). Lazy NNUE: +0.4 % … +1.1 % in the same-profile comparison, not significant.** The independent Linux result (+1.4 %) points the same way: small at best.
- Optimisations are output-neutral and parity-proven, but not shown to be useful ⇒ **not adopted for the release; lazy stays default OFF; production build recipe unchanged.** The NPS gap to N5.1 is dominated by the larger net (updates 76 vs 57 ns/node), which a lazy variant cannot remove because most nodes in the real search do evaluate.
- Not done / open: a longer A/B (≥30 reps, 3 arms) could resolve ~1 % effects; software prefetch of weight rows (cold-row cost 55 ns) is the only untested idea with a plausible larger effect and would need its own parity run. Neither is required for the CCRL candidate.
