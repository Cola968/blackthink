#!/usr/bin/env python3
"""Night quick calibration (owner release 2026-12-19 ~23:25): Blackthink (frozen package exe af5fc64c + A11W, copied to calib-night500/) vs 5 independent reference engines, 100 games each (50 paired openings, both colours),
10+0.1, concurrency 2 for the whole night (never raised), Threads=1, Hash=64, one exclusive cpu_tc lease, night CPU mask (CPUs 4-9), CPU guard 40 %, hard stop 08:40, snapshots every 20 min,
resumable (state/pgn per engine). PRELIMINARY ESTIMATE ONLY. Usage: n6_night_calib500.py [--report]"""
import argparse, csv, hashlib, json, math, os, re, shutil, subprocess, sys, threading, time, datetime as dt
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; D = R / 'calib-night500'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
EXE_DIR = W / 'ext-engines' / 'llm-repos' / 'chess-engine-benchmark' / 'chess-engine-benchmark-main' / 'resources' / 'engines'
REFS = [('stash-33', EXE_DIR / 'stash-33.0-windows-x86_64-bmi2.exe'), ('stash-37', EXE_DIR / 'stash-37.0-windows-x86_64-bmi2.exe'), ('stash-30', EXE_DIR / 'stash-30.0-windows-x86_64-bmi2.exe'),
        ('stash-25', EXE_DIR / 'stash-25.0-windows-x86_64-bmi2.exe'), ('koivisto-8.0', EXE_DIR / 'Koivisto_8.0-x64-windows-avx2.exe')]
PAIRS = 50; DEADLINE = dt.time(8, 40); OPEN = str(W / 'blackthink-n4-rapid-iteration' / 'tools' / 'openings' / 'balanced_8ply.txt')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def analyse(state):
    pts = []; fc = fb = 0; w = d = l = 0
    for line in Path(state).read_text().splitlines() if Path(state).exists() else []:
        j = json.loads(line); gp = j['game_points']; pts.append(sum(gp) / 2.0)   # pair score of the candidate in [0,1]
        for g in gp: w += g == 1; d += g == 0.5; l += g == 0
        fc += sum(1 for x in j.get('forfeits', []) if x and x[0] == 'candidate') if j.get('forfeits') else 0
    n = len(pts)
    if n == 0: return {'pairs': 0}
    m = sum(pts) / n; var = sum((x - m) ** 2 for x in pts) / max(1, n - 1); se = math.sqrt(var / n)
    el = lambda s: 400 * math.log10(max(1e-6, s) / max(1e-6, 1 - s)); s0 = min(0.999, max(0.001, m))
    return {'pairs': n, 'games': 2 * n, 'W': w, 'D': d, 'L': l, 'score': round(m, 4), 'elo': round(el(s0), 1), 'lo': round(el(max(0.001, m - 1.96 * se)), 1), 'hi': round(el(min(0.999, m + 1.96 * se)), 1), 'forfeit_events_raw': fc}
def write_snapshot(tag):
    s = {name: analyse(D / f'{name}.state.jsonl') for name, _ in REFS}; s['time'] = time.strftime('%F %T'); (D / f'snapshot-{tag}.json').write_text(json.dumps(s, indent=1)); (D / 'snapshot-latest.json').write_text(json.dumps(s, indent=1)); return s
def main():
    from n6_leases import Lease; import n6_night_quiet as nq
    D.mkdir(exist_ok=True); bt = D / 'blackthink.exe'
    if not bt.exists():
        shutil.copyfile(R / 'release-test' / 'pkg-a11w' / 'blackthink.exe', bt); shutil.copyfile(R / 'release-test' / 'pkg-a11w' / 'blackthink.bnn', D / 'blackthink.bnn')
    meta = {'blackthink_exe': sha(bt), 'blackthink_net': sha(D / 'blackthink.bnn'), 'id_name_of_exe': 'Blackthink 0.4 (pre-rename build af5fc64c; same search/net as 0.6.0)', 'tc': '10+0.1', 'concurrency': 2, 'threads': 1, 'hash_mb': 64, 'pairs_per_engine': PAIRS,
            'engines': {n: {'path': str(p), 'sha256': sha(p)} for n, p in REFS}}
    (D / 'engines.json').write_text(json.dumps(meta, indent=1))
    now = dt.datetime.now(); end = dt.datetime.combine(now.date() if now.time() < DEADLINE else now.date() + dt.timedelta(days=1), DEADLINE)
    cm = nq.CpuMeter(); stop = {'why': None}; cur = {'p': None}; cpu_hist = []
    def log(m): (D / 'driver.log').open('a').write(time.strftime('%F %T ') + m + '\n')
    def killproc():
        p = cur['p']
        if p and p.poll() is None: subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
    def monitor():
        last_snap = time.time(); f = open(D / 'hw.csv', 'a'); wr = csv.writer(f)
        if f.tell() == 0: wr.writerow(['time', 'cpu_pct', 'gpu_temp', 'gpu_w', 'gpu_fan', 'gpu_util'])
        while not stop['why']:
            c = cm.pct(); cpu_hist.append(c); g = [x.strip() for x in subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,power.draw,fan.speed,utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout.strip().split(',')]
            wr.writerow([time.strftime('%H:%M:%S'), round(c, 1), *g]); f.flush()
            p = cur['p']
            if p and p.poll() is None:
                try:
                    for pid in nq.descendants(p.pid) + [p.pid]: nq.set_affinity(pid, 0x3F0)
                except Exception: pass
            if len(cpu_hist) >= 24 and sum(cpu_hist[-24:]) / 24 > 40: stop['why'] = 'CPU average over 2 min above 40 %'
            try:
                nqj = json.loads((R / 'auto' / 'night_quiet.json').read_text(encoding='utf-8-sig'))
                if nqj.get('fallback'): stop['why'] = 'night profile fallback flag'
            except Exception: pass
            if dt.datetime.now() >= end: stop['why'] = 'deadline 08:40'
            if g and g[2].replace('.', '').isdigit() and float(g[2]) > 45: stop['why'] = 'GPU fan above 45 %'
            if time.time() - last_snap >= 1200: write_snapshot(time.strftime('%H%M')); last_snap = time.time(); log('snapshot saved')
            if stop['why']: killproc(); log('STOP: ' + stop['why'])
            time.sleep(5)
    threading.Thread(target=monitor, daemon=True).start()
    with Lease(R, 'cpu_tc', owner='night_calib500', note='night quick calibration 500 games (owner released)', max_hold=11 * 3600, timeout=3600):
        log('start; lease held; deadline ' + str(end))
        for name, exe in REFS:
            if stop['why']: break
            st = D / f'{name}.state.jsonl'
            if analyse(st).get('pairs', 0) >= PAIRS: continue
            cmd = [str(W / 'pytorch-v05-cu132' / 'Scripts' / 'python.exe'), '-u', str(W / 'bt-nr' / 'tools' / 'sprt.py'), '--candidate', str(bt), '--baseline', str(exe), '--tc', '10+0.1', '--concurrency', '2', '--max-pairs', str(PAIRS), '--no-sprt-stop',
                   '--openings', OPEN, '--pgn', str(D / f'{name}.pgn'), '--state', str(st), '--cand-opt', 'Hash=64', '--cand-opt', 'Threads=1', '--base-opt', 'Hash=64', '--base-opt', 'Threads=1']
            log('engine ' + name + ' start'); cur['p'] = subprocess.Popen(cmd, cwd=str(W / 'bt-nr'), stdout=open(D / f'{name}.log', 'a'), stderr=subprocess.STDOUT, creationflags=0x08000000 | 0x4000)
            while cur['p'].poll() is None and not stop['why']: time.sleep(3)
            killproc(); write_snapshot('after-' + name); log('engine ' + name + ' end ' + json.dumps(analyse(st)))
        log('finished: ' + (stop['why'] or 'all engines complete'))
    stop['why'] = stop['why'] or 'done'; write_snapshot('final'); (D / 'DONE.txt').write_text(time.strftime('%F %T') + ' ' + stop['why'])
if __name__ == '__main__': main()
