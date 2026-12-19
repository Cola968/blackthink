# Resource analysis and lease design (2026-12-19)

## 1. Current state (read from tools/)
- `ctl9/RUNNING` holds one pid. `n6_ctl_guard.acquire_ctl` overwrites unconditionally (no holder check); `release_ctl` removes only if own pid. `ctl_running` = pid of live holder.
- Orchestrator `n6_gen2_auto.py`: `gate()` runs between stages: waits while `auto/PAUSE` exists, then while `ctl_running()` is live (30 s poll), then honours `STOP`. `run()` starts one detached child (selfplay, qc, train (limit 7200 s, stall 1500), export (3600/900), sprt-fixed, sprt-stc, long-confirm (5400), external, spsa), polls every 10 s, kills its own tree on stall/limit, writes `cpu_window.json`. It never checks the lock once a stage runs, and never preempts.
- Scheduler: sets `PAUSE`/`NIGHT` (quiet phase), clears only its own PAUSE. Watchdog (30 s): restarts orchestrator if dead, heartbeat >5 min, or CPU<8 % and GPU<5 % for 5 min unless PAUSE/STOP/halted/blocked/paused.
- Queues (`lmr_queue`, `queue4`, `queue5`, `final_calib`, `night_calib`) run stage 1 fixed-node (no lock) and stage 2 10+0.1 holding `acquire_ctl`; `test_queue` polls until `RUNNING` is absent; `confirm_then_gen10` aborts if RUNNING is live.
- Defects: (1) TC acquire does not wait for a running orchestrator stage, so a TC test may start on top of selfplay/training and be invalid; (2) re-acquire overwrites a foreign holder; (3) the orchestrator idles for the full TC test including GPU export/train/fixed SPRT stages that would not disturb a TC test only if they did not use CPU; (4) a stale file of a dead pid is handled, but a reused pid is not; (5) no fairness: a queue that releases and re-acquires in a loop starves the orchestrator (gate polls every 30 s).

## 2. Which jobs need what
| Job | CPU | GPU | Sensitivity | Exclusive with |
|---|---|---|---|---|
| (a) CPU-TC 10+0.1 SPRT, 4 games x 1 thread | all cores (4 engine threads + cutechess + OS headroom) | none | result depends on load (time losses, NPS) | every other CPU-using job incl. training dataloader; selfplay; fixed SPRT; export |
| (b) fixed-node SPRT | n workers x 1 thread | none | result load independent; only wall time | cpu_tc only; shares with others by core budget |
| (c) GPU training | ~1-2 cores (dataloader, python) + GPU | yes, one job | throughput drops if starved of cores | cpu_tc; second GPU job |
| (d) export/QC | 1 thread, short GPU use | short | none | cpu_tc (CPU), nothing else |
| (e) selfplay (bt_selfplay, workers) | n workers (heavy) | optional/none | none | cpu_tc; competes for cores with all |
| (f) light (status, git, analysis) | negligible | none | none | nothing (never blocks; must not be started during TC if it burns CPU, owner discipline) |

Conclusion: only (a) needs a truly exclusive machine. Everything else is a core budget problem: gpu_train(2) + cpu_fixed(n) can coexist on an 8-core box. The current single lock treats all of them like (a).

## 3. Lease scheme (implemented in `tools/n6_leases.py`)
- Directory `<R>/leases/`: active `<kind>.<pid>.json` (pid, owner, units, start, hb, hb_ttl, max_hold, note); FIFO tickets `queue/<time_ns>.<kind>.<pid>.json`; `state.json` (last_tc_grant/release, other_demand_ts); `.mx/` short mutex dir (os.mkdir atomic, overridden after 10 s if holder crashed). All writes tmp + `os.replace`.
- Kinds and budget: CAP = `N6_LEASE_CAP` or cpu_count. `cpu_tc` units = CAP (so exclusive with every unit-holding lease, singleton). `gpu_train` 2 units, singleton. `export` 1, `cpu_fixed` n, `selfplay` n, `light` 0 (never queued, never blocks). Grant if singleton free and sum(held)+units <= CAP.
- No overwrite: lease file name contains the pid; a foreign lease is never touched. Stale reaping (dead pid, or heartbeat older than hb_ttl=120 s for self-owned leases) happens inside every acquire/status/reap; a reaped cpu_tc stamps `last_tc_release`.
- FIFO: a request is granted only if no earlier ticket conflicts with it (pairwise: same singleton kind, or units sum > CAP). A queued TC therefore blocks later heavy starts (no starvation of TC) and a queued orchestrator stage blocks later TC (no starvation of orchestrator). Non-conflicting small leases may overtake.
- Fairness window: after a cpu_tc release, a new cpu_tc is blocked for `fair_s` (default 20 min) if non-TC work asked for a lease since the last TC grant. If nobody else wants the machine, TC runs back to back.
- Lock ordering: `acquire_many` sorts by ORDER (gpu_train, export, selfplay, cpu_fixed, cpu_tc); never take a lower-order lease while holding a higher one.
- Max wait: `timeout` (returns None, ticket removed). Max hold: advisory (`max_hold`, shown as `overdue` in status); the module never kills a holder; stage `limit`/stall in the orchestrator and the queue's own deadline stay the enforcement.
- Shim: `n6_leases.ctl_running(R)` returns the pid of a live cpu_tc holder, a non-orchestrator gpu_train holder, or the legacy `ctl9/RUNNING` pid; orchestrator leases (owner `orch`) never block the orchestrator. Adoption = change one import line in `gate()`.
- CLI: `n6_leases.py --root R acquire <kind> --pid P | release <kind> --pid P | status | reap | run <kind> -- cmd...`.
- Limitation: pid reuse (a dead holder's pid reused by an unrelated process) keeps a lease alive until that process ends; the heartbeat (`hb_ttl`) covers self-owned leases only.

Effect on the reported problem: while a 10+0.1 test needs the machine, orchestrator heavy stages still wait (unavoidable; they would perturb the test). Gains: TC waits for the stage boundary instead of starting on top; the orchestrator gets a guaranteed window after each TC test; fixed-node SPRT queues no longer hold the whole machine; export/QC (1 core) and fixed SPRT can run during GPU training. Training and fixed SPRT cannot run during a TC test.

## 4. Idle accounting
`tools/n6_idle_log.py` samples CPU (psutil if present, else CIM LoadPercentage) and GPU (nvidia-smi) each 60 s; GPU <10 % is idle and gets a cause: pause_hold, pause, night, stop, hard_lock, owner_quiet, tc_or_lock_holder (pid + command line), orch_blocked, gpu_stage_not_gpu (a CPU stage is running), orch_between_stages_or_dead (last auto.log line). Output `gen2-run/idle/idle-YYYYMMDD.csv`; `--summary [YYYYMMDD]` prints minutes per cause. Not started against gen2-run.

## 5. GPU training with limited CPU workers next to fixed-node tests (design only)
Proposal: allow `gpu_train` (2 units: 1 main + 1 dataloader worker, `num_workers<=1`) together with `cpu_fixed` limited to CAP-2 workers (6 on 8 cores) and never together with cpu_tc. Risks: dataloader starvation lowers GPU utilisation; fixed-node results stay valid (node-limited) but wall time rises. Measurement plan for the coordinator (not run): (1) baseline training throughput (samples/s) alone; (2) with fixed SPRT at 2, 4, 6 workers, record samples/s and games/h; (3) accept the largest worker count with <10 % training slowdown; set orchestrator unit counts accordingly; (4) keep idle log running to compare idle minutes before/after. Use process priority BELOW_NORMAL for fixed-node workers (the orchestrator already uses BELOW).

## 6. Adoption steps
1. Review `tools/n6_leases.py`, run `python tests/test_leases.py` (8 tests, ~7 s, temp dir).
2. Optional first step, zero risk: start `n6_idle_log.py` (only by order) to quantify idle causes.
3. Switch all queue scripts at once (patches/README.md 0002), then the orchestrator `gate()` import and `run()` leases (0001), at a stage boundary with a restart of the orchestrator; keep ctl9/RUNNING compat until all old scripts are gone.
