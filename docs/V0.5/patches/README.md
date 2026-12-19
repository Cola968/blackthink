# Patch notes (NOT applied; proposals for the coordinator)

0001-orchestrator-gate-and-run-leases.patch.txt  (git diff --no-index, paths relative to tools/)
  - gate(): only change is `from n6_leases import ctl_running` instead of n6_ctl_guard (3-line adoption; shim also honours legacy ctl9/RUNNING).
  - run(): the diff shows a PROTOTYPE that acquires AFTER Popen. The intended change is to acquire BEFORE Popen so the orchestrator waits at the
    stage boundary behind a queued TC lease (FIFO) instead of starting on top of it:
        kind = 'gpu_train' if name.startswith('train') else 'selfplay' if name.startswith('selfplay') else 'export' if name.startswith(('export','qc')) else 'cpu_fixed'
        units = {'cpu_fixed': conc workers, 'selfplay': workers, 'gpu_train': 2, 'export': 1}
        lease = n6_leases.acquire(str(s.R), kind, units=units, owner='orch', timeout=None, pid=os.getpid(), note=name)   # before Popen; heartbeat: call n6_leases.heartbeat(R, kind) in the 10 s loop
        ... existing Popen/loop ...
        finally: n6_leases.release(str(s.R), kind)           # on every exit path incl. stall/limit kills
    Limits/stall timers must start AFTER the lease is granted (t0 = time.time() after acquire), otherwise waiting would count as stall.
    Own-pid lease (pid=os.getpid()) + heartbeat means a crashed/killed orchestrator frees the lease within HB_TTL=120 s (watchdog restart is safe).

0002 (queues; text only, scripts live in bt-nr and gen2-run): n6_lmr_queue.py, n6_queue4.py, n6_queue5.py, n6_test_queue.py, n6_final_calib.py, n6_night_calib*.py
  - replace `from n6_ctl_guard import acquire_ctl, release_ctl` by `from n6_leases import Lease`
  - stage 1 (fixed-node, load independent): `with Lease(R,'cpu_fixed',units=conc,owner='queueN'):` (or no lease while the orchestrator is idle-tolerant)
  - stage 2 (10+0.1): replace `acquire_ctl(R) ... finally: release_ctl(R)` by
        with Lease(R, 'cpu_tc', owner='queue5', max_hold=4*3600, timeout=6*3600): ...run 10+0.1 SPRT...
    The TC request queues FIFO behind a running orchestrator stage and then waits the stage boundary; after release the orchestrator has >=20 min.
  - n6_test_queue.py: replace the `while OWNER_QUIET or ctl9/RUNNING ...` poll by nothing (the lease blocks); keep OWNER_QUIET check.
  - n6_confirm_then_gen10.py: abort condition `ctl9/RUNNING live` -> `n6_leases.ctl_running(R)`.
  - Transition: while old scripts run, acquire_ctl still writes ctl9/RUNNING; the shim ctl_running() reads both, so mixed operation is safe for the orchestrator.
    Old queues cannot see leases, so switch all queues in one step, or have a new TC queue also hold ctl9/RUNNING (n6_ctl_guard.acquire_ctl) for its lease duration.

0003 scheduler/watchdog (text only)
  - watchdog n6_gen2_watchdog.py: skip the idleness restart when `n6_leases.status(R)` shows a live cpu_tc lease or any lease with owner != 'orch' (today a TC test looks like
    'idle CPU<8%' only if queue is quiet; with leases the cause is explicit). One line next to the PAUSE/STOP/paused test:  `or n6_leases.ctl_running(R)`.
  - scheduler n6_gen2_scheduler.py: no change needed; NIGHT/PAUSE stay in force (leases are orthogonal). Optionally write phase=quiet -> `acquire('cpu_tc', owner='owner_quiet')` is NOT recommended (PAUSE already does it).


---
UPDATE 2026-12-19: the patches above are SUPERSEDED by complete integrated files (tools/n6_gen2_auto.py, n6_gen2_watchdog.py, n6_queue4.py, n6_queue5.py, n6_lmr_queue.py, n6_leases.py on this branch) and the procedure in docs/V0.5/LEASE-DEPLOY-RUNBOOK-2026-12-19.md. Do not apply the 0001 patch text (its run() prototype acquires after Popen).
