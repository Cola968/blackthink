# N6 scaling plan 50M / 100M – automated, gated, NOT started (Claude, 2026-12-14)

Preconditions (all must be true; the planner never starts anything): (1) N6 acceptance file `N6-ACCEPTANCE.json` fully passing (≤ 8/504 at both budgets, holdout, strength, parity, CPU release) **or** an explicit owner decision to scale for quality reasons; (2) written exclusive CPU/GPU release by Codex; (3) frozen teacher unchanged (C_R2-calibrated 43ee459a…, native engine 813196dc…, same search params); (4) owner approval for the stage.

Numbers from `tools/n6_scale_planner.py` (baseline 750 raw rows/s, 96.1 % unique yield; 32.6M raw rows already exist and are reusable because teacher/params are identical; disk 31 GiB free): 50M unique needs 52.0M raw → **19.4M new raw rows = 7.2 h** at 750/s (5.4 h at 1,000/s, 3.6 h at 1,500/s); 100M unique needs 104.1M raw → **71.5M new = 26.5 h** (19.8 h / 13.2 h). Disk peak ≈ 6 GB (50M) / 10 GB (100M) – fits. Training: ~0.1 h (50M) / ~0.2 h (100M) for 3 epochs on the RTX 4070 (50 s/epoch per 25M rows).

Stage machine (each stage resume-safe; state file; checkpoints; stop on any gate failure):
- **S0 gate**: read N6-ACCEPTANCE/owner release, process-idle check (no timed test), disk ≥ 2× needs, teacher hashes.
- **S1 datagen (50M first)**: `n6_scale100.py` campaign on the existing root (`campaigns\teacher-43ee…-813196dc…`), 64-game chunks, workers 16, target raw rows 52.0M; **yield checkpoint at 25 %, 50 %, 100 %**: if unique yield < 94 % or per-chunk duplicate share rises > 8 %, stop and report (more games from the same openings saturate).
- **S2 pack**: dedup across all chunks, exclusion keys, strict game-level train/val split, `train-plan` shard-hash verification, replay of 512 games, data statistics (WDL, |cp| quantiles, stm balance) compared with the 25M pack; stop on drift.
- **S3 train**: H512 BT-A2 from scratch, standard recipe unchanged (MSE, 75 % score / 25 % result, QAT, seed 6, 3 epochs); compare val loss with the 25M run (6.82e-3); no recipe change.
- **S4 export + parity**: Q3 export, fidelity gate, engine cross-check, productive-engine parity (`n6_h512_nnue_parity.py` flow), handoff manifest with explicit CPU release.
- **S5 evaluation by Codex**: 504 at 25k/100k/500k/12 ms, independent QA sets (`n6_indep_*`), holdout once, SPRT vs H512-25M. 100M only if 50M shows a measured gain (miss counts and SPRT), otherwise stop.
Acceleration prerequisite (separate branch `claude/n6-datagen-speed`, benchmark prepared and unmeasured): workers 12/16, hash 16/32/64, PGO for the selfplay Clang build, lazy accumulators (`NNUELazy`, `claude/n6-nnue-perf`) – any speed-up must keep the generated rows identical (same fixed seed ⇒ same games) before it is used for production data.
