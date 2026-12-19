#!/usr/bin/env python3
"""Exclusive 10+0.1 confirmation block (owner order 2026-12-19). One cpu_tc lease per test (orchestrator gets a turn in between), fixed sample (no early stop), 4 games parallel, 1 thread, Hash 64, paired openings.
T1 A11W vs A10W (both Singular=1): replaces the contaminated 3+0.03 runs. T2 release candidate (A10W+Singular) vs frozen A8F. T3 release candidate vs N5.1 production exe.
T4 Singular vs Singular+IIR+BadCaptOrder=2 on A10W. Measurements only; never promotes. Resumable (--state, .done markers)."""
import json, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-nr\tools')
from n6_leases import Lease, WaitReporter
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W/'gen2-run'; Q = R/'queue6'; Q.mkdir(exist_ok=True)
PY = str(W/'pytorch-v05-cu132/Scripts/python.exe'); EXE = str(R/'calib-night-20261218/blackthink-frozen.exe')
CH = R/'champions'; OPEN = str(W/'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
N51D = W/'blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13'
B = ['Hash=64', 'Threads=1']
def L(m): open(Q/'queue6.log', 'a').write(time.strftime('%F %T ') + m + '\n')
def run(tag, cexe, copts, bexe, bopts, pairs):
    if (Q/f'{tag}.done').exists(): return
    cmd = [PY, '-u', str(W/'bt-nr/tools/sprt.py'), '--candidate', str(cexe), '--baseline', str(bexe), '--tc', '10+0.1', '--concurrency', '4', '--max-pairs', str(pairs),
           '--no-sprt-stop', '--openings', OPEN, '--pgn', str(Q/f'{tag}.pgn'), '--state', str(Q/f'{tag}.state.jsonl')]
    for o in B + copts: cmd += ['--cand-opt', o]
    for o in B + bopts: cmd += ['--base-opt', o]
    with Lease(R, 'cpu_tc', owner='queue6', note=tag, max_hold=6*3600, legacy_ctl=True, on_wait=WaitReporter(L, who=tag)):
        L('start ' + tag)
        with open(Q/f'{tag}.log', 'a') as f: subprocess.call(cmd, cwd=str(W/'bt-nr'), stdout=f, stderr=subprocess.STDOUT)
    fin = [x for x in (Q/f'{tag}.log').read_text().splitlines() if x.startswith('final')]
    (Q/f'{tag}.done').write_text(fin[-1] if fin else '?'); L(f'done {tag}: {fin[-1] if fin else "?"}'); open(Q/'results.jsonl', 'a').write(json.dumps({'tag': tag, 'final': fin[-1] if fin else None}) + '\n')
nA11 = f'EvalFile={CH/"h512-a11w.bnn"}'; nA10 = f'EvalFile={CH/"h512-a10w.bnn"}'; nA8F = f'EvalFile={CH/"h512-a8f.bnn"}'
run('t1-a11w-vs-a10w', EXE, [nA11, 'Singular=1'], EXE, [nA10, 'Singular=1'], 300)
run('t0-a11w-vs-a8f', EXE, [nA11], EXE, [nA8F], 200)   # clean (exclusive) direct confirmation of the orchestrator's 'confirmed' champion label (the 12:33 run was contaminated)
run('t2-rc-vs-a8f', EXE, [nA10, 'Singular=1'], EXE, [nA8F], 150)
run('t3-rc-vs-n51', EXE, [nA10, 'Singular=1'], N51D/'blackthink-n51.exe', [f'EvalFile={N51D/"C_R2-calibrated.bnn"}'], 100)
if len(sys.argv) > 1 and sys.argv[1] == '--with-t4': run('t4-sing-vs-combo', EXE, [nA10, 'Singular=1'], EXE, [nA10, 'Singular=1', 'IIR=1', 'BadCaptOrder=2'], 400)
L('queue finished')
