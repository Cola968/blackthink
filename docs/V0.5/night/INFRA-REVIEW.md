# INFRA-REVIEW: automatic resume 2026-12-18 09:00 (written 2026-12-17 night, quiet task, read-only on gen2-run/auto)

## 1. 09:00 sequence (dry harness: scheduler.phase() imported, control files only read)
- phase(): 08:59 quiet, 09:00 compute, 22:29 compute, 22:30 quiet. OWNER_QUIET = "until 2026-12-18 09:00" parses to exactly 09:00.
- Scheduler loop (60 s) at 09:00..09:01: unlinks OWNER_QUIET; compute branch removes HARD_LOCK/NIGHT (absent/any content), keeps PAUSE because it starts with "HOLD:" (not "quiet phase; set by scheduler"); writes config.json (workers 8, conc 8); starts orchestrator if orch.lock pid dead (it is dead now: state.json orch_pid 248704 stale, state.paused=True stale); starts watchdog only if watchdog.lock pid dead (a watchdog is alive); would spawn codex_window.py once per day, but marker auto/codex_window_spawned_20261218 already exists (written 2026-12-17 22:41) -> NOT spawned.
- New orchestrator: main() -> side_stages() -> gate() immediately -> parks on PAUSE (HOLD). Nothing heavy before the gate (verified lines 140-160 / startup).
- Control chain (n6_gen9_control.py, pids 52236/100820, waiting) sees OWNER_QUIET gone within 30 s and starts relabel/trainings/SPRTs. Personality benchmark (174312/52528) waits for "control finished" in ctl9/ctl.log (file does not exist yet -> it waits correctly).
- Current state: no orchestrator process, no child, no selfplay. ALLOW_GEN_10 absent.

## 2. Actor table (grep of *.py/*.ps1/*.pyw in gen2-run, bt-nr/tools, bt-n51/automation)
| Actor | Touches | Could wrongly remove HOLD? | Start Gen10? | 2nd heavy job vs control chain? | Status at 09:00 |
|---|---|---|---|---|---|
| n6_gen2_scheduler.py (gs.pyw, pid 117252/71728) | reads/unlinks OWNER_QUIET, HARD_LOCK, NIGHT; PAUSE only if "quiet phase; set by scheduler"; writes config.json, SCHEDULE.json; spawns orch, watchdog, codex_window.py | No (PROVEN-FROM-CODE, scheduler lines 51-55) | No | Starts orchestrator (parks at gate); codex_window.py spawn blocked by existing marker | OK |
| n6_gen2_auto.py (orchestrator) | gate() reads PAUSE/STOP; review guard WRITES PAUSE "HOLD: ..." if ALLOW_GEN_<k> missing (k>=10); cpu_window.json | No (never unlinks PAUSE) | Review guard blocks gen 10 unless ALLOW_GEN_10 (state gen=10, gens[9].teacher==champion -> guard fires). BUT side_stages() (external() calibration SPRTs, spsa()) runs BEFORE the guard and only needs PAUSE absent | YES if PAUSE disappears: external() 14-conc SPRTs, SPSA, training would compete with the control chain | FIXED by ctl_lock (section 4) once ctl9/RUNNING exists |
| n6_gen2_watchdog.py (pid 135668/248836) | reads PAUSE/STOP/state; kills+respawns orchestrator when dead, stale heartbeat >5 min, or machine idle (CPU<8%, GPU<5%) 5 min | No | Indirect: respawns orchestrator only if PAUSE absent and state.paused False | Only if PAUSE absent. NOTE state.json has stale paused=True: watchdog ignores everything while paused=True (HYPOTHESIS: if HOLD is removed later while no orchestrator runs, watchdog will not restart until scheduler does) | OK |
| n6_gen9_control.py | OWNER_QUIET read; ctl9/*, R/h512-ctl-*, uses CPU 14 workers + GPU | No | No | It IS the heavy job; no mutual exclusion existed before | NOW creates ctl9/RUNNING |
| n6_personality_benchmark.py | reads OWNER_QUIET + ctl9/ctl.log | No | No | Starts after "control finished" only | OK |
| n6_cross2x2.py | refuses if OWNER_QUIET (optional --control-dir) | No | No | Only if run manually | OK |
| gen9_launch_stop.py / gen9_stop_2226.py (bt-nr/tools + gen2-run copies) | one-shot; launch_stop UNCONDITIONALLY unlinked PAUSE/NIGHT/OWNER_QUIET at its start; stop_2226 WRITES OWNER_QUIET/PAUSE/NIGHT | Yes (launch_stop, if re-run) | Would release orchestrator | Yes | Not running now. bt-nr copy patched (HOLD guard); gen2-run copy unpatched (outside scope) |
| gen2-run/codex_window.py (spawned by scheduler once/day) | overwrites PAUSE with "codex window" (destroys HOLD text), later unlinks PAUSE | Only if it passes its own start check: HOLD check exists at start only; it then waits for gens[6] a6 train 'done' (true in state) -> would overwrite then delete PAUSE | Releases orchestrator | Yes | NOT spawned thanks to marker 20261218. Keep marker! |
| gen2-run/codex_window2.py, codex_window3.py | write PAUSE "codex window"/"OWNER_QUIET hold..." and unlink PAUSE, no HOLD check | Yes if started | Yes | Yes | Not spawned by anything found (grep); do not start |
| gen2-run/swap.py, swap2.py | write PAUSE "swap", unlink PAUSE unconditionally, kill orchestrator, respawn | Yes if run | Yes | Yes | Manual only; do not run during the HOLD |
| analysis/scan_chain.py (+ a8f_scan.py) | reads cpu_window.json owner; single-core scans until 21:50 | No | No | 1 core scans if started | Not running |
| bt-n51/automation n6_status_push.py, lichess_gate.py | no access to PAUSE/NIGHT/OWNER_QUIET/cpu_window (lichess_gate only a text "AUTO-PAUSE"); n6_status_push (pid 26796) git-pushes docs | No | No | No | OK |
| patch3.py | historical patch text only | - | - | - | - |
Other writers of cpu_window.json: orchestrator window() (free/claude) and codex_window*.py; cpu_window.json is now owner=free.

## 3. Data integrity (hashes computed once, single thread)
- champions/h512-a8f.bnn sha256 = 5816a012...9c9a47 == champions/champion.json == state.json champion.sha256. MATCH.
- pack-auto-9-train/manifest.json: p0-train 3,145,834 rows / 6d490548..., p0-validation 339,406 / be96eadf..., p1-train 11,460,061 / 10b17316...; file sizes/32 equal rows and sha256 of all three files MATCH. (control script N=3145834 matches.)
- pack-auto-9-train holds only manifest + 3 btd files, no partials. pack-auto-8-train (manifest + 5 files) exists. Directories named *.old-*: only h512-a6.old-1797458105/-1797458273/-1797494439 (run dirs; no tool globs them by name; orchestrator aside() only creates them). No .tmp/partial dirs.
- ctl9 inputs present: h512-p16/best.pt, champions/h512-a8f-best.pt, pack-auto-9-train, pack-auto-8-train, rc-package1 blackthink.exe, sprt.py, balanced_8ply.txt, n6_budget_relabel.py, nnue_train.py/export. ctl9/ctl.log does not exist yet (nothing relabelled so far), so `relabel` dir/.old rename path is not hit.
- Not verified: contents of pack-auto-8-train hashes, h512-p16/best.pt hash (no registry).

## 4. Changes made (bt-nr/tools, all py_compile OK; no git writes)
- NEW n6_ctl_guard.py: hold_active(), safe_unlink_pause() (refuses on HOLD), ctl_running(), acquire_ctl()/release_ctl(); every missing/garbled file means "free".
- n6_gen2_auto.py gate() (lines ~244-249): after the PAUSE loop, while ctl9/RUNNING holds a live pid -> state paused=True, sleep 30 s (PAUSE honoured too). gate() precedes every selfplay/train/SPSA/external/SPRT stage, so no orchestrator GPU/CPU job starts while the control chain lives. Stale pid / missing file / import failure = no block. Takes effect when the orchestrator is (re)started (it is spawned fresh at 09:00; the scheduler and watchdog already loaded old code and are unaffected).
- n6_gen9_control.py (line 13): creates ctl9/RUNNING (own pid) at start (also during its OWNER_QUIET wait), atexit removes it (runs on normal exit/exception; kill leaves a stale pid that is ignored).
- gen9_launch_stop.py (lines 14-16): refuses to remove a HOLD PAUSE.
- NOT changed (out of scope / loaded in memory): scheduler (could skip codex_window spawn on HOLD), gen2-run/codex_window*.py, swap*.py.

## 5. Findings
PROVEN-FROM-CODE: scheduler cannot remove HOLD; orchestrator never unlinks PAUSE; review guard blocks Gen10 without ALLOW_GEN_10; codex_window marker prevents tomorrow's spawn; side_stages external/SPSA ran before the review guard (needed the ctl lock); watchdog never acts while PAUSE exists.
HYPOTHESIS: the already running control process (old code in memory) does NOT create RUNNING until restarted; stale state.paused=True can delay watchdog restart; two python.exe per process listing are venv launcher + child (taskkill /T handles it).

## 6. 09:00 checklist (lead)
1. Before 09:00: the running ctl chain (pids 52236 venv launcher / 100820 child) uses OLD code. Either restart it (new code creates RUNNING) or write the real child pid into gen2-run/ctl9/RUNNING (e.g. 100820). Without it the ctl lock is inactive.
2. Keep auto/codex_window_spawned_20261218 and PAUSE (HOLD) in place; do not run swap*.py/codex_window2/3.py/gen9_launch_stop.py (gen2-run copy).
3. ~09:01: OWNER_QUIET and NIGHT gone, PAUSE (HOLD) still there; orch log "orchestrator start"; state.paused True; ctl9/ctl.log "relabel 2500 vs 10000".
4. Check only one CPU/GPU heavy tree (ctl chain) with Get-CimInstance; no auto-sp-10 / external SPRT.
5. After "control finished": benchmark starts; later remove HOLD manually and create ALLOW_GEN_10 only on owner decision.
