# NNUE training review (night, read-only analysis, 2026-12-17/18)

Source: gen2-run/h512-*/metrics.jsonl + config.json, gen2-run/auto/results.jsonl. No compute was run.

## 1. Val loss vs. measured Elo (per run)
| run | lam | init | steps | best-val epoch / final | Elo vs champion (fixed-node SPRT) |
|---|---|---|---|---|---|
| a5 | .25 | p16 | 10.5k | 4 / 12 | PROMOTED |
| a6 | .25 | p16 | 18.8k | 12 / 12 | +69 (H1) |
| a6f | 0 | p16 | 18.8k | 10 / 12 | +78 (H1) |
| a6w | .25 | warm | 18.8k | 9 / 12 | H0 |
| a7 | .25 | p16 | 16.6k | 10 / 12 | -46 (H0) |
| a7f | 0 | p16 | 16.6k | 9 / 12 | -4.8 (H0, 555 pairs) |
| a7w | .25 | warm | 16.6k | 1 / 12 | -29 (H0) |
| a8 | .25 | p16 | 59k | ~12 / 20 | +24 (H1) |
| a8f | 0 | p16 | 59k | 18 / 20 | +74 (H1) = champion |
| a8w | .25 | warm | 59k | 2 / 20 | -28 (H0) |
| a9 | .25 | p16 | 10.7k | 8 / 12 | -143 (H0) |
| a9f | 0 | p16 | 10.7k | 9 / 12 | -65 (H0) |
| a9w | .25 | warm | 10.7k | 1 / 12 | -42 (H0) |

PROVEN (from the data):
- Val loss is only comparable within one run/pool. Pools and lambda change every generation (a9 .0091 looks "better" than a8 .0094 yet is -143 Elo; a9w .0085 is the lowest of all and lost). Cross-run val loss says nothing about strength.
- All 4 warm starts (a6w,a7w,a8w,a9w) lost, and 3 of 4 have best-val at epoch 1-2 (a7w, a8w, a9w) with val loss rising afterwards: the warm-start val curve is "best right after init, then degrades" - consistent with lr 2e-4..3e-4 on a fresh AdamW kicking the converged net out of its optimum (a6w is the exception, best at 9).
- Within a run, best epoch is mostly within 1-3 epochs of the final one for p16 runs (flat plateau, differences 1e-5..3e-5), so best.pt vs last differs little there. Exception: a5 (4 vs 12).
- The generation-9 losses coincide with 10.7k steps vs 59k for the champion; a9f lost 65 although its val curve is smooth and converged.

HYPOTHESIS (not proven):
- Val loss on one pool is a weak/unreliable checkpoint-selection criterion for the warm runs (the selected epoch 1-2 is nearly the unchanged init, so best.pt==champion-ish, yet it still lost -28..-42: val loss does not even rank "init copy" correctly vs strength; suggests the val pool is not aligned with fixed-node play strength or noise from QAT export dominates). Could also be export/QAT rounding.
- Warm-start failure is optimizer shock (no warmup, fresh Adam moments, lr too high), not data. Lower lr (5e-5, as ctl9 w2 uses) and/or warmup/moment-loading should help.
- a9 loss mainly due to steps/budget/pool mix (confounded; ctl9 designed to separate).
- A fixed-node mini-match among epoch checkpoints is a better selector than val loss (new --save-every-epoch enables this).
- Caveat: SPRT Elo values are early-stop estimates (wide CIs, +-35), a7f -4.8 vs a7 -46 shows lambda 0 is consistently better in pairs (a6,a7,a8,a9) - PROVEN direction in 4/4 pairs, size uncertain.

## 2. Code options (bt-nr/tools/nnue_train.py), all default off
- `--warmup-steps N`: lr *= (step+1)/N for step<N (lr_scaled; N=0 returns lr_at unchanged). Recorded in config.json only when >0 (resume-safe).
- `--save-every-epoch`: writes epoch-XX.pt {model, step, val_loss, config} after the epoch val; no change to checkpoint.pt/best.pt.
- `--load-init-optimizer`: with --init-checkpoint, loads AdamW moments if present (checkpoint.pt has them, best.pt/champion best files do not; prints WARNING and uses fresh optimizer otherwise). Weight decay reset to this run's; lr/step schedule fresh. Skipped for A1->A2 widening init. Recorded in config only when set.
- `--lr-final-ratio` exists (default 0.01; the auto script passes 0.1) and is applied as base*(r+(1-r)*cosine): verified in lr_at.
- Default-path equivalence by reading: new cfg keys only when flags set; lr_scaled with warmup 0 skips the multiplier; epoch save and optimizer load are guarded by getattr flags. py_compile OK. Not executed.

## 3. Recommended grid for tomorrow (score-only, lambda 0, seed 6, fixed-node SPRT vs A8F)
Warm starts must start from the champion's checkpoint.pt (with optimizer) not best.pt, ideally:
| id | init | lr | warmup | epochs/steps | data | note |
|---|---|---|---|---|---|---|
| W1 | A8F checkpoint.pt | 5e-5 | 0 | 6 | gen9 pool | = ctl9 w2 (only best.pt, no moments) |
| W2 | A8F checkpoint.pt + --load-init-optimizer | 5e-5 | 500 | 6 | gen9 pool | isolates moment loading |
| W3 | A8F | 1e-4 | 1000 | 6 | gen9 pool | lr/warmup sensitivity |
| W4 | A8F | 2e-5 | 0 | 4 | gen9 pool | very gentle |
Use --save-every-epoch on all and play a short fixed-node match (e.g. 100 pairs) of epoch 1..N vs A8F instead of trusting best.pt.
From-scratch (p16) arm for pool questions: 40 epochs lr 2e-4 (~35k steps, ctl9 Y) and X (all pools, 20 ep). Keep steps >= 30k; <=11k steps never beat the champion.
Do not compare val losses across rows. Keep lr-final-ratio 0.1.

## 4. What ctl9 (n6_gen9_control.py) will and will not answer
Will: RL100 vs RL25 (same FENs/teacher, 10000 vs 2500 node labels, 12 ep lr 3e-4 from p16): does label budget matter, independent of positions; direct RL100-vs-RL25 SPRT. Y: same gen9 data, 40 epochs (35.6k steps): is a9 just undertrained? X: all pools gen5-9, 20 ep: does the pool mix at gen8-like step count recover strength? w2: warm start lr 5e-5, 6 epochs, from A8F best.pt, score-only.
Will not: separate pool mix from step count within X (both change vs a9); test warmup, moment loading or epoch selection (best.pt always used, so selection effects stay confounded); give warm-start answers for lr other than 5e-5 or with Adam moments (best.pt lacks them); RL runs use only 1.2M rows / 12 ep (~ 880 steps/ep x? fewer steps than a8), so RL vs Y/X is not step-matched; single seed, SPRT [0,15] gives accept/reject only, no precise Elo; no check of val-loss usefulness (best.pt by val loss only).
