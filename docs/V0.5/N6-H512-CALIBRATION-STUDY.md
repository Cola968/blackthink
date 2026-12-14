# N6: evaluation calibration of H512-25M vs N5.1 (2026-12-14) — diagnostic, no strength claim

Tool: `tools/n6_calibration_study.py` (read-only). Raw results: `docs/V0.5/n6-calibration/*.json`.
Both nets run through the same production engine (`blackthink-n51.exe` 5f101e92…, EvalMode NNUE, 1 thread): static `eval` on every position, `go nodes 5000` on a 2,000 subset.

**Positions:** 12,000, uniformly sampled (seed 20261214) from 6.56M rows of chunks that are *not* in the 25M pack, additionally filtered against every pack train/validation key and the holdout exclusion keys, deduplicated. Not trained or validated on. Castling/ep are not stored in BTDATA1 (FEN uses `-`, same for both nets). The 504/515 suites were not used except as a read-only diagnostic at the end.

## 1. Findings (static eval, cp, side-to-move)
| | N5.1 (C_R2) | H512-25M | teacher label (40k search) |
|---|---|---|---|
| mean | -1.0 | -4.7 | -4.9 |
| std | 281 | 363 | 326 |
| mean abs | 198 | 261 | 225 |
| p5 / p95 | -492 / 494 | -632 / 625 | -600 / 581 |
| p1 / p99 | -768 / 750 | -973 / 947 | -909 / 894 |

- Difference H512 − N5.1: mean −3.7, std 109, mean abs 80 (p5 −189, p95 +175). Correlation 0.974. Sign disagreement beyond ±100 cp: 0.017 %.
- **H512 spreads ~29 % wider than N5.1 (std 363 vs 281); OLS slope H512 on N5.1 = 1.26.** Against the teacher label: H512 slope 1.06, N5.1 slope **0.83**: H512 reproduces the teacher scale, the N5.1 net is the compressed one.
- Fit of sigmoid(eval/k) to game outcomes (stm POV): k = 190 (N5.1), 250 (H512), 190 (teacher label). Brier at the best k: N5.1 0.0740, **H512 0.0711**, label 0.0675; at fixed k=400: 0.0831 / 0.0753 / 0.0764. H512 is the **better outcome predictor** but on a ~1.3x larger cp scale.
- 5000-node search scores: slope 1.267 (corr 0.984), mean abs 277 vs 212; static-vs-search gap 57 vs 42 cp (H512 static eval deviates more from its own search).

By phase (pieces on board): slope H512/N5.1 and outcome-scale k (N5.1 / H512 / label):
| phase | n | slope | k N5.1 | k H512 | k label |
|---|---|---|---|---|---|
| opening (>=26) | 3594 | 1.34 | 120 | 180 | 110 |
| middlegame (17-25) | 3137 | 1.38 | 140 | 200 | 140 |
| late (9-16) | 3459 | 1.30 | 200 | 260 | 210 |
| endgame (<=8) | 1810 | 1.08 | 420 | 450 | 470 |

Inflation is large in opening/middlegame and nearly absent in endgames. Binned by |label| the ratio is 1.28–1.30 for |label| 50–600 and 1.23 above 600.

## 2. Does the scale harmonise with the search thresholds?
Search thresholds are fixed centipawn constants (RFP margin 80/ply up to depth 6, futility 110/ply, aspiration 25, razor 250, hindsight 180, qdelta 200, ProbCut 200 ...), tuned on the N5/N5.1 scale. Share of positions with |static eval| above a margin (N5.1 → H512): >80: 61.8 % → 71.4 %; >160: 42.8 → 52.6; >240: 31.1 → 39.9; >400: 15.4 → 23.9; >800: 1.5 → 4.7. With the same constants H512 therefore reaches RFP/futility/razor/aspiration conditions more often (more aggressive pruning and more aspiration fail highs per true advantage). This is a mechanism consistent with more misses in categories that need exact defence; **it is not proven to cause them**.
Training transform (tools/nnue_train.py): target = 0.75·sigmoid(score/400) + 0.25·result, cp = out·400. The 25 % result term did not visibly compress the output (slope vs label 1.06); the scale mismatch comes from N5.1 being compressed (0.83 of label), not from H512 being inflated relative to its labels.

## 3. Style of the 25 gross misses (read-only, Codex's dev 504 report, 25k nodes)
Candidate vs baseline gross misses by category: convert 7/5, king 4/4, draw_defence 4/2, quiet_defence 7/6, strategy 2/1, tactics 1/0. At the root the static eval difference H512−N5.1 on these 25 positions is only −15 cp on average (all 504: mean abs 83), so the gross misses are not explained by a large root-eval scale difference; they arise in the search. The scale hypothesis may therefore help only partly or not at all — only the tests below can show this.

## 4. Evidence-based correction proposal (single, pre-registered)
No retraining and no arbitrary rescale: the factor is derived from four independent estimators of the scale ratio (outcome fit 0.76, std ratio 0.775, 1/slope static 0.795, 1/slope search 0.789; median **0.78**). `tools/n6_scale_net.py` multiplies the output layer (w1, b1) by 0.78 (exact float rescale), then standard Q3 export: fidelity max 1.0 cp, 0 engine mismatches (6 positions), net `h512-scratch-25m-s078.bnn` sha256 `f33d9513112acd23009555a82db2b895d11f03e6d66eb4810ea05e52e7a986bc`.
Check with the same study: std 284 vs 281 (N5.1), slope vs N5.1 0.98 (search 0.99), k 200 vs 190, Brier unchanged (0.0710), RFP-margin exceed shares 65.4 % vs 61.8 % (>80) and 16.3 % vs 15.4 % (>400). **Caveat:** endgames end up ~16 % under N5.1's scale (slope 0.84); no phase-dependent factor is proposed (arbitrary).
Hand-over config for Codex: `docs/V0.5/n6-calibration/CODEX-TEST-CONFIG.json` (same 504 suite/options as before, then holdout once, then SPRT). One factor only; no second factor after seeing results. This is a hypothesis test, **not** evidence of strength.

CPU used for this study: ~40 s single thread at below-normal priority (analysis) plus one ~2 min Q3 export (2 threads); no timed tests were running in my processes.
