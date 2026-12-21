#!/usr/bin/env python3
"""Morning chain 2026-12-21 (starts only after 09:20): after the exclusive NPS benchmark (n7_nps_bench.py -> fastcheck/nps/nps-results.json) two time-control matches at equal time
with the SAME net (Gen13 c0), Hash 64, 1 thread per engine, balanced_8ply_confirm openings (independent of the PGO profile roots), colour-swapped pairs, 10+0.1, SPRT [0,+5], max 300 pairs, no early stop disabled:
  1) B (FastCheck) vs A (baseline)   2) D (FastCheck+PGO) vs A.   Exclusive (cpu_tc, 8 concurrent games).  Results: gen2-run/fastcheck/tc/*.log (+ state.jsonl, pgn)."""
import datetime, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; F = R / 'fastcheck'; sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NET = str(R / 'champions/h512-a13c0.bnn'); OPEN = str(W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply_confirm.txt'); T = F / 'tc'; T.mkdir(exist_ok=True)
while not (F / 'nps/nps-results.json').exists() or datetime.datetime.now() < datetime.datetime(2026, 12, 22, 9, 20): time.sleep(120)   # D-vs-A done 2026-12-21 (+13.9 [+0.4,+27.5], 300 pairs); B-vs-A (FastCheck alone) moved behind Gen15-B
for cand, name in (('B', 'B-vs-A'),):   # 2026-12-21 owner: D first (max combined speed); an inconclusive B must never block D
    cmd = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', str(F / f'build-{cand}/blackthink.exe'), '--baseline', str(F / 'build-A/blackthink.exe'), '--cand-opt', f'EvalFile={NET}', '--base-opt', f'EvalFile={NET}',
           '--cand-opt', 'Hash=64', '--base-opt', 'Hash=64', '--tc', '10+0.1', '--concurrency', '8', '--max-pairs', '300', '--elo0', '0', '--elo1', '5', '--openings', OPEN,
           '--pgn', str(T / f'{name}.pgn'), '--state', str(T / f'{name}.state.jsonl')]
    with Lease(R, 'cpu_tc', owner='claude-fc-tc', note=f'FastCheck/PGO TC match {name} (exclusive)', max_hold=4 * 3600, timeout=24 * 3600):
        with open(T / f'{name}.log', 'a') as f: subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W))
