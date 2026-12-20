#!/usr/bin/env python3
"""Fixed-node screening of Codex' default-off search options (N7 branch build) - automatic queue.
Each arm: SAME binary, SAME net (Gen13 c0), candidate = options on, baseline = base options (default all 0), 25k nodes/move, 8-ply openings rand8-6000 (distinct, generated, deterministic search => every opening used once),
SPRT [0,5] alpha=beta=0.05, max 3000 pairs, cpu_fixed 4 units (never during exclusive cpu_tc; night guard 22:20-09:20 pauses new starts). Dependent arms only after their parent was H1.
Results: gen2-run/n7/search-screen/results.jsonl + one log per arm. Fixed-node results are NOT strength claims for time control: winners go to independent-opening confirmation and an exclusive TC test."""
import json, subprocess, sys, time, datetime, os
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease
os.environ['PATH'] = str(W / 'llvm-mingw-20261202-ucrt-x86_64/bin') + os.pathsep + os.environ['PATH']  # the branch exe needs the llvm-mingw runtime DLLs (exit 0xC0000135 otherwise)
O = R / 'n7/search-screen'; O.mkdir(parents=True, exist_ok=True); SHA = sys.argv[1]  # branch build dir name under codex-window
EXE = str(R / 'codex-window' / SHA / 'build' / 'blackthink.exe'); NET = str(R / 'h512-a13c0.bnn'); OPEN = str(R / 'n7/openings-rand8-6000.txt')
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); RES = O / 'results.jsonl'
ARMS = [('corrhist', ['CorrHist=1'], [], None), ('conthist', ['ContHist=1'], [], None), ('pawnhist', ['PawnHist=1'], [], None), ('lowplyhist', ['LowPlyHist=1'], [], None),
        ('capthist', ['CaptHist=1'], [], None), ('probcut', ['ProbCut=1'], [], None),
        ('conthist4', ['ContHist=1', 'ContHist4=1'], ['ContHist=1'], 'conthist'), ('corrhist-m1', ['CorrHist=1', 'CorrHistMode=1'], ['CorrHist=1'], 'corrhist'),
        ('corrhist-m2', ['CorrHist=1', 'CorrHistMode=2'], ['CorrHist=1'], 'corrhist'), ('corrhist-m3', ['CorrHist=1', 'CorrHistMode=3'], ['CorrHist=1'], 'corrhist'), ('correxcl', ['CorrHist=1', 'CorrExcl=1'], ['CorrHist=1'], 'corrhist')]
def done():
    d = {}
    if RES.exists():
        for l in RES.read_text().splitlines(): r = json.loads(l); d[r['arm']] = r
    return d
def night():
    t = datetime.datetime.now().time(); return t >= datetime.time(22, 20) or t < datetime.time(9, 20)
while not (Path(OPEN).exists() and Path(EXE).exists()): time.sleep(60)
while True:
    d = done(); todo = [a for a in ARMS if a[0] not in d and (a[3] is None or (a[3] in d and 'H1' in d[a[3]]['verdict']))]
    if not todo: break
    if night(): time.sleep(300); continue
    name, c, b, parent = todo[0]
    opts = lambda L: sum([['--cand-opt' if k == 'c' else '--base-opt', f'{x}'] for x in L for k in ['c']], [])
    cmd = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', EXE, '--baseline', EXE, '--concurrency', '4', '--max-pairs', '3000', '--elo0', '0', '--elo1', '5', '--nodes', '25000', '--openings', OPEN,
           '--pgn', str(O / f'{name}.pgn'), '--state', str(O / f'{name}.state.jsonl'), '--cand-opt', f'EvalFile={NET}', '--base-opt', f'EvalFile={NET}']
    for x in c: cmd += ['--cand-opt', x]
    for x in b: cmd += ['--base-opt', x]
    with Lease(R, 'cpu_fixed', units=4, owner='n7_search_screen', note=f'search screen {name}', max_hold=4 * 3600, timeout=8 * 3600):
        with open(O / f'{name}.log', 'a') as f: rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W)).returncode
    if rc != 0: raise SystemExit(f'arm {name} failed rc {rc}: stop for diagnosis (no silent NO VERDICT results)')
    lines = (O / f'{name}.log').read_text().splitlines(); fin = [l for l in lines if l.startswith('final')][-1:]; ver = [l for l in lines if l.startswith('verdict')][-1:]
    open(RES, 'a').write(json.dumps({'arm': name, 'cand': c, 'base': b, 'rc': rc, 'final': fin[0] if fin else '', 'verdict': ver[0] if ver else 'NO VERDICT', 'time': time.strftime('%F %T')}) + '\n')
print('queue finished')
