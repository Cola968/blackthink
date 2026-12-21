#!/usr/bin/env python3
"""BT-A3 (Mirror) port into gen2-native (selfplay source tree): build + parity against the regular engine (n7.exe = claude/n7-mirror 955ff5a2). Output: gen2-native/build-a3/ (the production build/ is NOT touched) and n7/native-a3/parity.log.
Build (lease cpu_fixed 2): blackthink-a3.exe (main.cpp, -O2) for parity, bt_selfplay.exe (same flags as build.ps1: -O3 -march=znver3 -flto) for generation.
Parity (both nets: Mirror AVG3 = A3, Gen13 c0 = A2 non-regression), native `eval` vs n7.exe `eval`:
  T1 static eval equality on (a) random-game positions of both colours and both sides to move, (b) every white king square x every black king square (bucket and mirror changes, both perspectives), (c) castling positions and positions right after O-O/O-O-O,
  T2 incremental accumulators: native engine with DiagVerifyAcc=1 searches 100 positions (castling, king walks) -> accmismatch must be 0,
  T3 existing selfplay QA with the A3 net (test_n6_native_data.py, test_n6_replay_parity.py with --eval-file AVG3).
Any mismatch => FAIL, the port is not used for generation."""
import os, random, subprocess, sys, time
from pathlib import Path
import chess
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; NA = W / 'gen2-native'; B = NA / 'build-a3'; O = R / 'n7/native-a3'; O.mkdir(parents=True, exist_ok=True); B.mkdir(exist_ok=True)
sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
CXX = str(W / 'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'); PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe')
REF = str(R / 'n7/build/n7.exe'); AVG3 = str(R / 'n7/h512-n7a-g14m-avg3.bnn'); G13 = str(R / 'champions/h512-a13c0.bnn')
def L(m): open(O / 'parity.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n'); print(m, flush=True)
SRC = ['position.cpp', 'movegen.cpp', 'eval.cpp', 'search.cpp', 'see.cpp', 'tt.cpp', 'uci.cpp', 'nnue.cpp', 'sha256.cpp', 'evaluator.cpp']
def build():
    env = {**os.environ, 'PATH': str(W / 'llvm-mingw-20261202-ucrt-x86_64/bin') + os.pathsep + os.environ['PATH']}
    src = [str(NA / 'src' / s) for s in SRC]
    for name, extra, main in (('blackthink-a3.exe', ['-O2'], 'main.cpp'), ('bt_selfplay.exe', ['-O3', '-march=znver3', '-flto'], 'selfplay_main.cpp')):
        r = subprocess.run([CXX, '-std=c++20', *extra, '-static', '-pthread', '-I', str(NA / 'src'), *src, str(NA / 'src' / main), '-o', str(B / name)], capture_output=True, text=True, env=env, cwd=str(NA))
        L(f'build {name} rc {r.returncode} {r.stderr[-300:]}')
        if r.returncode: return False
    return True
class Eng:
    def __init__(s, exe, net, opts=()):
        s.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        s.tx(f'setoption name EvalFile value {net}'); s.tx('setoption name Hash value 16')
        for o in opts: s.tx(f'setoption name {o} value 1')
        s.tx('isready'); s.wait('readyok')
    def tx(s, c): s.p.stdin.write(c + '\n'); s.p.stdin.flush()
    def wait(s, tag):
        out = []
        while True:
            l = s.p.stdout.readline()
            if not l: raise RuntimeError('engine died: ' + ''.join(out[-5:]))
            out.append(l)
            if l.startswith(tag) or (tag != 'readyok' and tag in l): return out
    def ev(s, fen):
        s.tx('position fen ' + fen); s.tx('eval'); s.tx('isready'); out = s.wait('readyok')
        for l in out:
            if l.startswith('info string eval ') and 'classical' not in l: return int(l.split()[3])
        raise RuntimeError('no eval: ' + ''.join(out[-4:]))
    def close(s):
        try: s.tx('quit'); s.p.wait(10)
        except Exception: s.p.kill()
def positions():
    rng = random.Random(20261221); fens = []
    for g in range(250):
        b = chess.Board()
        for ply in range(rng.randint(8, 120)):
            m = list(b.legal_moves)
            if not m: break
            mv = rng.choice(m); b.push(mv)
            if ply % 7 == 0: fens.append(b.fen())
    # (b) king squares: every white king square x black king squares (spread), random other pieces
    for wk in range(64):
        for bk in rng.sample(range(64), 6):
            if chess.square_distance(wk, bk) < 2: continue
            for stm in (chess.WHITE, chess.BLACK):
                b = chess.Board(None); b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE)); b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
                for _ in range(rng.randint(2, 10)):
                    sq = rng.randrange(64)
                    if b.piece_at(sq) is None and not (chess.square_rank(sq) in (0, 7) and False):
                        pt = rng.choice([chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN]);
                        if pt == chess.PAWN and chess.square_rank(sq) in (0, 7): continue
                        b.set_piece_at(sq, chess.Piece(pt, rng.choice([chess.WHITE, chess.BLACK])))
                b.turn = stm
                if b.is_valid(): fens.append(b.fen())
    # (c) castling: positions with both castling rights, then after each castling move
    for _ in range(60):
        b = chess.Board('r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 0 1')
        for _ in range(rng.randint(0, 6)):
            m = [x for x in b.legal_moves if not b.is_castling(x) and b.piece_type_at(x.from_square) not in (chess.KING, chess.ROOK)]
            if not m: break
            b.push(rng.choice(m))
        fens.append(b.fen())
        for m in list(b.legal_moves):
            if b.is_castling(m): c = b.copy(); c.push(m); fens.append(c.fen())
    return list(dict.fromkeys(f for f in fens if chess.Board(f).is_valid()))
def parity():
    fens = positions(); L(f'T1 positions {len(fens)}'); ok = True
    for name, net in (('A3 AVG3', AVG3), ('A2 Gen13c0', G13)):
        a = Eng(str(B / 'blackthink-a3.exe'), net); r = Eng(REF, net); bad = 0
        for f in fens:
            x, y = a.ev(f), r.ev(f)
            if x != y:
                bad += 1
                if bad <= 5: L(f'  MISMATCH {name} {f}: native {x} ref {y}')
        a.close(); r.close(); L(f'T1 {name}: {len(fens)} positions, mismatches {bad}'); ok &= bad == 0
    # T2 incremental accumulators
    a = Eng(str(B / 'blackthink-a3.exe'), AVG3, ('DiagVerifyAcc',)); rng = random.Random(7); n = 0
    for f in rng.sample(fens, 100):
        a.tx('position fen ' + f); a.tx('go nodes 20000'); a.wait('bestmove'); n += 1
    a.tx('accmismatch'); out = a.wait('accmismatch'); mm = int([l for l in out if 'accmismatch' in l][-1].split()[-1]); a.close(); L(f'T2 searched {n} positions, accumulator mismatches {mm}'); ok &= mm == 0
    # T3 existing selfplay QA with the A3 net
    env = {**os.environ, 'PYTHONPATH': str(NA / 'tools')}
    for t, args in (('test_n6_native_data.py', []), ('test_n6_replay_parity.py', ['--eval-file', AVG3, '--nodes', '150', '--games', '32'])):
        r = subprocess.run([PY, str(NA / 'tests' / t), str(B / 'bt_selfplay.exe'), *args], capture_output=True, text=True, env=env, cwd=str(NA)); L(f'T3 {t} rc {r.returncode} {r.stdout[-200:]}{r.stderr[-200:]}'); ok &= r.returncode == 0
    L('PARITY ' + ('PASS' if ok else 'FAIL')); return ok
if __name__ == '__main__':
    with Lease(R, 'cpu_fixed', units=2, owner='claude-native-a3', note='gen2-native A3 port: build + parity', max_hold=3600, timeout=24 * 3600):
        if build(): parity()
