#!/usr/bin/env python3
"""OVERDRIVE pipeline (experimental 0.7.0 candidate, local only). Stages, each starting automatically when the previous one is finished:
 1. wait for the builds OA/OB/OD (n7_overdrive_build.py printed 'done'); regression on OB/OA: perft + search unit tests, FastCheck node-parity OA vs OB (parity_fc.py, 100k nodes) -> overdrive/regression.log
 2. wait for the Mirror/AVG3 history arms (queue2 results m-pawnhist, m-capthist, m-conthist and the combination arms; at the latest until 18:30), then FIX the candidate option set from the data:
    PawnHist=1 only if m-pawnhist is H1; CaptHist/ContHist only if their own arm AND the combination arm on top of PawnHist are H1. Nothing is added by summing Elo.
 3. direct comparison of the COMBINED candidate (engine OD, net Mirror AVG3, options above) against the unchanged Gen13 reference (frozen 0.6.0 release exe + Gen13 c0 net):
    (a) fixed 25,000 nodes, 1,000 pairs, no SPRT stop, never-used openings (od-final lines 1-1000), lease cpu_fixed 12;
    (b) TC 10+0.1, 400 pairs, no SPRT stop, openings lines 1001-1400, exclusive (cpu_tc).  Results: n7/overdrive/*.log (+pgn, state)
No Elo of single parts is added; the combination is measured as a whole. Aborts (and logs why) if the regression fails."""
import datetime, json, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; O = N / 'overdrive'; O.mkdir(exist_ok=True); F = R / 'fastcheck'
sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); AVG3 = str(N / 'h512-n7a-g14m-avg3.bnn'); G13 = str(R / 'champions/h512-a13c0.bnn')
REF = str(R / 'release-public-060/Blackthink-0.6.0-Windows-x64/blackthink.exe'); OD = str(F / 'build-OD/blackthink.exe')
def L(m): open(O / 'pipeline.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def results():
    d = {}; p = N / 'night/results.jsonl'
    if p.exists():
        for l in p.read_text(encoding='utf-8').splitlines(): r = json.loads(l); d[r['job']] = r
    return d
def h1(res, n): return n in res and 'H1' in res[n].get('verdict', '')
# 1 builds + regression
def built():
    p = F / 'overdrive-build.out'; return p.exists() and 'done' in p.read_text(errors='replace')[-40:]
while not built(): time.sleep(60)
if not all((F / f'build-{k}/blackthink.exe').exists() for k in ('OA', 'OB', 'OD')): L('ABORT: a build is missing'); sys.exit(2)
with Lease(R, 'cpu_fixed', units=2, owner='claude-overdrive-regr', note='OVERDRIVE regression (tests, FastCheck parity)', max_hold=3600, timeout=24 * 3600):
    ok = True
    with open(O / 'regression.log', 'a', encoding='utf-8') as f:
        for t in ('test_perft', 'test_search'):
            exe = F / 'build-OB' / f'{t}.exe'
            r = subprocess.run([str(exe)], capture_output=True, text=True, cwd=str(F / 'build-OB')); f.write(f'{t} rc {r.returncode}\n{(r.stdout + r.stderr)[-600:]}\n'); ok &= r.returncode == 0
        r = subprocess.run([PY, str(F / 'parity_fc.py'), '100000', 'OA', 'OB'], capture_output=True, text=True, cwd=str(F)); f.write(r.stdout[-1500:] + r.stderr[-300:] + '\n'); ok &= ('differences 0' in r.stdout)
    L('regression ' + ('PASS' if ok else 'FAIL'))
if not ok: L('ABORT: regression failed - no strength test of a broken build'); sys.exit(3)
# 2 candidate options from the Mirror arms
t_end = (datetime.datetime.now() + datetime.timedelta(days=1)).replace(hour=9, minute=20, second=0, microsecond=0)   # 2026-12-21: the Mirror arms now run in the night queue (4 threads); the option set is decided from their results, so wait until tomorrow 09:20 at the latest (never run with an undecided option set)
need = ['m-pawnhist', 'm-capthist', 'm-conthist']
while datetime.datetime.now() < t_end and not all(n in results() for n in need): time.sleep(120)
def combos_pending():   # combination arms whose both parents are H1 must be finished before the option set is fixed
    r = results(); return [c for a_, b_, c in (('m-pawnhist', 'm-capthist', 'm-pawn+capt'), ('m-pawnhist', 'm-conthist', 'm-pawn+cont')) if h1(r, a_) and h1(r, b_) and c not in r]
while datetime.datetime.now() < t_end and combos_pending(): time.sleep(120)
res = results(); opts = []
if h1(res, 'm-pawnhist'):
    opts.append('PawnHist=1')
    for arm, comb, o in (('m-capthist', 'm-pawn+capt', 'CaptHist=1'), ('m-conthist', 'm-pawn+cont', 'ContHist=1')):
        if h1(res, arm) and h1(res, comb): opts.append(o)
L(f'candidate options fixed from data: {opts} (arms: ' + '; '.join(f'{n}: {res[n]["verdict"][:40]}' if n in res else f'{n}: missing' for n in need + ['m-pawn+capt', 'm-pawn+cont']) + ')')
(O / 'candidate-options.json').write_text(json.dumps({'engine': OD, 'net': AVG3, 'options': opts, 'time': time.strftime('%F %T')}))
OP = (N / 'openings-od-final-2000.txt').read_text().split('\n'); (O / 'o1.txt').write_text('\n'.join(OP[:1000]) + '\n'); (O / 'o2.txt').write_text('\n'.join(OP[1000:1400]) + '\n')
def in_night(): t = datetime.datetime.now().time(); return t >= datetime.time(22, 20) or t < datetime.time(9, 20)
CONC_FIXED = lambda: 4 if in_night() else 12   # night rule: at most 4 threads at night (owner standing order)
def cmd(name, extra, op, pairs, conc):
    c = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', OD, '--baseline', REF, '--cand-opt', f'EvalFile={AVG3}', '--cand-opt', 'Hash=64', '--base-opt', f'EvalFile={G13}', '--base-opt', 'Hash=64']
    for o in opts: c += ['--cand-opt', o]
    return c + ['--concurrency', str(conc), '--max-pairs', str(pairs), '--min-pairs', str(pairs), '--no-sprt-stop', '--elo0', '0', '--elo1', '10', '--openings', op, '--pgn', str(O / f'{name}.pgn'), '--state', str(O / f'{name}.state.jsonl')] + extra
def run(name, c):
    with open(O / f'{name}.log', 'a') as f: subprocess.run(c, stdout=f, stderr=subprocess.STDOUT, cwd=str(W))
cn = CONC_FIXED()
with Lease(R, 'cpu_fixed', owner='claude-overdrive-fixed', note=f'OVERDRIVE vs Gen13 reference fixed 25k, 1000 pairs ({cn} threads)', units=cn, max_hold=6 * 3600, timeout=48 * 3600): run('overdrive-vs-ref-fixed25k', cmd('overdrive-vs-ref-fixed25k', ['--nodes', '25000'], str(O / 'o1.txt'), 1000, cn))
L('fixed-node comparison finished')
while in_night(): time.sleep(120)   # exclusive TC never at night: waits for the next day window (09:20)
with Lease(R, 'cpu_tc', owner='claude-overdrive-tc', note='OVERDRIVE vs Gen13 reference TC 10+0.1 (exclusive)', max_hold=5 * 3600, timeout=48 * 3600): run('overdrive-vs-ref-tc10p0.1', cmd('overdrive-vs-ref-tc10p0.1', ['--tc', '10+0.1'], str(O / 'o2.txt'), 400, 8))
L('TC comparison finished')
