# Lease integration: deployment runbook (2026-12-19)

Audience: the coordinator. Status: **prepared, not deployed**. Source of truth for the files: branch `claude/n6-resource-mgr` (worktree `bt-res`).
Live tree: `...\work\bt-nr\tools` (code) and `...\work\gen2-run` (state). Variables used below (PowerShell):

```powershell
$W  = 'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'
$R  = "$W\gen2-run";  $A = "$R\auto";  $NR = "$W\bt-nr\tools";  $RES = "$W\bt-res\tools"
$PY = "$W\pytorch-v05-cu132\Scripts\python.exe"
$TS = Get-Date -Format 'yyyyMMdd-HHmmss'
```

## 0. What is deployed

| file (bt-res\tools -> bt-nr\tools) | change |
|---|---|
| `n6_leases.py` (new in bt-nr) | + `on_wait` callback, `WaitReporter`, `ctl_holder`, `note_demand`, `proc_cmdline`, `Lease(legacy_ctl=True)` ctl9 mirror; shim never counts orchestrator-owned leases |
| `n6_gen2_auto.py` | leases in `run()`/`gate()`/mkpack, `take_lock` race-free (OS file lock), duplicate-orchestrator refusal, orphan reaping by command-line signature, Gen >= 12 recipes |
| `n6_gen2_watchdog.py` | lease aware (no idle restart while a lease holder / lease wait explains the idle machine), kills only verified processes |
| `n6_queue4.py`, `n6_queue5.py`, `n6_lmr_queue.py` | `cpu_fixed` (conc units) for fixed-node tests, `cpu_tc` (+ ctl9 mirror) for 10+0.1 tests, one lease per test |
| `n6_interference_bench.py` (new, optional) | controlled GPU-vs-CPU interference benchmark; not part of the live campaign |
| `n6_gen2_scheduler.py`, `n6_ctl_guard.py` | **unchanged** (byte-identical to live; do not copy) |

Unchanged on purpose: stage list, limits/stall timers, SPRT parameters, PAUSE/STOP/NIGHT semantics, state.json format (only added keys: `waiting_lease`, `lease_wait_exceeded`, `last_lease_wait_exceeded`, `orphan_unverified`, `child.sig`, `child.lease`, `gens.<k>.pools|recipe_audit|reject_counted`).

Lease rules in one table (CAP = `N6_LEASE_CAP` or CPU count; **never set the variable for only one process**):

| stage / test | kind | units | notes |
|---|---|---|---|
| `selfplay-*` | selfplay | `config.json` workers | |
| `qc-*`, `mkpack-*`, `export-*` | export | 1 | waits for a TC test |
| `trainpack` | light | 0 | never blocks |
| `train-*` | gpu_train | 2 | singleton; may run next to cpu_fixed <= CAP-2 |
| `sprt-fixed-*`, `spsa-<k>-<it>` | cpu_fixed | `config.json` conc | load independent |
| `sprt-stc-*` (3+0.03), `long-confirm-*`, `external-*` (10+0.1), `spsa-*-validate` | **cpu_tc** | CAP (exclusive) | protected from every other unit-holding lease |
| unknown stage | by command (`--tc` -> cpu_tc, `--nodes` -> cpu_fixed), else cpu_tc | | safe default |
| queue scripts: fixed-node tests / 10+0.1 tests | cpu_fixed(conc) / cpu_tc | | one lease **per test** (the orchestrator gets a turn between tests; fairness window 20 min after a TC release if non-TC work waits) |

Behaviour: lease acquired **before** Popen; limit/stall timers start after the grant; released in `finally`; a thread heart-beats every 20 s (ttl 120 s); while waiting the orchestrator keeps its state heartbeat, logs
`waiting for lease <kind> held by pid <P> (owner ..., cmd ...)` at once and every 5 min, honours PAUSE/STOP (cancels the ticket, `gate()`, queues again), and after 6 h flags `LEASE WAIT EXCEEDED` in `auto.log` and
`state.json: lease_wait_exceeded` while **continuing to wait** (foreign holders are never killed). `gate()` still honours legacy `ctl9/RUNNING` and a live foreign `cpu_tc`/`gpu_train` lease; the orchestrator's own leases (owner `orch`) never block it.

## 1. Pre-flight (read only, anywhere, no side effects on the campaign)

```powershell
cd "$W\bt-res"
& $PY -m py_compile tools\n6_leases.py tools\n6_gen2_auto.py tools\n6_gen2_watchdog.py tools\n6_queue4.py tools\n6_queue5.py tools\n6_lmr_queue.py tools\n6_interference_bench.py
& $PY tests\test_leases.py ; & $PY tests\test_orchestrator_leases.py ; & $PY tests\test_interference_bench.py     # temp dirs only, ~1 min, no GPU
# the live files must still be what we started from (otherwise re-merge first):
git diff --no-index --stat "$NR\n6_gen2_scheduler.py" "$RES\n6_gen2_scheduler.py"       # must print nothing
git diff --no-index --stat "$NR\n6_ctl_guard.py" "$RES\n6_ctl_guard.py"                 # must print nothing
git log --oneline -3 -- tools/n6_gen2_auto.py                                           # baseline commit 'baseline copies of the live bt-nr tools'
git diff 891b440 --stat -- tools/n6_gen2_auto.py                                        # = exactly our change; compare the baseline with the CURRENT live file:
git show 891b440:tools/n6_gen2_auto.py > "$env:TEMP\base_auto.py"; git diff --no-index --stat "$env:TEMP\base_auto.py" "$NR\n6_gen2_auto.py"   # must print nothing; else the live file changed after we copied it
```
Repeat the last check for `n6_gen2_watchdog.py`, `n6_queue4.py`, `n6_queue5.py`, `n6_lmr_queue.py` (baseline commit `891b440`). If any differs, stop and re-merge the live edit into the bt-res copy.

Generation context (2026-12-19 12:30): the orchestrator is inside **Gen 11** (candidates `a11`/`a11w`/`a11f`, legacy recipes). A resumed Gen 11 keeps its recipes (they are stored in state.json) and the legacy per-candidate reject counting. The new recipes start with the first **new** generation (12).

## 2. Hold the orchestrator at a stage boundary

Goal: orchestrator alive, `child == null`, blocked in `gate()` because of a `HOLD` PAUSE. (`HOLD...` PAUSE files are never removed by the scheduler or any script; the scheduler only removes `PAUSE` files that start with `quiet phase; set by scheduler`.)

```powershell
Set-Content "$A\PAUSE" 'HOLD: lease-deploy 2026-12-19 (coordinator)'          # a running child continues; no NEW stage starts
```
Now wait for the boundary (do not poll aggressively; check every few minutes, long stages like training take hours):
```powershell
& $PY -c "import json;s=json.load(open(r'$A\state.json'));print('child',s.get('child'),'paused',s.get('paused'),'blocked',s.get('blocked'),'hb age',round(__import__('time').time()-s['heartbeat']))"
Get-Content "$A\auto.log" -Tail 3
```
Proceed only when **all** hold: `child` is `None`, `paused` is `True`, heartbeat age < 60 s, last `auto.log` line is a `... exit 0` / `PROMOTED` / `REJECTED` line (no stage started after it).
Verify there is really no child process (state and reality must agree):
```powershell
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'nnue_train|nnue_export|n6_native|sprt\.py|bt_selfplay' } | Select ProcessId,@{n='cmd';e={$_.CommandLine.Substring(0,[Math]::Min(140,$_.CommandLine.Length))}}
```
Expected: nothing belonging to the orchestrator. (Queue scripts such as `queue4/queue5` may legitimately show `sprt.py`; they are not the orchestrator's child. If a queue holds `ctl9/RUNNING` the orchestrator is already waiting in `gate()` and nothing is lost.)
If a TC queue test is running, wait for it or deploy anyway: the new code honours its `ctl9/RUNNING` through the shim.

## 3. Backup (rollback material)

```powershell
$B = "$R\deploy-backup-$TS"; New-Item -ItemType Directory $B | Out-Null
foreach ($f in 'n6_gen2_auto.py','n6_gen2_watchdog.py','n6_queue4.py','n6_queue5.py','n6_lmr_queue.py','n6_gen2_scheduler.py','n6_ctl_guard.py') { Copy-Item "$NR\$f" "$B\$f" }
if (Test-Path "$NR\n6_leases.py") { Copy-Item "$NR\n6_leases.py" "$B\n6_leases.py.PREEXISTING" }
Copy-Item "$A\state.json" "$B\state.json"; Copy-Item "$A\auto.log" "$B\auto.log.copy"; Get-FileHash "$B\*" | Out-File "$B\SHA256.txt"
```

## 4. Copy the new files (the running old processes keep running their already loaded code)

```powershell
foreach ($f in 'n6_leases.py','n6_gen2_auto.py','n6_gen2_watchdog.py','n6_queue4.py','n6_queue5.py','n6_lmr_queue.py','n6_interference_bench.py') { Copy-Item "$RES\$f" "$NR\$f" -Force }
& $PY -m py_compile "$NR\n6_leases.py" "$NR\n6_gen2_auto.py" "$NR\n6_gen2_watchdog.py"
Get-FileHash "$RES\n6_gen2_auto.py","$NR\n6_gen2_auto.py"    # hashes must match
```
Queue scripts: replacing the file does not affect a queue process that is already running (it keeps the old `ctl9/RUNNING` behaviour, which the new orchestrator honours). Queues started later use leases. Do not mix both generations of queue scripts for 10+0.1 tests on the same run if you can avoid it: an old queue ignores leases, but it still writes `ctl9/RUNNING`, which the new `gate()` and `run()`-gate see **before** a stage starts; it cannot see a running orchestrator stage (that was already true).

## 5. Restart orchestrator + watchdog (PAUSE HOLD is still in place)

1. Identify and verify the pids (by lock file **and** command line, never by name):
```powershell
$orch = [int](Get-Content "$A\orch.lock\pid.txt"); $wdog = [int](Get-Content "$A\watchdog.lock\pid.txt")
Get-CimInstance Win32_Process -Filter "ProcessId=$orch" | Select ProcessId,CommandLine     # must contain n6_gen2_auto.py
Get-CimInstance Win32_Process -Filter "ProcessId=$wdog" | Select ProcessId,CommandLine     # must contain n6_gen2_watchdog.py
```
2. Stop the watchdog first, then the orchestrator (`child` is null and PAUSE keeps both from restarting anything; the **scheduler** (compute phase, 60 s loop) will start whichever is missing - that is fine and uses the new files):
```powershell
taskkill /T /F /PID $wdog ; taskkill /T /F /PID $orch
```
3. Start them yourself with the same detached launcher the scheduler uses (or just wait <= 60 s for the scheduler). Starting twice is safe: the new `take_lock` refuses the second one.
```powershell
Push-Location $NR
& $PY -c "import n6_gen2_auto as a; a.spawn_detached(r'$PY', ['-u', r'$NR\n6_gen2_auto.py', '--root', r'$R', '--w', r'$W'], r'$A\orch'); a.spawn_detached(r'$PY', ['-u', r'$NR\n6_gen2_watchdog.py', '--root', r'$R', '--w', r'$W'], r'$A\watchdog')"
Pop-Location
```
The watchdog will respawn the orchestrator only if it is dead/stale; with `PAUSE` present it skips everything.

## 6. Verify the first log lines (still under HOLD)

```powershell
Get-Content "$A\auto.log" -Tail 6          # expect: 'orchestrator start pid <new> champion ...'; NO 'LEASES UNAVAILABLE'; NO traceback
Get-Content "$A\watchdog.log" -Tail 3      # expect: 'watchdog start pid ...'
Get-Content "$A\orch.err" -Tail 5          # must be empty / no traceback
& $PY -c "import json;s=json.load(open(r'$A\state.json'));print(s['orch_pid'],s.get('child'),s.get('paused'),s.get('waiting_lease'))"   # new pid, child None, paused True
& $PY "$NR\n6_leases.py" --root $R status  # no stale leases; no foreign holder you do not know
```
Duplicate-orchestrator check (safe: the second process exits at once without touching anything):
```powershell
& $PY -u "$NR\n6_gen2_auto.py" --root $R --w $W ; Get-Content "$A\auto.log" -Tail 1     # 'REFUSING to start: another live orchestrator holds auto/orch.lock (pid <new>)'
```
Confirm the lock files: `$A\orch.lock\pid.txt` = new pid, `$A\orch.lock.mutex` exists (new), no new `orch.lock.stale-*` beyond the one for the old pid.

## 7. Release the hold

```powershell
$p = Get-Content "$A\PAUSE" -Raw; if ($p -like 'HOLD: lease-deploy*') { Remove-Item "$A\PAUSE" } else { "PAUSE is not ours - do not remove: $p" }
```
Then watch the first stage start (within ~30 s):
```powershell
Get-Content "$A\auto.log" -Tail 5
Get-ChildItem "$R\leases" | Select Name                                     # '<kind>.<orchestrator pid>.json' while a stage runs
& $PY "$NR\n6_leases.py" --root $R status                                    # owner 'orch', note = stage name, hb recent
& $PY -c "import json;c=json.load(open(r'$A\state.json'))['child'];print(c['stage'],c['lease'],c['sig'])"
```

## 8. Rollback (any time)

1. `Set-Content "$A\PAUSE" 'HOLD: lease-rollback'`; wait for `child == null` if you can (otherwise the old orchestrator kills the child at its start and the stage resumes from its resumable state - this is the normal watchdog behaviour).
2. Stop watchdog + orchestrator exactly as in step 5.2 (verify command lines first).
3. Restore: `foreach ($f in 'n6_gen2_auto.py','n6_gen2_watchdog.py','n6_queue4.py','n6_queue5.py','n6_lmr_queue.py') { Copy-Item "$B\$f" "$NR\$f" -Force }`. `n6_leases.py` may stay (old code does not import it); remove it only if it did not exist before (`.PREEXISTING` file in the backup).
4. Leases directory: `Remove-Item -Recurse "$R\leases"` is optional (stale leases of dead pids are ignored). Remove stale `$A\orch.lock.mutex`, `$A\watchdog.lock.mutex` (harmless for the old code).
5. **If Gen >= 12 recipes were already created** (`state.json` -> `gens.12.recipes` has tags `c0,v1,v2,v3`) the old code would misread them (it ignores `epochs/prev`). With the orchestrator stopped, delete the key `recipes` (and `pools`, `recipe_audit`, `reject_counted`) of that generation in state.json (copy first) so the old code regenerates its own recipes; candidates trained as `h512-a12c0...` are simply ignored.
6. Restart both as in 5.3; remove `PAUSE` (only if it starts with `HOLD: lease-rollback`).

## 9. Post-deploy checklist

- [ ] `auto.log`: `orchestrator start pid <new>`; no `LEASES UNAVAILABLE`; no traceback in `orch.err`/`watchdog.err`.
- [ ] First stage after the hold shows a `leases\<kind>.<pid>.json` with owner `orch`; it disappears after the stage; `state.json child.sig` is non-empty.
- [ ] A second `n6_gen2_auto.py` start is refused (`REFUSING to start` in `auto.log`) and did not change `state.json`.
- [ ] Watchdog restart test **without side effects**: do NOT kill anything to test. Verify instead that `watchdog.log` shows no `restart:` lines for the next hour and `watchdog.hb` stays fresh.
- [ ] Next time a TC test (10+0.1 or 3+0.03) is due: expect `waiting for lease ... held by pid ...` lines in the queue log or `auto.log`, the TC test starts only after the orchestrator stage ended, the orchestrator continues after the test (fairness window 20 min), no `LEASE WAIT EXCEEDED` unless something is stuck >6 h.
- [ ] `ctl9\RUNNING` appears only while a queue TC test runs (mirror) and is removed afterwards.
- [ ] Idle log (`n6_idle_log.py`, optional): `waiting for lease` periods are not counted as unexplained idle; the watchdog log has no `restart: machine idle` while a holder/wait exists.
- [ ] At the first new generation (12): `auto.log` shows `gen 12: teacher ...`, `state.json gens.12.recipes` = `c0,v1,v2,v3` (+ `'' ,f` only for k=16,20,...), `recipe_audit` (rows_prev4/rows_prev2/steps), pool dirs `pack-auto-12-train-p4` / `-p2`, trainings named `h512-a12c0|v1|v2|v3`.
- [ ] After all four candidates of a generation are rejected: `rejects` increased by **1** (not 4); `auto.log`: `gen 12: no candidate promoted (...) -> ONE reject`.
- [ ] Optional once the machine is free and the owner agrees: run `n6_interference_bench.py` (section 10) and put its verdict into the lease rules (whether `gpu_train` may overlap `cpu_tc`).

## 10. Interference benchmark (owner go-ahead for GPU use required, machine must be free)

```powershell
& $PY "$NR\n6_interference_bench.py" --selftest                      # statistics on synthetic numbers only
& $PY "$NR\n6_interference_bench.py" --root $R --check-only          # exits 0 only if no lease/ctl9/child holder is alive (creates nothing)
# real run (needs PAUSE HOLD + no holders; takes an exclusive cpu_tc lease itself; ~10-15 min for 3 pairs; start detached with a log):
& $PY "$NR\n6_interference_bench.py" --root $R --engine <engine.exe> --net <champion.bnn> --pack <existing pack dir> --out-dir "$R\interference\run1" --blocks 5 --i-have-owner-approval-for-gpu
```
Verdict rule printed in `interference.md`: TC tests may overlap with GPU training only if the median NPS loss < 2 % and the 95 % bootstrap CI upper bound < 4 %; fixed-node tests if < 5 %. Use >= 5 pairs for a borderline decision. Result files: `interference.json`, `interference.md`.

## 11. Design notes for reviewers

**Gen >= 12 recipes** (`NEW_RECIPES_FROM = 12`; older generations keep their code path and state untouched): four warm candidates, all `init champion`, pure score target (`lam 0.0`) except V3, seed 6, batch 16384, QAT, `lr-final-ratio 0.1`:
`c0` (control) lr 2e-4, 20 epochs, prev 4; `v1` lr 1e-4; `v2` prev 2 with epochs = round(20 * ceil(rows_prev4/16384) / ceil(rows_prev2/16384)) so the number of optimizer steps equals c0's (recorded in `gens.<k>.recipe_audit`); `v3` lam 0.1.
p16-init control candidates (`''` lam .25 and `f` lam 0) only for `k % 4 == 0 and k >= 16`. If no champion checkpoint exists, Gen >= 12 falls back to the legacy p16 recipes (logged `FALLBACK`).
Names `h512-a<k>c0|v1|v2|v3`. The next generation's teacher is the champion at generation start (`new_gen`). A candidate replaces the champion only after the unchanged gates (export/Q3, fixed-node SPRT H1, STC 3+0.03 H1 or provisional rule, long-confirm guard).

**`prev` (data pool)**: `pool(prev)` = this generation's pack + the packs of up to `prev` most recent earlier generations (>= 5) whose `manifest.json` exists. Training rows come from all pool packs, validation rows only from this generation's pack. Legacy variants use `VARIANTS[v]['prev']` (one pool per generation, directory `pack-auto-<k>-train`); Gen >= 12 recipes carry their own `prev`, and a recipe whose `prev` differs from the variant's builds `pack-auto-<k>-train-p<prev>` (hard links, no copies).

**Reject accounting (Gen >= 12)**: `reject()` no longer increments per candidate (four candidates would add 4). `close_gen` adds exactly **one** reject for a generation without promotion in which at least one candidate was a sporting rejection (H0 / inconclusive); technical failures count nothing; a generation with a promotion counts nothing (the promotion already reset the counter). Consequences: the SPSA trigger (`rejects >= 2`) now needs two failed generations; variant escalation (`rejects % 4`, only selfplay games/nodes now - epochs/lr/prev come from the recipes) advances once per failed generation; the review guard (`k >= 10`, previous teacher == champion) is unchanged.

**Race-free `take_lock`**: the OS byte lock on `<lock>.mutex` is held for the whole process lifetime (released by the OS on any death) and is the only arbiter; only its holder creates/renames the lock directory (the old `mkdir` + stale `rename` could rename a *fresh live* lock away under a three-way race). `pid.txt` stays for readers (scheduler). A legacy holder without the mutex is detected by a live pid (+ command line when `expect` is given, so a reused pid is treated as stale).

**Orphan reaping**: each child record stores a signature (up to 3 path/script arguments of its command line). On restart the recorded child is killed only if the process with that pid exists **and** its command line (CIM) contains every signature token. Legacy records without signature, unreadable command lines and mismatches are **not** killed (logged, `state.json orphan_unverified`).
