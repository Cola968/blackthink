"""Persistent local day/night scheduler for the Gen-2 campaign (quarantine only; never main/release/Lichess).
Compute phase 09:00-22:00 local time (CET), quiet phase 22:00-09:00 (no CPU/GPU work at all).
Owner pre-authorisation: the compute campaign may start automatically on/after 2026-12-17 09:00 (HARD_LOCK from the night of 2026-12-16 is lifted only then).
Independent of any chat session: run detached (and via a per-user Scheduled Task that relaunches it); singleton by atomic directory lock.
Usage: n6_gen2_scheduler.py --root <gen2-run> --w <work> [--dry-run] [--now 'YYYY-MM-DD HH:MM'] [--once]"""
import argparse, datetime as dt, json, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n6_gen2_auto import take_lock, release_lock, pid_alive, spawn_detached
import n6_night_quiet as nqm   # quiet-night profile (owner order 2026-12-19; only inside auto/night_quiet.json validity)

START_DAY = dt.datetime(2026, 12, 17, 9, 0)   # earliest automatic start (owner release for the first compute phase)
DAY_START, DAY_END = dt.time(9, 0), dt.time(22, 30)
GRACE_KILL_MIN = 45                           # after 22:00: orchestrator may finish its current stage; then own children are stopped (stages resume)


def phase(now):
    import n7_away   # owner 2026-12-22: night restrictions lifted only inside auto/AWAY_24H (expires by itself)
    if n7_away.active(now): return 'compute'
    return 'compute' if (now >= START_DAY and DAY_START <= now.time() < DAY_END) else 'quiet'


def _day_workers(A):
    """Owner overlap order 2026-12-20: while an experimental n7* GPU job holds a gpu_train lease, selfplay gets 8 workers (policy cap 8 CPU units with GPU); otherwise 12."""
    try:
        import glob, json as _j, os
        for f in glob.glob(str(A.parent / 'leases' / 'gpu_train.*.json')):
            d = _j.load(open(f)); 
            if str(d.get('owner', '')).startswith('n7'):
                import ctypes; h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(d['pid']))
                if h: ctypes.windll.kernel32.CloseHandle(h); return 8
    except Exception: pass
    return 12


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True)
    ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--now'); ap.add_argument('--once', action='store_true'); a = ap.parse_args()
    R = Path(a.root); A = R / 'auto'; W = Path(a.w); py = str(W / 'pytorch-v05-cu132/Scripts/python.exe')
    log = A / 'scheduler.log'
    def L(m): log.open('a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')
    lock = A / ('scheduler.dry.lock' if a.dry_run else 'scheduler.lock')
    if not take_lock(lock): print('scheduler already running'); return
    import atexit; atexit.register(lambda: release_lock(lock))
    L(f'scheduler start pid {os.getpid()} dry={a.dry_run}')
    quiet_since = None
    while True:
        now = dt.datetime.strptime(a.now, '%Y-%m-%d %H:%M') if a.now else dt.datetime.now()
        ph = phase(now); act = []
        oq = A / 'OWNER_QUIET'
        if oq.exists():
            try: until = dt.datetime.strptime(oq.read_text(encoding='utf-8', errors='ignore').split('until', 1)[1].strip()[:16], '%Y-%m-%d %H:%M')
            except Exception: until = None
            if until is not None and now >= until and not a.dry_run: oq.unlink(); L(f'OWNER_QUIET expired ({until}) -> normal schedule')
        if oq.exists() and (A / 'OWNER_QUIET').exists(): ph = 'quiet'
        qcfg = nqm.load_cfg(A); qgrace = GRACE_KILL_MIN
        import n7_dayext
        if n7_dayext.active(now) and not oq.exists(): ph = 'compute'; qcfg = None   # owner 2026-12-23: full day operation until 23:59
        if not oq.exists() and qcfg is not None:
            if nqm.profile_active(now, qcfg) or (A / 'NIGHT_QUIET').exists(): ph = 'nightquiet'   # NIGHT_QUIET also exists during the owner's listening test (governor --force-until)
            elif nqm.in_night(now, qcfg): ph = 'quiet'; qgrace = 5   # fallback during the night: back to the old quiet phase immediately (grace 5 min)
        sched = {'phase': ph, 'updated': now.strftime('%Y-%m-%d %H:%M:%S'), 'compute_window': '09:00-22:00 local', 'first_start': str(START_DAY), 'note': 'Codex/Claude: run CPU/GPU compute only while phase == compute and auto/PAUSE + auto/HARD_LOCK do not exist'}
        if ph == 'nightquiet':
            quiet_since = None
            for f in ('PAUSE', 'NIGHT'):  # only the scheduler's own quiet-phase files are removed
                if not (A / f).exists(): continue
                try: own = (A / f).read_text(encoding='utf-8', errors='ignore').startswith('quiet phase; set by scheduler')
                except OSError: own = False
                if own: act.append(f'remove {f}'); (not a.dry_run) and (A / f).unlink()
            if not a.dry_run: (A / 'config.json').write_text(json.dumps({'workers': qcfg['workers'], 'conc': qcfg['conc'], 'games': 200000, 'note': 'quiet night profile (set by scheduler)'}))
            try: o = int((A / 'orch.lock' / 'pid.txt').read_text()); oa = pid_alive(o)
            except Exception: oa = False
            if not oa and not (A / 'PAUSE').exists():
                act.append('start orchestrator'); not a.dry_run and spawn_detached(py, ['-u', str(W / 'bt-nr/tools/n6_gen2_auto.py'), '--root', str(R), '--w', str(W)], str(A / 'orch'))
            try: w = int((A / 'watchdog.lock' / 'pid.txt').read_text()); wa = pid_alive(w)
            except Exception: wa = False
            if not wa and not (A / 'PAUSE').exists(): act.append('start watchdog'); not a.dry_run and spawn_detached(py, ['-u', str(W / 'bt-nr/tools/n6_gen2_watchdog.py'), '--root', str(R), '--w', str(W)], str(A / 'watchdog'))
        elif ph == 'compute':
            quiet_since = None
            for f in ('HARD_LOCK', 'PAUSE', 'NIGHT'):
                if not (A / f).exists(): continue
                if f == 'PAUSE':  # only the scheduler's own quiet-phase PAUSE may be removed; PAUSE files of Codex/Claude windows belong to their owner (single owner source: cpu_window.json)
                    try: own = (A / f).read_text(encoding='utf-8', errors='ignore').startswith('quiet phase; set by scheduler')
                    except OSError: own = False
                    if not own: continue
                act.append(f'remove {f}'); (not a.dry_run) and (A / f).unlink()
            cfg = A / 'config.json'
            if not a.dry_run: cfg.write_text(json.dumps({'workers': _day_workers(A), 'conc': 8, 'games': 200000, 'note': 'day compute phase (set by scheduler); 12 workers = 94 % of the 16-worker selfplay throughput (overlap study A 2026-12-19)'}))
            try: o = int((A / 'orch.lock' / 'pid.txt').read_text()); oa = pid_alive(o)
            except Exception: oa = False
            if not oa:
                act.append('start orchestrator'); not a.dry_run and spawn_detached(py, ['-u', str(W / 'bt-nr/tools/n6_gen2_auto.py'), '--root', str(R), '--w', str(W)], str(A / 'orch'))
            try: w = int((A / 'watchdog.lock' / 'pid.txt').read_text()); wa = pid_alive(w)
            except Exception: wa = False
            mk = A / f'codex_window_spawned_{now:%Y%m%d}'
            if not mk.exists() and not a.dry_run and (R / 'codex_window.py').exists():  # one bounded Codex window per compute day (A5 confirmation), opens after candidate-A training
                spawn_detached(py, ['-u', str(R / 'codex_window.py')], str(R / 'codex_window')); mk.write_text('spawned'); act.append('spawn codex_window.py (once per day)')
            if not wa: act.append('start watchdog'); not a.dry_run and spawn_detached(py, ['-u', str(W / 'bt-nr/tools/n6_gen2_watchdog.py'), '--root', str(R), '--w', str(W)], str(A / 'watchdog'))
        else:
            if not (A / 'NIGHT').exists() and not a.dry_run: (A / 'NIGHT').write_text('quiet phase; set by scheduler')
            if not (A / 'PAUSE').exists() and not a.dry_run: (A / 'PAUSE').write_text('quiet phase; set by scheduler'); act.append('set PAUSE')
            quiet_since = quiet_since or now
            try: s = json.loads((A / 'state.json').read_text()); ch = s.get('child')
            except Exception: ch = None
            if ch and (now - quiet_since).total_seconds() > qgrace * 60 and pid_alive(ch['pid']):
                act.append(f'stop own child {ch["stage"]} (grace over; stages are resumable)'); not a.dry_run and subprocess.run(['taskkill', '/T', '/F', '/PID', str(ch['pid'])], stdin=subprocess.DEVNULL, capture_output=True)
            if (now - quiet_since).total_seconds() > (qgrace + 5) * 60 and not ch:
                for f in ('watchdog', 'orch'):  # nothing may restart anything during the quiet phase
                    try:
                        pid = int((A / f'{f}.lock' / 'pid.txt').read_text())
                        if pid_alive(pid): act.append(f'stop {f}'); not a.dry_run and subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], stdin=subprocess.DEVNULL, capture_output=True)
                    except Exception: pass
        # owner 2026-12-22: resume after a restart of the PC without any system change (this scheduler is relaunched by its existing task).
        # GPU work still needs the required power limit, which a reboot resets; the runners have their own single-instance locks.
        if not a.dry_run:
            def alive_of(f):
                try: return pid_alive(int(f.read_text()))
                except Exception: return False
            keep = [('n7_night_monitor.py', R / 'n7/night-monitor/watchdog.pid', not (R / 'n7/night-monitor/STOP').exists() and not n7_dayext.active(now), ['watchdog']),   # replaces the old night keeper
                    ('n7_h768v2.py', R / 'n7/h768v2/h768v2.pid', now >= dt.datetime(2026, 12, 23, 9, 0) and dt.time(9, 0) <= now.time() < dt.time(20, 0)
                     and not (R / 'n7/h768v2/TRAINED').exists() and not (R / 'n7/h768v2/GATE_FAILED').exists(), [])]
            for script, pidfile, wanted, extra in keep:
                if wanted and not alive_of(pidfile): act.append('start ' + script); spawn_detached(py, ['-u', str(W / 'bt-nr/tools' / script)] + extra, str(R / ('boot_' + script[:-3])))
        import n7_away
        if n7_away.active(now) and not a.dry_run and not (R / 'autopilot/EXIT').exists():   # away window: keep the local supervisor alive (it has its own single-instance lock)
            try: ap_alive = pid_alive(int((R / 'autopilot/autopilot.pid').read_text()))
            except Exception: ap_alive = False
            if not ap_alive: act.append('start autopilot'); spawn_detached(py, ['-u', str(W / 'bt-nr/tools/n7_autopilot.py')], str(R / 'autopilot_boot'))
        if not a.dry_run: (A / 'SCHEDULE.json').write_text(json.dumps(sched, indent=1))
        if act or a.once: L(f'{now:%Y-%m-%d %H:%M} phase={ph} actions={act}')
        if a.once: print(ph, act); return
        time.sleep(60)

if __name__ == '__main__': main()
