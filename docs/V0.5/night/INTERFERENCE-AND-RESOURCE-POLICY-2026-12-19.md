# Resource policy, interference benchmark and T1 result (2026-12-19)

All numbers are local, relative measurements on this machine (Ryzen 7 5700X 8C/16T, RTX 4070). No release, promotion or external Elo claim is derived from this document.

## 1. T1: A11W vs A10W under exclusive 10+0.1 (replaces the contaminated 3+0.03 runs)
- Fixed sample 300 pairs (600 games), no early stop, 4 games in parallel, 1 thread, Hash 64, paired openings, `cpu_tc` lease held 13:22-14:32 (nothing else ran).
- Result: **+32.5 Elo [+16.6, +48.6]**, W/D/L 124/408/68, no forfeits, classic SPRT verdict H1 (LLR +6.84, informational only). Both sides Singular=1, same engine binary.
- Reading: A11W is better than A10W under clean 10+0.1 conditions. A11W stays the chain champion (provisional by the owner rule; no promotion beyond the chain, A10W+Singular remains the frozen release candidate). Teacher/warm-start review before Gen12 was not triggered (no loss).

## 2. Interference benchmark, run 1 (par8, 13:59-14:45; result INCONCLUSIVE by rule, policy stays deny)
8 parallel single-thread engines (selfplay / fixed-node SPRT load), 4 block triples idle / GPU training + engines / GPU training alone. Full table: `INTERFERENCE-RUN1-par8-2026-12-19.md`.
- Raw (not valid by rule): TC NPS loss 5.1 % [0.5, 7.6]; fixed-node nodes/s loss 9.9 % [4.4, 16.2].
- Training throughput: 26.0 steps/s with 8 engines vs 26.6 alone (-2.2 %).
- GPU 70-85 % util, 100-117 W, max 77 C (training alone 74-77 C).
- **Why inconclusive:** (a) all idle blocks were flagged "GPU not idle": the desktop (browsers, Roblox, shell) showed 30-40 % GPU util at only ~23-28 W, i.e. compositing, not compute; (b) the training-alone blocks ended early (1500 steps at ~26/s = 58 s < block). Also the fixed-node metric (200k nodes = 0.2 s per search) is dominated by process start/hash overhead.
- Fixes applied for run 2: idle blocks are invalid only if GPU util > 10 % **and** power > 50 W; `--steps 6000`; fixed-node 1,000,000 nodes. Foreign desktop CPU load (CPU mean 72-82 % with only 8 engines) is a noise source that affects both conditions; it is reported, not removed.
- Run 2 (`par8b`) is queued behind selfplay-12 (exclusive `cpu_tc`, ~15 min); the policy is written by `--apply-policy` only if the fixed-node verdict is ALLOWED (median loss < 5 %, CI upper < 5 %), the training loss < 40 % and no block is invalid.

## 3. Lease manager changes (branch claude/n6-resource-mgr, copied to bt-nr/tools)
- `leases/policy.json`: GPU training may share the machine with `selfplay` / `cpu_fixed` only if the policy allows it (`gpu_with_selfplay`, `gpu_with_fixed`, `max_cpu_units_with_gpu`). Default and current policy: no overlap. `cpu_tc` (10+0.1 and 3+0.03) is always exclusive and never overlaps.
- Defect found and fixed: a `cpu_tc` ticket held back by the 20-minute fairness window still blocked every later non-TC ticket (strict FIFO), so the machine idled although the TC test could not start (observed 14:45-14:53, orchestrator selfplay queued behind queue6's T2 ticket). Now a fairness-blocked TC ticket does not block other work. Test added.
- Idle diagnosis `waiting_for_lease` (also behind TC holders, with holder pid) installed in the running idle logger (restarted from bt-nr 13:55).
- Automatic external calibration is configurable: `auto/ext_calibration.json {"external_calibration": "auto"|"off"}` (currently off). The promotion counter `promos_since_ext` is no longer reset by hand (restored to the true value 2); promotion history stays in `state.json` `history` (a8f, a10w, a11w). `auto/EXTERNAL_NOW` still triggers it manually. Note: `auto/config.json` belongs to the scheduler (workers/conc/games); my first attempt to use that file for the switch was overwritten by the scheduler, so the first orchestrator restart at 14:53 queued an external calibration for ~40 s before I moved the switch to its own file and restarted (nothing of it ran).
- Tests: 45 lease/orchestrator tests, 12 benchmark tests, ext_mode test: OK.

## 4. Open
- Run 2 result and policy decision; KM training only in parallel to selfplay if the policy allows it.
- T2 (RC vs A8F), T3 (RC vs N5.1), T4 (Singular vs Singular+IIR+BadCaptOrder=2) follow in exclusive slots; Gen12 selfplay-12 running since 14:54 (teacher a11w, recipes c0/v1/v2/v3).
