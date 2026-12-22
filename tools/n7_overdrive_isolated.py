#!/usr/bin/env python3
"""Owner 2026-12-22: isolated search comparison with the IDENTICAL net (Mirror AVG3) on both sides.
candidate = build-OD (advanced search, FastCheck, PGO), baseline = build-MD (0.6.0 search + A3 loader, FastCheck, PGO).
Queued behind the planned work: fixed 25k after the planned OVERDRIVE TC test; TC 10+0.1 after Gen16, day window only."""
import datetime as dt, json, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; F = R / 'fastcheck'; O = N / 'overdrive-isolated'; O.mkdir(exist_ok=True)
sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NET = str(N / 'h512-n7a-g14m-avg3.bnn')
def L(m): open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def has(p, s): return p.exists() and s in p.read_text(encoding='utf-8', errors='replace')
OPTS = json.loads((N / 'overdrive/candidate-options.json').read_text())['options']   # same options as the planned OVERDRIVE comparison
OP = (N / 'openings-od-final-2000.txt').read_text().split('\n')
(O / 'fixed.txt').write_text('\n'.join(OP[1400:2000]) + '\n'); (O / 'tc.txt').write_text('\n'.join(OP[1000:1400]) + '\n')   # tc = same openings as the planned OVERDRIVE TC test
def run(name, extra, openings, pairs, conc):
    c = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', str(F / 'build-OD/blackthink.exe'), '--baseline', str(F / 'build-MD/blackthink.exe'),
         '--cand-opt', f'EvalFile={NET}', '--cand-opt', 'Hash=64', '--base-opt', f'EvalFile={NET}', '--base-opt', 'Hash=64']
    for o in OPTS: c += ['--cand-opt', o]
    c += extra + ['--concurrency', str(conc), '--max-pairs', str(pairs), '--min-pairs', str(pairs), '--no-sprt-stop', '--elo0', '0', '--elo1', '10', '--openings', str(openings),
                  '--pgn', str(O / f'{name}.pgn'), '--state', str(O / f'{name}.state.jsonl')]
    L(f'start {name} options={OPTS}')
    with open(O / f'{name}.log', 'a') as f: rc = subprocess.run(c, stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=0x4000 | 0x08000000).returncode
    L(f'done {name} rc={rc}')
while not has(N / 'overdrive/overdrive-vs-ref-tc10p0.1.log', 'final:'): time.sleep(120)
with Lease(R, 'cpu_fixed', units=12, owner='claude-od-isolated-fixed', note='OD vs MD, same net, fixed 25k, 600 pairs', max_hold=3600, timeout=72 * 3600):
    run('od-vs-md-fixed25k', ['--nodes', '25000'], O / 'fixed.txt', 600, 12)
while True:
    t = dt.datetime.now().time()
    if has(R / 'auto/auto.log', ' gen 17') and dt.time(9, 0) <= t < dt.time(20, 30): break
    time.sleep(300)
with Lease(R, 'cpu_tc', owner='claude-od-isolated-tc', note='OD vs MD, same net, TC 10+0.1, 400 pairs (exclusive)', max_hold=2 * 3600, timeout=72 * 3600):
    run('od-vs-md-tc10p0.1', ['--tc', '10+0.1'], O / 'tc.txt', 400, 8)
