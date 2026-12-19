#!/usr/bin/env python3
"""Reproducible CCRL-style compatibility tests for the staged package (engine UCI only, no matches). NOT run at night / under load:
run only inside a granted lease window (cpu_fixed, 1 unit; 'time' tests with --full need an exclusive window).
usage: n6_ccrl_compat.py --pkg <folder with blackthink.exe+blackthink.bnn> --out result.json [--only t1,t2,...] [--full] [--list]
Tests: t1 handshake/defaults  t2 hash/threads (Threads=1, Hash 128/256/512)  t3 ponder off  t4 external openings (<=12 moves/side)  t5 no learning/no files
       t6 go/stop/ucinewgame  t7 working directories (spaces, unicode, foreign cwd, autoload)  t8 time controls (120+1, 40/900 incl. movestogo) 
Every result row: id, PASS/FAIL, detail. Exit code 0 only if all selected rows PASS."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time
import chess
TESTS = {'t1': 'UCI handshake, id, option defaults, uciok/readyok, no WARNING with the packaged net', 't2': 'Threads=1, Hash 128/256/512: setoption, isready, search, legal bestmove, no allocation failure',
         't3': 'Ponder off by default and as setting, search without ponder token requirement', 't4': 'external opening lines (position startpos moves ... up to 12 moves/side), legal replies',
         't5': 'learning disabled: no files created/changed in package and cwd, identical results after restart', 't6': 'go infinite + stop (20x), ucinewgame equality, quit during search',
         't7': 'copy to path with spaces/unicode, run from a foreign cwd: autoload == explicit EvalFile', 't8': 'time controls: 120+1 and 40/900 (movestogo 40/20/1) think-time vs budget; --full uses real clocks'}
LINES = ['e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7 f1e1 b7b5 a4b3 d7d6 c2c3 e8g8', 'd2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 f8e7 e2e3 e8g8 g1f3 b8d7 a1c1 c7c6',
         'c2c4 e7e5 b1c3 g8f6 g1f3 b8c6 g2g3 d7d5 c4d5 f6d5 f1g2 d5b6', 'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6 c1e3 e7e6 f2f3 b7b5', 'g1f3 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 d2d4 e8g8 f1e2 e7e5']
class Eng:
    def __init__(s, exe, cwd=None):
        s.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, cwd=cwd); s.log = []
    def w(s, x): s.p.stdin.write(x + '\n'); s.p.stdin.flush()
    def until(s, tag, timeout=120):
        out = []; t0 = time.time(); q = []
        def rd():
            for l in s.p.stdout:
                q.append(l)
                if l.startswith(tag) or l.strip() == tag: return
        th = threading.Thread(target=rd, daemon=True); th.start(); th.join(timeout)
        if th.is_alive(): raise TimeoutError(f'no {tag} within {timeout}s')
        return q
    def go(s, cmd, timeout=120):
        s.w(cmd); o = s.until('bestmove', timeout); bm = o[-1].split()[1]; sc = None; nodes = None
        for l in o:
            m = re.search(r'score (cp|mate) (-?\d+).* nodes (\d+)', l)
            if m: sc = (m.group(1), int(m.group(2))); nodes = int(m.group(3))
        return bm, sc, nodes, o
    def close(s):
        try: s.w('quit'); s.p.wait(10)
        except Exception: s.p.kill()
def legal(fen_moves, bm):
    b = chess.Board()
    for m in fen_moves.split(): b.push_uci(m)
    return chess.Move.from_uci(bm) in b.legal_moves
def init(e, opts=()):
    e.w('uci'); o = e.until('uciok')
    for k, v in opts: e.w(f'setoption name {k} value {v}')
    e.w('isready'); o2 = e.until('readyok'); return o + o2
def run(a):
    exe = os.path.join(a.pkg, 'blackthink.exe'); net = os.path.join(a.pkg, 'blackthink.bnn'); R = []
    def add(i, ok, d): R.append({'id': i, 'result': 'PASS' if ok else 'FAIL', 'detail': d}); print(R[-1], flush=True)
    sel = set(a.only.split(',')) if a.only else set(TESTS)
    if 't1' in sel:
        e = Eng(exe); o = init(e); e.close(); t = ''.join(o)
        add('t1.id', 'id name Blackthink' in t, [l.strip() for l in o if l.startswith('id ')])
        for k, v in (('Hash', '16'), ('Threads', '1'), ('Ponder', 'false'), ('OwnBook', 'false'), ('Singular', '1'), ('Move Overhead', '30')):
            add(f't1.default.{k}', re.search(rf'option name {k} type \w+ default {v}\b', t) is not None, v)
        add('t1.no_warning', 'WARNING' not in t, 'packaged net loads silently'); add('t1.uciok_readyok', 'uciok' in t and 'readyok' in t, '')
    if 't2' in sel:
        for h in (128, 256, 512):
            e = Eng(exe); o = init(e, [('Threads', '1'), ('Hash', str(h)), ('Ponder', 'false')]); bm, sc, n, oo = e.go('go depth 12'); e.close()
            add(f't2.hash{h}', legal('', bm) and 'allocation failed' not in ''.join(o + oo), {'bestmove': bm, 'score': sc, 'nodes': n})
    if 't3' in sel:
        e = Eng(exe); o = init(e, [('Ponder', 'false')]); bm, sc, n, oo = e.go('go movetime 300'); e.close(); add('t3.ponder_off', legal('', bm), {'bestmove': bm, 'ponder_token_present': 'ponder' in oo[-1]})
    if 't4' in sel:
        e = Eng(exe); init(e, [('Threads', '1'), ('Hash', '128')]); ok = True; det = []
        for L in LINES:
            e.w('ucinewgame'); e.w('isready'); e.until('readyok'); e.w('position startpos moves ' + L); bm, sc, n, oo = e.go('go movetime 200'); l = legal(L, bm); ok &= l; det.append((len(L.split()), bm, l))
        e.close(); add('t4.openings', ok, det)
    if 't5' in sel:
        before = {f: os.path.getsize(os.path.join(a.pkg, f)) for f in os.listdir(a.pkg)}; res = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as d:
                e = Eng(exe, cwd=d); init(e, [('Threads', '1'), ('Hash', '128')]); e.w('ucinewgame'); e.w('position startpos'); bm, sc, n, oo = e.go('go depth 10'); e.close(); res.append((bm, sc, n, sorted(os.listdir(d))))
        after = {f: os.path.getsize(os.path.join(a.pkg, f)) for f in os.listdir(a.pkg)}
        add('t5.no_learning', res[0] == res[1] and before == after and res[0][3] == [], {'run1': res[0][:3], 'run2': res[1][:3], 'files_in_cwd': res[0][3], 'package_unchanged': before == after})
    if 't6' in sel:
        e = Eng(exe); init(e, [('Threads', '1')]); ok = True; worst = 0
        for i in range(20):
            e.w('position startpos'); e.w('go infinite'); time.sleep(0.5); t0 = time.time(); e.w('stop'); o = e.until('bestmove', 5); worst = max(worst, time.time() - t0); ok &= legal('', o[-1].split()[1])
        add('t6.go_stop', ok and worst < 0.5, {'worst_stop_latency_s': round(worst, 3)})
        r = []
        for _ in range(2): e.w('ucinewgame'); e.w('isready'); e.until('readyok'); e.w('position startpos'); bm, sc, n, oo = e.go('go depth 9'); r.append((bm, sc, n))
        add('t6.ucinewgame_equal', r[0] == r[1], r); e.w('position startpos'); e.w('go infinite'); time.sleep(0.3); e.w('quit'); ok = e.p.wait(10) == 0; add('t6.quit_during_search', ok, 'exit code 0')
    if 't7' in sel:
        base = tempfile.mkdtemp(); tgt = os.path.join(base, 'Blackthink Test ä ö', 'x y'); os.makedirs(tgt); [shutil.copy(os.path.join(a.pkg, f), tgt) for f in ('blackthink.exe', 'blackthink.bnn')]
        other = tempfile.mkdtemp(); res = {}
        for tag, opts in (('autoload', []), ('explicit', [('EvalFile', os.path.join(tgt, 'blackthink.bnn'))])):
            e = Eng(os.path.join(tgt, 'blackthink.exe'), cwd=other); o = init(e, [('Threads', '1')] + opts); e.w('position startpos'); bm, sc, n, oo = e.go('go depth 9'); e.close(); res[tag] = (bm, sc, n, 'WARNING' in ''.join(o))
        add('t7.paths_cwd', res['autoload'][:3] == res['explicit'][:3] and not res['autoload'][3], res); shutil.rmtree(base, ignore_errors=True); shutil.rmtree(other, ignore_errors=True)
    if 't8' in sel:
        scale = 1 if a.full else 100
        for name, wt, inc, mtg in (('120+1', 120000, 1000, None), ('40/900 mtg40', 900000, 0, 40), ('40/900 mtg20', 450000, 0, 20), ('40/900 mtg1', 30000, 0, 1)):
            e = Eng(exe); init(e, [('Threads', '1'), ('Hash', '128')]); w = max(1000, wt // scale); i = inc // scale
            cmd = f'go wtime {w} btime {w} winc {i} binc {i}' + (f' movestogo {mtg}' if mtg else ''); e.w('position startpos moves e2e4 e7e5'); t0 = time.time(); bm, sc, n, oo = e.go(cmd, 600); dt = (time.time() - t0) * 1000; e.close()
            add(f't8.{name}.scale1/{scale}', legal('e2e4 e7e5', bm) and dt < w, {'think_ms': round(dt), 'clock_ms': w, 'bestmove': bm})
    json.dump({'exe_sha256': __import__('hashlib').sha256(open(exe, 'rb').read()).hexdigest(), 'time': time.strftime('%F %T'), 'rows': R}, open(a.out, 'w'), indent=1)
    return 0 if all(r['result'] == 'PASS' for r in R) else 1
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--pkg'); ap.add_argument('--out'); ap.add_argument('--only'); ap.add_argument('--full', action='store_true'); ap.add_argument('--list', action='store_true'); a = ap.parse_args()
    if a.list or not a.pkg: [print(k, v) for k, v in TESTS.items()]; sys.exit(0)
    sys.exit(run(a))
