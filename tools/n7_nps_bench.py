#!/usr/bin/env python3
"""Exclusive NPS benchmark A/B/C/D (0.6.0 source, Gen13 c0) and MA/MB/MC/MD (mirror source, N7-A seed 1): FastCheck (B/MB), PGO (C/MC), both (D/MD).
Benchmark positions: 20 per phase (opening/middlegame/endgame) from the diagnostic audit set, DISJOINT from the PGO profile roots (synthetic seed 777). 1 thread, Hash 64, go nodes 400000, 5 repetitions, variant order rotated each repetition,
process affinity pinned to one core. Reports median, min, worst per variant/phase and paired ratios vs baseline. Runs under an exclusive cpu_tc lease only; starts at 2026-12-21 09:20 unless START_NOW exists."""
import json, os, random, statistics as st, subprocess, sys, time, datetime
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; F = R / 'fastcheck'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
OUT = F / 'nps'; OUT.mkdir(exist_ok=True)
while not (OUT / 'START_NOW').exists() and datetime.datetime.now() < datetime.datetime(2026, 12, 21, 9, 20): time.sleep(60)
rows = [json.loads(l) for l in open(R / 'pkg-chatgpt/Blackthink-ChatGPT-Research/reference-positions/audit-positions-50k.jsonl', encoding='utf-8')]
random.seed(4242); pos = {ph: [r['fen'] for r in random.sample([r for r in rows if r['phase'] == ph and not r['already_lost'] and not r['already_won']], 20)] for ph in ('opening', 'middlegame', 'endgame')}
SETS = {'gen13': (str(R / 'champions/h512-a13c0.bnn'), {'A': 'build-A', 'B': 'build-B', 'C': 'build-C', 'D': 'build-D'}), 'n7a': (str(R / 'n7/h512-n7a-g13.bnn'), {'MA': 'build-MA', 'MB': 'build-MB', 'MC': 'build-MC', 'MD': 'build-MD'})}
def bench(exe, net, fens, nodes=400000):
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    try:
        import ctypes; ctypes.windll.kernel32.SetProcessAffinityMask(int(p._handle), 1 << 2)
    except Exception: pass
    tx = lambda s: (p.stdin.write(s + '\n'), p.stdin.flush())
    tx(f'setoption name EvalFile value {net}'); tx('setoption name Hash value 64'); tx('isready')
    while 'readyok' not in p.stdout.readline(): pass
    tot = 0; t = 0.0
    for fen in fens:
        tx('ucinewgame'); tx('position fen ' + fen); t0 = time.perf_counter(); tx(f'go nodes {nodes}'); n = 0
        while True:
            l = p.stdout.readline()
            if l.startswith('info') and ' nodes ' in l: n = int(l.split(' nodes ')[1].split()[0])
            if l.startswith('bestmove'): break
        t += time.perf_counter() - t0; tot += n
    tx('quit'); p.wait(10); return tot / t
res = {}
with Lease(R, 'cpu_tc', owner='claude-nps', note='NPS benchmark FastCheck/PGO variants (exclusive)', max_hold=3600, timeout=24 * 3600):
    for sname, (net, vs) in SETS.items():
        names = list(vs)
        for rep in range(5):
            order = names[rep % len(names):] + names[:rep % len(names)]
            for v in order:
                exe = str(F / vs[v] / 'blackthink.exe')
                if not Path(exe).exists(): continue
                for ph, fens in pos.items(): res.setdefault(sname, {}).setdefault(v, {}).setdefault(ph, []).append(bench(exe, net, fens))
out = {}
for sname, d in res.items():
    base = list(d)[0]
    for v, ph in d.items():
        for p_, xs in ph.items():
            ratios = [a / b for a, b in zip(xs, d[base][p_])]
            out[f'{sname}/{v}/{p_}'] = {'nps_median': round(st.median(xs)), 'nps_min': round(min(xs)), 'nps_max': round(max(xs)), 'ratio_vs_%s_median' % base: round(st.median(ratios), 4), 'ratio_min': round(min(ratios), 4), 'ratio_max': round(max(ratios), 4), 'reps': len(xs)}
json.dump(out, open(OUT / 'nps-results.json', 'w'), indent=1); print(json.dumps(out)[:2000])
