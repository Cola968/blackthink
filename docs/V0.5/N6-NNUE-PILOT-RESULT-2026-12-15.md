# N6 guarded H512 A/B pilot — result (Claude, 2026-12-15 17:20)

Setup (plan.json, dry-run `pilot-dryrun.json`): C_R2 H256 → guarded H512 (cancelling init, first 256 hidden units + both head halves + output bias frozen), human pack 62,336 train / 6,823 val rows (owner-confirmed experimental pack, see N6-HUMAN-PACK-REVIEW), seed 6, batch 2048, 1 epoch = **30 optimizer steps per arm**, LR 1e-4→1e-5, QAT, anchor 0.25, only WDL λ differs (A score-only λ=0, B λ=0.25). RTX 4070, ~1 min per arm. Host tests passed (16 run, 15 OK, 1 skipped).

## Facts
- Frozen part intact: after training the 256-unit prefix of `ft.weight`, `b0`, and the frozen `w1` halves differ from the init by exactly 0.0; the new units changed (max |Δ| 1.68e-3 in A, 1.53e-3 in B) → the optimizer trains only the new capacity.
- Common validation objectives (6,823 rows): candidate vs teacher pure-score MSE 0.0035906220489 vs 0.0035906220430, mixed(0.25) MSE 0.016104359586 vs 0.016104359594; **max |drift| 9.5e-5 cp** in both arms. The candidates are functionally identical to C_R2 (Δ below one quantization step).
- Dispositions: A `guard_rejected` (no validation improvement over the teacher — guard requires improvement); B `integer_guard_rejected` (Q3 export report written, integer candidate = teacher: delta_loss 0.0). **No candidate .bnn exists; no 504/515/holdout test and no SPRT possible.** Gates were not loosened.
- Q3 for B: grid fidelity max 0.9999 cp (PASS), engine cross-check 0 mismatches on 6 positions; the plain-float vs quantised gap (mean 27.5 cp) is irrelevant here (QAT run, PTQ gate non-binding).

## Interpretation (no strength claim)
The pilot is **uninformative, not a refutation**: 30 Adam steps at LR 1e-4 move weights by ≤1.7e-3, less than the integer grid, so the exported nets equal the teacher. It says nothing about whether WDL (λ=0.25) causes blunders, nor about guarded expansion vs scratch. A meaningful comparison needs substantially more update steps (more epochs and/or larger LR, identical in both arms, predeclared) — this requires a changed runner configuration and a new owner decision; not started.
