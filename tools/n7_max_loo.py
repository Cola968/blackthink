#!/usr/bin/env python3
"""MAX-A2 leave-one-out (owner 2026-12-22: after a clear win, ablate). Same binary (build-OD) and net on both sides, fixed 25k, 600 pairs per arm:
candidate = A2 without one option, baseline = full A2. A negative result means the removed option contributes. Screen only, no strength claim;
single-arm intervals are wide and the arms are not additive. Lease cpu_fixed 12, deliberately not owner 'match-': no throughput monitor here, so it never runs beside a training."""
import re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_max_run as m
from n6_leases import Lease
O = m.N / 'overdrive-max-loo'; O.mkdir(exist_ok=True)
ARMS = ['IIR', 'TTEval', 'Razor', 'LmrAdapt', 'LmrHist', 'HistPrune', 'FutLmr']
def L(x): open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + x + '\n')
op = (m.N / 'openings-od-arms-3500.txt').read_text().split('\n'); (O / 'openings.txt').write_text('\n'.join(op[600:1200]) + '\n')
for arm in ARMS:
    if (O / f'{arm}.log').exists() and 'final:' in (O / f'{arm}.log').read_text(errors='replace'): continue
    cand = [o for o in m.A2 if o.split('=')[0] != arm]; assert len(cand) == len(m.A2) - 1
    c = [m.PY, '-u', str(m.W / 'bt-nr/tools/sprt.py'), '--candidate', m.CAND, '--baseline', m.CAND]
    for side, opts in (('--cand-opt', cand), ('--base-opt', m.A2)):
        for o in [f'EvalFile={m.NET}', 'Hash=64'] + opts: c += [side, o]
    c += ['--nodes', '25000', '--concurrency', '12', '--max-pairs', '600', '--min-pairs', '600', '--no-sprt-stop', '--elo0', '0', '--elo1', '10',
          '--openings', str(O / 'openings.txt'), '--pgn', str(O / f'{arm}.pgn'), '--state', str(O / f'{arm}.state.jsonl')]
    with Lease(m.R, 'cpu_fixed', units=12, owner='claude-max-loo', note=f'MAX-A2 without {arm}, fixed 25k', max_hold=3600, timeout=24 * 3600):
        L(f'start without {arm}')
        with open(O / f'{arm}.log', 'a') as f: subprocess.run(c, stdout=f, stderr=subprocess.STDOUT, cwd=str(m.W), creationflags=m.BELOW | m.NOWIN)
    last = [l for l in (O / f'{arm}.log').read_text(errors='replace').splitlines() if l.startswith('final:')]
    L(f'without {arm}: {last[-1] if last else "NO RESULT"}')
L('done')
