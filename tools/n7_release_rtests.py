#!/usr/bin/env python3
"""R0/R3 for the ACTUAL Gen13 release package (owner order 2026-12-20; criteria unchanged from the release plan):
R0: package (exe 0.6.0 + Gen13 c0 net, defaults, autoload) vs frozen A8F champion, 200 pairs: PASS iff lower 95 % CI bound > 0 AND 0 candidate time losses/crashes.
R3: package vs N5.1 production exe, 200 pairs: PASS iff point estimate >= 0 AND lower 95 % CI bound > -30 AND 0 candidate time losses.
Conditions as in queue7: 10+0.1, 4 games parallel, 1 thread, Hash 64, paired openings from balanced_8ply.txt, fixed sample (no early stop), one exclusive cpu_tc lease per test. Measurements only; never promotes. Resumable."""
import json, re, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease, WaitReporter
R = W / 'gen2-run'; Q = R / 'queue-gen13-rtests'; Q.mkdir(exist_ok=True); PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); CH = R / 'champions'
OPEN = str(W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt'); B = ['Hash=64', 'Threads=1']
PKG = str(R / 'release-test/pkg-gen13c0/blackthink.exe'); A8F_EXE = str(R / 'calib-night-20261218/blackthink-frozen.exe'); N51D = W / 'blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13'
def L(m): open(Q / 'rtests.log', 'a').write(time.strftime('%F %T ') + m + '\n')
def run(tag, bexe, bopts, pairs):
    if (Q / f'{tag}.done').exists(): return
    cmd = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', PKG, '--baseline', str(bexe), '--tc', '10+0.1', '--concurrency', '4', '--max-pairs', str(pairs), '--no-sprt-stop', '--openings', OPEN, '--pgn', str(Q / f'{tag}.pgn'), '--state', str(Q / f'{tag}.state.jsonl')]
    for o in B: cmd += ['--cand-opt', o]      # package defaults + autoload of the net next to the exe (no EvalFile on the candidate)
    for o in B + bopts: cmd += ['--base-opt', o]
    with Lease(R, 'cpu_tc', owner='gen13_rtests', note=tag, max_hold=6 * 3600, legacy_ctl=True, on_wait=WaitReporter(L, who=tag)):
        L('start ' + tag)
        with open(Q / f'{tag}.log', 'a') as f: subprocess.call(cmd, cwd=str(W / 'bt-nr'), stdout=f, stderr=subprocess.STDOUT)
    fin = [x for x in (Q / f'{tag}.log').read_text().splitlines() if x.startswith('final')]; (Q / f'{tag}.done').write_text(fin[-1] if fin else '?'); L(f'done {tag}: {fin[-1] if fin else "?"}')
def verdict():
    out = {}
    for tag, rule in (('r0-gen13-vs-a8f', 'r0'), ('r3-gen13-vs-n51', 'r3')):
        f = Q / f'{tag}.done'
        if not f.exists(): continue
        t = f.read_text(); m = re.search(r'W/D/L (\d+)/(\d+)/(\d+).*Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\].*forfeits c/b (\d+)/(\d+)', t)
        if not m: out[tag] = {'raw': t, 'verdict': 'UNREADABLE'}; continue
        w, d, l, e, lo, hi, fc, fb = int(m[1]), int(m[2]), int(m[3]), float(m[4]), float(m[5]), float(m[6]), int(m[7]), int(m[8])
        ok = (lo > 0 and fc == 0) if rule == 'r0' else (e >= 0 and lo > -30 and fc == 0)
        out[tag] = {'W': w, 'D': d, 'L': l, 'elo': e, 'lo95': lo, 'hi95': hi, 'cand_forfeits': fc, 'base_forfeits': fb, 'criterion': 'lo95>0 and 0 forfeits' if rule == 'r0' else 'elo>=0 and lo95>-30 and 0 forfeits', 'verdict': 'PASS' if ok else 'FAIL'}
    (Q / 'verdict.json').write_text(json.dumps(out, indent=1)); L('verdict ' + json.dumps(out)); return out
if __name__ == '__main__':
    run('r0-gen13-vs-a8f', A8F_EXE, [f'EvalFile={CH / "h512-a8f.bnn"}'], 200)
    run('r3-gen13-vs-n51', N51D / 'blackthink-n51.exe', [f'EvalFile={N51D / "C_R2-calibrated.bnn"}'], 200)
    print(json.dumps(verdict(), indent=1))
