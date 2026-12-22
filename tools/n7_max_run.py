#!/usr/bin/env python3
"""OVERDRIVE MAX-A (owner 2026-12-22). No code change: build-OD (OVERDRIVE, FastCheck, PGO) with dormant options, same net (Mirror AVG3)
against the Mirror champion build-MD (0.6.0 search + A3, FastCheck, PGO).
PRE-REGISTERED: option sets = every default-off strength option whose latest evidence has a non-negative point estimate (none refuted):
  A1 = history core, A2 = A1 + older weakly positive pruning/reduction options. Excluded: LowPlyHist/LMP/LmrCut/QDelta (failed), ProbCut
  and CorrHist (negative or mixed), LMRDiv175 (no TC transfer), LiteLegal/QStaleLazy (not parity safe), untested options.
Gates: determinism + PGO parity (OB vs OD) with A2 options; fixed 25k 600 pairs each; only the better variant with point > 0 goes to
TC 10+0.1 (500 pairs, fresh openings, no early stop) after a 100-game 2+0.02 stability run without candidate forfeits.
A new strength record is claimed only if the lower 95 % bound of the TC result is above 0."""
import json, re, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; F = R / 'fastcheck'; O = N / 'overdrive-max'; O.mkdir(exist_ok=True)
sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NET = str(N / 'h512-n7a-g14m-avg3.bnn'); NOWIN = 0x08000000; BELOW = 0x4000
CAND = str(F / 'build-OD/blackthink.exe'); BASE = str(F / 'build-MD/blackthink.exe')
A1 = ['PawnHist=1', 'ContHist=1', 'CaptHist=1', 'BadCaptOrder=2']
A2 = A1 + ['IIR=1', 'TTEval=2', 'Razor=1', 'LmrAdapt=1', 'LmrHist=1', 'HistPrune=1', 'FutLmr=1']
SETS = {'A1': A1, 'A2': A2}
def L(m): open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def fens():
    d = json.load(open(R / 'release-test/equality-fens.json'))
    return [f if isinstance(f, str) else f.get('fen') for f in (d if isinstance(d, list) else list(d.values()))]
def search(exe, opts, fen, go):
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=NOWIN)
    def tx(s): p.stdin.write(s + '\n'); p.stdin.flush()
    tx(f'setoption name EvalFile value {NET}'); tx('setoption name Hash value 64')
    for o in opts: k, v = o.split('='); tx(f'setoption name {k} value {v}')
    tx('isready')
    while 'readyok' not in p.stdout.readline(): pass
    tx('position fen ' + fen); tx('go ' + go); last = ''
    while True:
        l = p.stdout.readline()
        if not l: raise RuntimeError('engine died: ' + exe)
        if l.startswith('info') and ' score ' in l and ' pv ' in l: last = l
        if l.startswith('bestmove'): bm = l.split()[1]; break
    tx('quit'); p.wait(10)
    g = lambda k: (re.search(rf' {k} (\d+)', last) or [0, '0'])[1]
    score = re.search(r'score (cp|mate) (-?\d+)', last)
    return dict(bm=bm, depth=int(g('depth')), nodes=int(g('nodes')), nps=int(g('nps')), score=score.groups() if score else None, pv=last.split(' pv ')[-1].strip())
def match(name, opts, extra, openings, pairs, conc):
    c = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', CAND, '--baseline', BASE, '--cand-opt', f'EvalFile={NET}', '--cand-opt', 'Hash=64', '--base-opt', f'EvalFile={NET}', '--base-opt', 'Hash=64']
    for o in opts: c += ['--cand-opt', o]
    c += extra + ['--concurrency', str(conc), '--max-pairs', str(pairs), '--min-pairs', str(pairs), '--no-sprt-stop', '--elo0', '0', '--elo1', '10', '--openings', str(openings),
                  '--pgn', str(O / f'{name}.pgn'), '--state', str(O / f'{name}.state.jsonl')]
    L(f'start {name} options={opts}')
    with open(O / f'{name}.log', 'a') as f: subprocess.run(c, stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=BELOW | NOWIN)
    last = [l for l in (O / f'{name}.log').read_text(errors='replace').splitlines() if l.startswith('final:')][-1]
    L(last); m = re.search(r'Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\].*forfeits c/b (\d+)/(\d+)', last)
    return float(m[1]), float(m[2]), float(m[3]), int(m[4])
def main():
    op = (N / 'openings-od-arms-3500.txt').read_text().split('\n'); (O / 'fixed.txt').write_text('\n'.join(op[:600]) + '\n')
    op = (N / 'openings-final-3000.txt').read_text().split('\n'); (O / 'tc.txt').write_text('\n'.join(op[2000:2500]) + '\n'); (O / 'stab.txt').write_text('\n'.join(op[2500:2550]) + '\n')
    with Lease(R, 'cpu_fixed', units=12, owner='claude-max-fixed', note='OVERDRIVE MAX checks and fixed 25k', max_hold=2 * 3600, timeout=12 * 3600):
        r = subprocess.run([str(F / 'build-OB/test_perft.exe')], capture_output=True, cwd=str(F / 'build-OB'), creationflags=NOWIN); L(f'perft rc={r.returncode}')
        if r.returncode: L('ABORT perft'); return 1
        bad = 0
        for fen in fens()[:20]:
            a = search(CAND, A2, fen, 'nodes 200000'); b = search(CAND, A2, fen, 'nodes 200000'); c = search(str(F / 'build-OB/blackthink.exe'), A2, fen, 'nodes 200000')
            key = lambda x: (x['bm'], x['nodes'], x['score'], x['pv'])
            bad += key(a) != key(b) or key(a) != key(c)
        L(f'determinism/PGO parity with A2 options: {bad} differences in 20 positions')
        if bad: L('ABORT parity'); return 1
        res = {k: match(f'fixed-{k}', v, ['--nodes', '25000'], O / 'fixed.txt', 600, 12) for k, v in SETS.items()}
    best = max(res, key=lambda k: res[k][0])
    if res[best][0] <= 0: L('no variant above 0 at fixed nodes: no TC test'); return 0
    L(f'variant {best} goes to TC')
    with Lease(R, 'cpu_tc', owner='claude-max-tc', note=f'OVERDRIVE MAX {best}: NPS, stability, TC (exclusive)', max_hold=2 * 3600, timeout=24 * 3600):
        nps = {}
        for name, exe, opts in (('champion', BASE, []), ('max', CAND, SETS[best])):
            x = [search(exe, opts, fen, 'movetime 1000') for fen in fens()[:20]]
            nps[name] = dict(nps=sum(i['nps'] for i in x) / len(x), depth=sum(i['depth'] for i in x) / len(x))
        (O / 'nps.json').write_text(json.dumps(nps, indent=1)); L(f'nps/depth {nps}')
        s = match('stability', SETS[best], ['--tc', '2+0.02'], O / 'stab.txt', 50, 8)
        if s[3]: L('ABORT: candidate forfeits in the stability run'); return 1
        match('tc10', SETS[best], ['--tc', '10+0.1'], O / 'tc.txt', 500, 8)
    L('done'); return 0
if __name__ == '__main__': sys.exit(main())
