# N6 guarded H512 A/B, 20 epochs — result (Claude, 2026-12-15 ~18:00)

Setup (owner-confirmed): identical init (`teacher-h512.pt` from C_R2, frozen 256-unit prefix), human pack 62,336 train / 6,823 val (byte/replay audit PASS, 9331fbf), seed 6, batch 2048, **20 epochs = 600 steps/arm**, LR 1e-3→1e-4, QAT, anchor 0.25; only WDL λ differs (A 0.0, B 0.25). Runner change: only `--epochs`/`--lr` parameters added (defaults unchanged; guard history now per epoch). Training ≈ 6 s/arm on the RTX 4070.

| | A score-only λ=0 | B λ=0.25 |
|---|---|---|
| final val score-MSE (teacher 0.003591) | 0.004119 (+15 %) | 0.006024 (+68 %) |
| final val mixed-MSE (teacher 0.016104) | 0.016725 | 0.018308 |
| max / fraction > 150 cp drift vs teacher | 294 cp / 1.9 % | 480 cp / 11.6 % |
| disposition | guard_rejected | guard_rejected |

Validation loss rose monotonically from epoch 1 in both arms (A 0.003596 → 0.004119; B 0.01633 → 0.01831; teacher baseline 0.003591 / 0.016104), i.e. no epoch ever beat the teacher; no `best.pt` qualified. Guards not loosened. **No qualified candidate net exists → no 504/515/holdout test, NPS, or SPRT was possible or run.**

## What this does and does not show
- On this pack, extra capacity trained at LR 1e-3 degrades fidelity to the teacher's search scores; λ=0.25 degrades score fidelity ~4× more than λ=0 (score-MSE +68 % vs +15 %, drift above the 150 cp bound on 11.6 % vs 1.9 % of validation rows). This is evidence about *score fidelity*, not about blunders or playing strength; no chess measurement was made.
- Not tested: smaller LR (the 30-step LR 1e-4 pilot was a no-op), larger/more tactical data. The pack labels are the teacher's own 40k-node scores on quiet positions, so the student (= teacher at init) starts at the best fit to them; there is little signal to learn from, so a negative result here does not refute guarded expansion generally.
- Answers so far: WDL causing blunders — not answered (no chess test possible); guarded H512 vs scratch — not answered; serious N6 candidate — **no**.
