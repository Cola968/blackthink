# H512 king-mirror training experiment: preparation (2026-12-19)

Prepared only; nothing was trained, no GPU used, no SPRT run. No strength claim.

## Start (after Gen11 and the ctl9 chain are finished, no HOLD)
    <work>\pytorch-v05-cu132\Scripts\python.exe tools\n6_km_train.py --variant km --out <work>\gen2-run\km1
Check first: `--dry-run` (all paths/preconditions/commands, writes nothing) and `--print-plan` (SPRT lines). Rerun the same command to resume
(state `km_state_km.json`; training resumes from `run-km/checkpoint.pt`, also mid-epoch every 1000 steps). The script refuses (exit 3) while
auto/PAUSE starts with HOLD, ctl9/RUNNING pid is alive, an orchestrator child pid (state.json `child`) is alive, GPU utilisation > 30 % on 3 consecutive
samples, nvidia-smi is unreadable, or (if `tools/n6_leases.py` exists with `any_active/active_leases/list_active(root)`) a lease is active.

## Design
- Pool: newest complete `gen2-run/pack-auto-<k>-train` by reference (today k=11: 37.36M train, 1.27M validation rows = gens 11,10,9,8), nothing copied.
  `--pool-gens 12,11,10,9` instead builds a hard-link pool (same rule as the orchestrator, no extra disk).
- Trainer: `nnue_train.py` HAS resume (identical command + same config continues from checkpoint.pt; config mismatch is rejected), so a kill/stall costs at most 1000 steps.
  The script copies checkpoint.pt after each segment to `snapshots/`. Stall 1500 s without log output, wall limit 9000 s per segment (orchestrator: 7200), max 4 segments.
- Recipe: `--arch 2 --king-mirror --bucket-scheme 1 --qat --hidden 512 --batch 16384 --save-best --seed 6`, from scratch (no warm start is possible).
  lr 1e-3, lr-final-ratio 0.01, lambda 0.25 = the from-scratch recipe that produced h512-p16 (the orchestrator's 1e-4..5e-4 / ratio 0.1 are warm-start fine-tune values and
  would barely move a random net). The Gen9 "X" recipe (lr 2e-4, lambda 0) is a warm-start recipe and is NOT used here.
- Steps: a Gen10 warm run is 59,480 steps (20 ep x 2,974), the chain (p16, gens 6-11, each 12-20 epochs) accumulated several hundred thousand steps. A scratch net on ~37M rows
  at 20 epochs would get only ~45k steps. Default `--target-steps 120000` (53 epochs on the current pool, ~4,500 s at the measured ~27 steps/s, inside the 7,200 s limit, 9,000 s allowed).
  This is still below the lineage's cumulative steps (honest limit); more epochs on the same rows mostly raise overfitting risk, not the data budget.
- Export: `nnue_export.py` (king_mirror read from config.json) with `--engine bt-km.exe` cross-check; gates identical to the orchestrator
  (mismatches 0, positions > 0, Q3_FID present, all binding gates true, qat_run true). Note: bt-km's exporter/trainer predate bt-nr's `--fast-validation` and `--stream-chunk-rows`,
  which are therefore not passed (the 37-49M-row split fits on the GPU: 1.2-1.6 GB).
- Parity: the exported net must load through the independent Python loader (flags bit 1, 3072 features), eval of 20 FENs (python reference vs engine `eval`) must agree exactly.
- Engine: `bt-km.exe` built from this worktree's src (clang++ -O3, static, `-Wl,--stack,67108864`).

## Fairness (read before interpreting any result)
A from-scratch mirror net on 11-48M rows is NOT comparable to the warm-started lineage (champion h512-a10w saw ~8 generations of data and several hundred thousand steps).
A loss against the champion proves little; a win would be remarkable. A fair comparison needs the same data budget and optimiser steps. Fairest affordable design:
run the scratch control `--variant ctl` (identical recipe, pool, steps, seed, without `--king-mirror`; ~75 min GPU, ~same disk) and compare km vs ctl (SPRT 25k nodes, km vs ctl);
only km vs champion is additionally reported, as an upper-level sanity check. Residual unfairness: the ctl net has 6144 first-layer features vs 3072 (that is the point of the feature).
Single seed; no variance estimate.

## SPRT plan (queued, NOT run; `--print-plan` prints the exact lines for the current champion)
Both sides use the same engine binary, `Singular=1`, `Hash=128`, openings `blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt`, [0,15], alpha=beta=.05:
1. fixed 25k nodes (`--nodes 25000`, max 1500 / min 100 pairs), candidate `EvalFile=h512-km.bnn`, baseline `EvalFile=<champion>`.
2. only after H1: `--tc 10+0.1` (max 600 / min 100 pairs).
3. optional control line: same as 1 with `--variant ctl` outputs as the baseline net (run `--print-plan --variant ctl` for the ctl-vs-champion lines).
