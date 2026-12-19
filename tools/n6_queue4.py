#!/usr/bin/env python3
"""Queue4 (follow-up of queue3): TC confirm of LMRDiv=175, then CorrHist 2/3 (own build from claude/n6-corr-history) fixed-node. Waits for queue3 to finish. Search-parameter queue on A10W+Singular (owner order 2026-12-19): reference vs candidate with the SAME exe/net/hash, paired openings.
Stage 1 fixed-node 25k SPRT [0,15] (load independent). Stage 2 only for H1: 10+0.1 SPRT [0,15] conc 4 holding ctl9 (own pid).
Candidates: LMRDiv=175 (PR53/issue 48), FutMargin=85 (own screen on A8F: +32.7 H1), then the combination if both H1.
Measurements only: never promotes, never changes champion files. Resumable (--state)."""
import json, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-nr\tools')
from n6_ctl_guard import acquire_ctl, release_ctl
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W/'gen2-run'; Q = R/'queue4'; Q.mkdir(exist_ok=True); Q3 = R/'queue3'
PY = str(W/'pytorch-v05-cu132/Scripts/python.exe'); EXE = str(R/'calib-night-20261218/blackthink-frozen.exe')
NET = str(R/'champions/h512-a10w.bnn'); OPEN = str(W/'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
BASE = ['Hash=64', 'Threads=1', f'EvalFile={NET}', 'Singular=1']
def L(m): open(Q/'queue3.log', 'a').write(time.strftime('%F %T ') + m + '\n')
def run(tag, extra, mode, conc, exe=None):
    if (Q/f'{tag}.done').exists(): return json.loads((Q/f'{tag}.done').read_text())
    cmd = [PY, '-u', str(W/'bt-nr/tools/sprt.py'), '--candidate', exe or EXE, '--baseline', exe or EXE, '--concurrency', str(conc), '--max-pairs', '400',
           '--elo0', '0', '--elo1', '15', '--openings', OPEN, '--pgn', str(Q/f'{tag}.pgn'), '--state', str(Q/f'{tag}.state.jsonl')]
    cmd += (['--nodes', '25000'] if mode == 'fixed' else ['--tc', '10+0.1'])
    for o in BASE + extra: cmd += ['--cand-opt', o]
    for o in BASE: cmd += ['--base-opt', o]
    L('start ' + tag)
    with open(Q/f'{tag}.log', 'a') as f: subprocess.call(cmd, cwd=str(W/'bt-nr'), stdout=f, stderr=subprocess.STDOUT)
    t = (Q/f'{tag}.log').read_text().splitlines()
    fin = [x for x in t if x.startswith('final')]; ver = [x for x in t if x.startswith('verdict')]
    elo = re.search(r'Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]', fin[-1]) if fin else None
    res = {'tag': tag, 'verdict': (ver[-1].split()[1] if ver else '?'), 'final': fin[-1] if fin else None}
    (Q/f'{tag}.done').write_text(json.dumps(res)); L(f'done {tag}: {res["verdict"]} {res["final"]}')
    open(Q/'results.jsonl', 'a').write(json.dumps(res) + '\n'); return res

while 'queue finished' not in (Q3/'queue3.log').read_text(): time.sleep(60)
L('queue3 finished; starting')
acquire_ctl(R)
try: run('tc-lmr175', ['LMRDiv=175'], 'tc', 4)
finally: release_ctl(R)
src = W/'bt-ch'; exe = str(R/'queue4/bt-ch.exe')
if not Path(exe).exists():
    files = [str(p) for p in sorted((src/'src').glob('*.cpp')) if p.name not in ('perft_main.cpp', 'selfplay_main.cpp')]
    L('build ' + exe); subprocess.call([str(W/'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'), '-std=c++20', '-O3', '-DNDEBUG', '-static', '-pthread', '-I' + str(src/'src')] + files + ['-o', exe], cwd=str(src))
pos = []
for tag, ex in [('corr2', ['CorrHist=2']), ('corr3', ['CorrHist=3']), ('corr3m', ['CorrHist=3', 'CorrMinor=1'])]:
    r = run('fixed-' + tag, ex, 'fixed', 6, exe)
    if r['verdict'] == 'H1': pos.append((tag, ex))
acquire_ctl(R)
try:
    for tag, ex in pos: run('tc-' + tag, ex, 'tc', 4, exe)
finally: release_ctl(R)
L('queue finished')
