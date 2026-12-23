#!/usr/bin/env python3
"""Regression tests for the record decoding, keys, sampling rules and provenance matching. usage: python test_dfqs.py"""
import json, random, struct, sys
from pathlib import Path
import numpy as np
import chess
sys.path.insert(0, str(Path(__file__).parent))
import common as c

sys.path.insert(0, str(Path(c.W_DIR) / 'bt-windowA2/tools'))
import nnue_pack

random.seed(7)
boards, records = [], []
while len(boards) < 500:
    b = chess.Board()
    for _ in range(random.randrange(1, 120)):
        m = list(b.legal_moves)
        if not m: break
        b.push(random.choice(m))
    score, wdl = random.randrange(-3000, 3000), random.choice((0, 1, 2, 255))
    records.append(nnue_pack.pack_board(b, score, wdl, len(boards))); boards.append((b, score, wdl))
a = np.frombuffer(b''.join(records), np.uint8).reshape(-1, 32)
bb = c.boards(a)
for i, (b, score, wdl) in enumerate(boards):
    assert c.fen(bb[i], int(a[i, 27])).split()[:2] == b.fen().split()[:2], (i, c.fen(bb[i], int(a[i, 27])), b.fen())
    assert int(c.scores(a)[i]) == score and int(a[i, 26]) == wdl
    cnt = c.counts(bb[i:i + 1])[0]
    assert cnt.sum() == len(b.piece_map())
    home = (b.king(chess.WHITE) == chess.E1 and (b.piece_at(chess.A1) == chess.Piece(4, True) or b.piece_at(chess.H1) == chess.Piece(4, True))) or \
           (b.king(chess.BLACK) == chess.E8 and (b.piece_at(chess.A8) == chess.Piece(4, False) or b.piece_at(chess.H8) == chess.Piece(4, False)))
    assert bool(c.castling_ambiguous(bb[i:i + 1])[0]) == home
    if b.has_castling_rights(chess.WHITE) or b.has_castling_rights(chess.BLACK):
        assert home, 'a position with castling rights must be excluded'
# colour mirror: same key as the mirrored board, and an involution
mb, ms = c.colour_mirror(bb, a[:, 27])
m2, s2 = c.colour_mirror(mb, ms)
assert (m2 == bb).all() and (s2 == a[:, 27]).all()
for i in range(0, 500, 17):
    assert c.fen(mb[i], int(ms[i])).split()[:2] == boards[i][0].mirror().fen().split()[:2]
h = c.hash_boards(bb, a[:, 27])
assert len(np.unique(h)) == len({(x.board_fen(), x.turn) for x, _, _ in boards})
assert (c.hash_boards(bb, 1 - a[:, 27]) != h).all()
assert abs(float(c.winprob(0)) - 0.5) < 1e-12 and c.winprob(400) > 0.73 and c.winprob(30000) < 1
import pilot
assert pilot.BUDGETS == (2500, 10000, 40000, 100000, 200000) and pilot.DEEP == 1_000_000
import audit
prov = audit.provenance('pack-auto-16-train-p4') if '--full' in sys.argv else None
if prov:
    assert all(e['hash_verified'] and e.get('teacher_sha256') for e in prov)
print('ALL PASSED')
