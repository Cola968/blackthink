#!/usr/bin/env python3
"""Exclusive 10+0.1 confirmation block (owner order 2026-12-19). One cpu_tc lease per test (orchestrator gets a turn in between), fixed sample (no early stop), 4 games parallel, 1 thread, Hash 64, paired openings.
T1 A11W vs A10W (both Singular=1): replaces the contaminated 3+0.03 runs. T2 release candidate (A10W+Singular) vs frozen A8F. T3 release candidate vs N5.1 production exe.
T4 Singular vs Singular+IIR+BadCaptOrder=2 on A10W. Measurements only; never promotes. Resumable (--state, .done markers)."""
import json, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-nr\tools')
from n6_leases import Lease, WaitReporter
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W/'gen2-run'; Q = R/'queue7'; Q.mkdir(exist_ok=True)
PY = str(W/'pytorch-v05-cu132/Scripts/python.exe'); EXE = str(R/'calib-night-20261218/blackthink-frozen.exe')
CH = R/'champions'; OPEN = str(W/'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
N51D = W/'blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13'
B = ['Hash=64', 'Threads=1']
def L(m): open(Q/'queue7.log', 'a').write(time.strftime('%F %T ') + m + '\n')
def run(tag, cexe, copts, bexe, bopts, pairs):
    if (Q/f'{tag}.done').exists(): return
    cmd = [PY, '-u', str(W/'bt-nr/tools/sprt.py'), '--candidate', str(cexe), '--baseline', str(bexe), '--tc', '10+0.1', '--concurrency', '4', '--max-pairs', str(pairs),
           '--no-sprt-stop', '--openings', OPEN, '--pgn', str(Q/f'{tag}.pgn'), '--state', str(Q/f'{tag}.state.jsonl')]
    for o in B + copts: cmd += ['--cand-opt', o]
    for o in B + bopts: cmd += ['--base-opt', o]
    with Lease(R, 'cpu_tc', owner='queue7', note=tag, max_hold=6*3600, legacy_ctl=True, on_wait=WaitReporter(L, who=tag)):
        L('start ' + tag)
        with open(Q/f'{tag}.log', 'a') as f: subprocess.call(cmd, cwd=str(W/'bt-nr'), stdout=f, stderr=subprocess.STDOUT)
    fin = [x for x in (Q/f'{tag}.log').read_text().splitlines() if x.startswith('final')]
    (Q/f'{tag}.done').write_text(fin[-1] if fin else '?'); L(f'done {tag}: {fin[-1] if fin else "?"}'); open(Q/'results.jsonl', 'a').write(json.dumps({'tag': tag, 'final': fin[-1] if fin else None}) + '\n')
nA8F = f'EvalFile={CH/"h512-a8f.bnn"}'
PKG = str(R/'release-test/pkg-a11w/blackthink.exe')   # the SHIPPED files (exe 881f..., blackthink.bnn = A11W next to it, autoload, NO EvalFile / no search options = package defaults incl. Singular=1)
nA11 = f'EvalFile={CH/"h512-a11w.bnn"}'
# R0: release combination vs frozen A8F champion (replaces T0 and T2; A10W vs A8F already exists in calib-night A-a10w-vs-a8f)
run('r0-release-vs-a8f', PKG, [], EXE, [nA8F], 200)
# R3: release combination vs N5.1 production exe (replaces T3)
run('r3-release-vs-n51', PKG, [], N51D/'blackthink-n51.exe', [f'EvalFile={N51D/"C_R2-calibrated.bnn"}'], 200)
