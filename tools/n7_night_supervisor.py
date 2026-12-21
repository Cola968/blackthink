#!/usr/bin/env python3
"""Independent supervisor for n7_night_calib_mirror.py. Single instance (file lock). Restarts the runner at most 3 times after a crash or
a stall (no new finished pair for --stall seconds or no heartbeat for 120 s); kills only the process tree it started itself. Copies the
state files to backup/ every 20 min, stops the run below 15 GB free disk, exits at DONE or 09:10."""
import argparse, datetime as dt, msvcrt, shutil, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); NOWIN = 0x08000000
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=str(W / 'gen2-run/calib-mirror-20261221')); ap.add_argument('--smoke', action='store_true'); ap.add_argument('--stall', type=int, default=900); a = ap.parse_args()
    D = Path(a.out); D.mkdir(exist_ok=True); lk = open(D / 'supervisor.lock', 'a')
    try: lk.seek(0); msvcrt.locking(lk.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError: return 0
    def log(m): (D / 'supervisor.log').open('a').write(time.strftime('%F %T ') + m + '\n')
    (D / 'supervisor.pid').write_text(str(__import__('os').getpid()))
    restarts = 0; p = None; last_bk = 0; seen = -1; t_prog = time.time(); idle = 0.0
    def size(): return sum(f.stat().st_size for f in D.glob('*.state.jsonl'))
    def kill():
        if p and p.poll() is None: subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True, creationflags=NOWIN)
    def start():
        with open(D / 'runner.out', 'a') as f:
            c = [str(W / 'pytorch-v05-cu132/Scripts/python.exe'), '-u', str(W / 'bt-nr/tools/n7_night_calib_mirror.py'), '--out', str(D)] + (['--smoke'] if a.smoke else [])
            return subprocess.Popen(c, stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN | 0x4000)
    log(f'supervisor start'); p = start(); t_start = time.time(); log(f'runner pid {p.pid}')
    poll = 2 if a.smoke else 30
    while True:
        time.sleep(poll)
        if (D / 'DONE').exists() and p.poll() is not None: log(f'done; restarts {restarts}; unplanned idle s {idle:.0f}'); return 0
        now = dt.datetime.now()
        if dt.time(9, 10) <= now.time() < dt.time(12): kill(); log('09:10 hard stop'); return 0
        if shutil.disk_usage(D).free < 15 * 2**30: (D / 'STOP').write_text('disk below 15 GB'); log('disk guard -> STOP')
        s = size()
        if s != seen: seen = s; t_prog = time.time()
        hb = D / 'heartbeat'
        hb_age = time.time() - hb.stat().st_mtime if hb.exists() else 0
        bad = None
        if p.poll() is not None and not (D / 'DONE').exists(): bad = f'runner exited rc {p.returncode}'
        elif p.poll() is None and time.time() - t_prog > a.stall: bad = f'no finished pair for {a.stall} s'
        elif p.poll() is None and time.time() - t_start > 180 and hb_age > 120: bad = 'heartbeat stale'
        if bad:
            log(bad); t_down = time.time(); kill()
            if restarts >= 3: log('restart limit reached; supervisor ends (no loop)'); return 1
            restarts += 1; time.sleep(5 if a.smoke else 60 * restarts); p = start(); t_start = t_prog = time.time(); idle += time.time() - t_down; log(f'restart {restarts}: runner pid {p.pid}')
        if time.time() - last_bk > 1200:
            last_bk = time.time(); (D / 'backup').mkdir(exist_ok=True)
            for f in D.glob('*.state.jsonl'): shutil.copyfile(f, D / 'backup' / f.name)
if __name__ == '__main__':
    sys.exit(main())
