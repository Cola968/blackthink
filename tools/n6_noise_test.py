#!/usr/bin/env python3
"""5-minute noise test for the external calibration (owner order 2026-12-19 night: explicitly released only for this test).
Blackthink (frozen package exe, A11W autoload) vs Stash 33, 10+0.1, concurrency 2, 1 thread per engine, Hash 64, exclusive cpu_tc lease, affinity = night mask (CPUs 4-9), stops itself after --seconds (default 300) and kills only the process tree it started.
Samples CPU/GPU every 5 s into noise-test.csv. Results of the games are NOT used."""
import argparse, ctypes, csv, json, os, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease; import n6_night_quiet as nq
ap = argparse.ArgumentParser(); ap.add_argument('--seconds', type=int, default=300); a = ap.parse_args()
D = R / 'noise-test-20261219'; D.mkdir(exist_ok=True)
BT = str(R / 'release-test' / 'pkg-a11w' / 'blackthink.exe'); ST = r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\ext-engines\llm-repos\chess-engine-benchmark\chess-engine-benchmark-main\resources\engines\stash-33.0-windows-x86_64-bmi2.exe'
OPEN = str(W / 'blackthink-n4-rapid-iteration' / 'tools' / 'openings' / 'balanced_8ply.txt')
def gpu():
    try: return [x.strip() for x in subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,power.draw,fan.speed,utilization.gpu,clocks.sm', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10).stdout.strip().split(',')]
    except Exception: return ['', '', '', '', '']
cm = nq.CpuMeter()
with Lease(R, 'cpu_tc', owner='noise_test', note='5 min noise test for external calibration (owner released)', max_hold=900, timeout=600):
    cmd = [str(W / 'pytorch-v05-cu132' / 'Scripts' / 'python.exe'), '-u', str(W / 'bt-nr' / 'tools' / 'sprt.py'), '--candidate', BT, '--baseline', ST, '--tc', '10+0.1', '--concurrency', '2', '--max-pairs', '1000', '--no-sprt-stop',
           '--openings', OPEN, '--pgn', str(D / 'noise.pgn'), '--state', str(D / 'noise.state.jsonl'), '--cand-opt', 'Hash=64', '--cand-opt', 'Threads=1', '--base-opt', 'Hash=64', '--base-opt', 'Threads=1']
    p = subprocess.Popen(cmd, cwd=str(W / 'bt-nr'), stdout=open(D / 'noise.log', 'w'), stderr=subprocess.STDOUT, creationflags=0x08000000 | 0x4000)  # no window, below normal
    t0 = time.time(); (D / 'START.txt').write_text(time.strftime('%H:%M:%S')); mask = 0x3F0; rows = []
    with open(D / 'noise-test.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['t_s', 'cpu_pct', 'gpu_temp', 'gpu_w', 'gpu_fan_pct', 'gpu_util', 'sm_mhz', 'engine_procs'])
        while time.time() - t0 < a.seconds:
            try:
                kids = nq.descendants(p.pid)
                for pid in [p.pid] + list(kids): nq.set_affinity(pid, mask)   # night mask on everything this test started
            except Exception: kids = []
            g = gpu(); cpu = round(cm.pct(), 1)
            row = [round(time.time() - t0), cpu, *g, len(kids)]; w.writerow(row); f.flush(); rows.append(row); time.sleep(5)
    subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True); p.wait(30)
    (D / 'END.txt').write_text(time.strftime('%H:%M:%S'))
num = lambda i: [float(r[i]) for r in rows if r[i] not in ('', None)]
s = {'seconds': a.seconds, 'samples': len(rows), 'cpu_mean': round(sum(num(1)) / max(1, len(num(1))), 1) if num(1) else None, 'cpu_max': max(num(1), default=None), 'gpu_temp_max': max(num(2), default=None), 'gpu_w_max': max(num(3), default=None), 'gpu_fan_max': max(num(4), default=None), 'gpu_util_max': max(num(5), default=None)}
json.dump(s, open(D / 'noise-summary.json', 'w'), indent=1); print(s)
