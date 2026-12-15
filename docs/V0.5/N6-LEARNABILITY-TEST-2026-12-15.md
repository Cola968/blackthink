# N6 mini learnability test (diagnostic only — no network is exported or releasable) — Claude, 2026-12-15

Purpose: separate "can the existing guarded H512 learn at all?" from the production question. Tool `tools/n6_learnability.py` (no .bnn written, nothing exported, no approval path). Data: 2,048 train rows + 700 game-disjoint validation rows from the current paired human pack (Lichess 2026-08, first 10k selection rows, 400k-node teacher labels, λ=0); disjoint from dev-504, hist-515, sealed holdout (selection exclusions verified). Init: the same `teacher-h512.pt` as the A/B runs (C_R2 prefix 256 frozen, cancelling active init). Full-batch AdamW, 300 steps, seed 6, GPU, deterministic. Checked every 25 steps: loss, gradient norms (new channels vs frozen part before masking, w1, total), float/grid/integer evaluations (integer = `nnue_export.quantise` + `quantised_cp_batch`, the export reference), weight movement (float L2 and number of changed integer-grid cells).

## Result: the network learns; no defect found in initialization, freezing, quantization or loss
| condition (2,048 rows, 300 steps) | train MSE (grid) | val MSE (int) init→end | new int cells changed | frozen cells changed |
|---|---|---|---|---|
| A frozen prefix, QAT, no anchor, LR 1e-3 | 0.0098 → **0.000002** | 0.01016 → 0.01134 | 385,759 | **0** |
| A2 same, LR 1e-2 | → 0.000004 | → 0.01034 | 424,927 | 0 |
| A3 same, LR 1e-4 | → 0.00045 | → 0.01100 | 382,770 | 0 |
| B frozen, QAT, anchor 0.25, LR 1e-3 (production loss) | → 0.00039 | → 0.01035 | 373,592 | 0 |
| C frozen, plain float (no QAT) | → 0.000000 (float) | → 0.01157 | 389,529 | 0 |
| D unfrozen (full 512), QAT | → 0.000001 | → 0.01089 | 289,585 | 286,905 |
| E unfrozen, float | → 0.000000 (float) | → 0.01127 | 290,571 | 287,654 |

- **Gradients:** nonzero at init in the new channels (‖g_ft,new‖=8.0e-3, frozen part 1.2e-2 before masking, total 2.1e-2) and decaying as the fit improves (step 100: 2.3e-4). Masked frozen gradients are discarded; the frozen prefix is bit-identical after 300 steps in every frozen condition (`dW_frozen_max` = 0.0, `frozen cells changed` = 0).
- **Weight movement:** new-channel ft L2 change 8.1 after 25 steps, 12.0 after 300 (LR 1e-3); at LR 1e-4 still 8.4. For comparison the earlier A/B pilot (30 steps, LR 1e-4, anchor, batch 2048 over 62k rows) moved max |Δw| only 1.7e-3, below one integer step.
- **Float vs integer:** at init plain-float, QAT-grid and integer references agree to 0.5 cp mean (truncation only). After training the QAT-grid forward and the integer reference still agree to 0.5 cp (grid↔int), while the plain float forward drifts 6–11 cp from the integer net (QAT conditions) — the grid is what the engine computes. Integer val evaluation changed by 70–83 cp mean abs vs init in condition A (overfit), 88 cp in D.
- **Overfitting as expected:** with 2,048 rows every condition memorizes (train MSE −99.98 %), validation MSE rises 2–12 % (best: B anchor 0.25 +2.0 %, A2 +1.8 %). This confirms capacity and trainability, not generalization.

## Conclusions (diagnostic only)
1. The guarded H512 *can* learn: loss, gradients, optimizer, QAT grid and integer export path all respond; frozen weights are respected exactly. The earlier "no change" pilot (30 steps, LR 1e-4) was too few/too small updates and the 20-epoch LR 1e-3 pilot degraded validation because it fit 40k-label noise on quiet-only data — not an initialization, freezing, quantization or loss-function failure. No further defect hunt in these four components is indicated.
2. Teacher vs 400k labels on validation: MSE 0.0102 (the static eval is further from the deep-search label than from the 40k one, 0.0036 on the first pack) → real signal to learn from the 400k labels.
3. Nothing here is a candidate: weights were not exported, overfit nets are discarded, and no strength or release claim follows.

Next (as ordered): continue the controlled 40k vs 400k and separate WDL comparison on the full paired pack after owner receipt confirmation; predeclared LR 3e-4 may be revisited because LR 1e-4 and 1e-3 both learned in the overfit test (generalization is the open question).
