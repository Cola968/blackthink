#!/usr/bin/env python3
"""Parity reference for the ChatGPT research package: final `eval` (side-to-move cp, NNUE) of the ORIGINAL C++ engines for Gen13 c0 (release exe 197abac0) and N7-A (n7.exe bc3755f5 = 0.6.0 + A3 loader),
300 audit positions + 50 constructed KXK positions with their horizontal mirrors (no castling rights). Cheap: single UCI process per engine. Waits for R3 verdict (exclusive measurement) unless START_NOW exists.
NOTE: the engine exposes only the final integer eval via UCI `eval`; raw (unscaled) NNUE output, feature indices and bucket numbers are NOT printed by the C++ engine (not available without modifying it)."""
import json, random, subprocess, sys, time
from pathlib import Path
import chess
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; P = R / 'pkg-chatgpt/Blackthink-ChatGPT-Research'
while not (R / 'queue-gen13-rtests/verdict.json').exists() and not (P / 'parity/START_NOW').exists(): time.sleep(30)
random.seed(7)
pos = [json.loads(l) for l in open(P / 'reference-positions/audit-positions-50k.jsonl', encoding='utf-8')]
sel = []
for ph in ('opening', 'middlegame', 'endgame'): sel += random.sample([p for p in pos if p['phase'] == ph and not p['already_lost'] and not p['already_won']], 100)
rows = [{'id': f'audit{i}', 'fen': p['fen'], 'group': 'audit-' + p['phase'], 'pair': None} for i, p in enumerate(sel)]
def kxk(piece):
    while True:
        sq = random.sample(range(64), 3); b = chess.Board(None); b.set_piece_at(sq[0], chess.Piece(chess.KING, chess.WHITE)); b.set_piece_at(sq[1], chess.Piece(chess.KING, chess.BLACK)); b.set_piece_at(sq[2], chess.Piece(piece, chess.WHITE))
        b.turn = random.choice([True, False])
        if b.is_valid() and not (b.is_checkmate() or b.is_stalemate()): return b
for pt, nm in ((chess.BISHOP, 'KBK'), (chess.KNIGHT, 'KNK'), (chess.ROOK, 'KRK'), (chess.QUEEN, 'KQK')):
    for k in range(13):
        b = kxk(pt); m = b.transform(chess.flip_horizontal); m.turn = b.turn
        rows += [{'id': f'{nm}{k}a', 'fen': b.fen(), 'group': nm, 'pair': f'{nm}{k}b'}, {'id': f'{nm}{k}b', 'fen': m.fen(), 'group': nm + '-mirror', 'pair': f'{nm}{k}a'}]
def evals(exe, net):
    p = subprocess.Popen([exe, ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    def tx(s): p.stdin.write(s + '\n'); p.stdin.flush()
    tx(f'setoption name EvalFile value {net}'); tx('isready')
    while 'readyok' not in p.stdout.readline(): pass
    out = {}
    for r in rows:
        tx('position fen ' + r['fen']); tx('eval'); tx('isready'); v = None; cl = None
        while True:
            ln = p.stdout.readline()
            if 'readyok' in ln: break
            if ln.startswith('info string eval classical'): cl = int(ln.split()[4])
            elif ln.startswith('info string eval '): v = int(ln.split()[3])
        out[r['id']] = (v, cl)
    tx('quit'); p.wait(10); return out
E1 = evals(str(R / 'release-test/pkg-gen13c0/blackthink.exe'), str(R / 'champions/h512-a13c0.bnn'))
E2 = evals(str(R / 'n7/build/n7.exe'), str(R / 'n7/h512-n7a-g13.bnn'))
with open(P / 'parity/cpp-eval-reference.jsonl', 'w') as f:
    for r in rows: f.write(json.dumps({**r, 'gen13c0_eval_stm_cp': E1[r['id']][0], 'n7a_seed1_eval_stm_cp': E2[r['id']][0], 'classical_eval_stm_cp': E1[r['id']][1]}) + '\n')
import statistics as st
def dev(E):
    res = {}
    for g in ('KBK', 'KNK', 'KRK', 'KQK'):
        d = []
        for r in rows:
            if r['group'] == g:
                a, b = E[r['id']][0], E[r['pair']][0]; d.append(abs(a - b))
        res[g] = {'pairs': len(d), 'median_abs_dev_cp': st.median(d), 'share_ge100': round(sum(x >= 100 for x in d) / len(d), 3)}
    return res
summ = {'note': 'horizontal-mirror (a<->h) evaluation deviations measured with the ORIGINAL C++ engines on 52 constructed KXK positions per piece type (13 pairs x2 listed)', 'gen13c0': dev(E1), 'n7a_seed1': dev(E2)}
json.dump(summ, open(P / 'parity/mirror-asymmetry-cpp.json', 'w'), indent=1); print(json.dumps(summ))
