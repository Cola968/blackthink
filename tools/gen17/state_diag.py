#!/usr/bin/env python3
"""How wrong are labels made from a reconstructed position? (diagnostic only, never training data) usage: state_diag.py ENGINE NET OUT.json PGN... [--n 3000]
Same position, three teacher inputs at 20,000 nodes with a fresh table: the real game (start FEN + moves), its full FEN without history,
and the BTDATA1 reconstruction own_label.py uses (castling guessed from home squares, no en passant, no halfmove clock). RESEARCH_ONLY."""
import json, subprocess, sys
from pathlib import Path
import chess, chess.pgn
import numpy as np
D = Path(__file__).resolve().parent; sys.path[:0] = [str(D), str(D.parent)]
import own_label as L, nnue_pack  # noqa: E401,E402
engine, net, out, *pgns = sys.argv[1:]
rng = np.random.default_rng(20261225); pos = []
for f in pgns:
    with open(f) as h:
        while g := chess.pgn.read_game(h):
            moves = list(g.mainline_moves()); start = g.board().fen()
            if len(moves) < 12: continue
            k = int(rng.integers(1, len(moves))); b = g.board()
            for m in moves[:k]: b.push(m)
            if not b.is_game_over(): pos.append((start, [m.uci() for m in moves[:k]], b))
pos = [pos[i] for i in rng.permutation(len(pos))[:3000]]
e = subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
def w(s): e.stdin.write(s + '\n')
for s in ['setoption name Threads value 1', 'setoption name Hash value 2', f'setoption name EvalFile value {net}'] + [f'setoption name {o} value {v}' for o, v in L.PROFILE] + ['isready']: w(s)
while 'readyok' not in e.stdout.readline(): pass
def search(cmd):
    w('ucinewgame'); w(cmd); w('go nodes 20000'); last = None
    while True:
        t = e.stdout.readline().split()
        if not t: continue
        if t[0] == 'bestmove': break
        if 'score' in t and 'lowerbound' not in t and 'upperbound' not in t: last = t
    if last is None or last[last.index('score') + 1] != 'cp': return None
    return int(last[last.index('score') + 2]), t[1]
rows = []
for start, moves, b in pos:
    rec = nnue_pack.pack_board(b, 0, nnue_pack.WDL_UNKNOWN, 0); r = L.board_of(bytes(rec))
    a = search(f'position fen {start} moves {" ".join(moves)}'); f = search(f'position fen {b.fen()}'); c = search(f'position fen {r.fen()}')
    if a and f and c:
        rows.append(dict(castling=b.clean_castling_rights() != r.castling_rights, ep=b.has_legal_en_passant(), halfmove=b.halfmove_clock, repeated=any(b.is_repetition(2) for _ in [0]),
                         d_fen=f[0] - a[0], d_rec=c[0] - a[0], move_fen=f[1] != a[1], move_rec=c[1] != a[1], abs_true=abs(a[0])))
def stat(sel):
    s = [x for x in rows if sel(x)]
    if not s: return dict(n=0)
    q = lambda k: dict(mean_abs_cp=round(float(np.mean([abs(x[k]) for x in s])), 2), share_ge_25cp=round(float(np.mean([abs(x[k]) >= 25 for x in s])), 4))
    return dict(n=len(s), full_fen=dict(q('d_fen'), other_move=round(float(np.mean([x['move_fen'] for x in s])), 4)), reconstructed=dict(q('d_rec'), other_move=round(float(np.mean([x['move_rec'] for x in s])), 4)))
res = {'all': stat(lambda x: True), 'castling_guess_wrong': stat(lambda x: x['castling']), 'en_passant_lost': stat(lambda x: x['ep']), 'halfmove_under_10': stat(lambda x: x['halfmove'] < 10),
       'halfmove_10_39': stat(lambda x: 10 <= x['halfmove'] < 40), 'halfmove_40_plus': stat(lambda x: x['halfmove'] >= 40), 'position_repeated_in_game': stat(lambda x: x['repeated'])}
w('quit'); Path(out).write_text(json.dumps(res, indent=1) + '\n'); print(json.dumps(res))
