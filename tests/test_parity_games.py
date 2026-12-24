#!/usr/bin/env python3
"""Engine (incremental accumulator) == Python (exporter's integer reference) on realistic and adversarial positions, both sides to move,
with castling, en passant, promotions and king-bucket / mirror changes. usage: test_parity_games.py PARITY_DUMP TOOLS_DIR NET.bnn..."""
import collections
import json
import random
import subprocess
import sys
from pathlib import Path

import chess
import numpy as np
import torch

dump, tools, nets = sys.argv[1], sys.argv[2], sys.argv[3:]
sys.path.insert(0, tools)
import nnue_export as ex  # noqa: E402
import nnue_pack  # noqa: E402
import nnue_train as nt  # noqa: E402

STARTS = [chess.STARTING_FEN,
          'r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 6 8',        # both castlings, both colours
          'r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1',
          'rnbqkbnr/1p1p1p1p/8/pPpPpPpP/8/8/P1P1P1P1/RNBQKBNR w KQkq a6 0 8',            # en passant
          'rnbqkbnr/p1p1p1p1/8/8/PpPpPpPp/8/1P1P1P1P/RNBQKBNR b KQkq a3 0 8',
          'r1b1k2r/PP4PP/8/8/8/8/pp4pp/R1B1K2R w KQkq - 0 1',                       # promotions of all kinds, with captures
          '8/2k5/8/3pP3/8/8/5K2/8 w - d6 0 1', '4k3/1P6/8/8/8/8/6p1/4K3 w - - 0 1',
          '8/8/8/3k4/8/3K4/8/QQ6 w - - 0 1', '8/8/8/2n1k3/8/2K1N3/8/8 b - - 0 1']        # king walks across buckets and the mirror line


assert all(chess.Board(f).is_valid() for f in STARTS), [f for f in STARTS if not chess.Board(f).is_valid()]


def games(count, seed=20261223):
    rnd, out, seen = random.Random(seed), [], collections.Counter()
    for g in range(count):
        start = STARTS[g % len(STARTS)] if g % 3 else chess.STARTING_FEN
        board, moves = chess.Board(start), []
        for _ in range(rnd.randrange(20, 200)):
            legal = list(board.legal_moves)
            if not legal:
                break
            special = [m for m in legal if board.is_castling(m) or board.is_en_passant(m) or m.promotion]
            kings = [m for m in legal if board.piece_type_at(m.from_square) == chess.KING]
            captures = [m for m in legal if board.is_capture(m)]
            roll = rnd.random()
            move = rnd.choice(special if special and roll < 0.7 else kings if kings and roll < 0.45 else captures if captures and roll < 0.65 else legal)
            if board.is_castling(move):
                seen['castle_' + ('white' if board.turn else 'black') + ('_short' if chess.square_file(move.to_square) > 4 else '_long')] += 1
            if board.is_en_passant(move):
                seen['en_passant_' + ('white' if board.turn else 'black')] += 1
            if move.promotion:
                seen['promotion_' + chess.piece_name(move.promotion)] += 1
                seen['promotion_capture'] += board.is_capture(move)
            if board.piece_type_at(move.from_square) == chess.KING:
                flip = 0 if board.turn else 56
                a, b = move.from_square ^ flip, move.to_square ^ flip
                seen['king_crosses_mirror'] += (a % 8 >= 4) != (b % 8 >= 4)
                seen['king_changes_rank'] += a // 8 != b // 8
            moves.append(move.uci())
            board.push(move)
        out.append(start + '|' + ' '.join(moves))
    return out, seen


lines, seen = games(260)
needed = ['castle_white_short', 'castle_white_long', 'castle_black_short', 'castle_black_long', 'en_passant_white', 'en_passant_black',
          'promotion_queen', 'promotion_rook', 'promotion_bishop', 'promotion_knight', 'promotion_capture', 'king_crosses_mirror', 'king_changes_rank']
missing = [k for k in needed if not seen[k]]
assert not missing, f'special cases not covered: {missing}'
report = {}
for path in nets:
    out = subprocess.run([dump, path], input='\n'.join(lines) + '\n', capture_output=True, text=True, check=True)
    rows = [l.split(';') for l in out.stdout.splitlines()]
    q = ex.read_btnn(path)
    rec = np.frombuffer(b''.join(nnue_pack.pack_board(chess.Board(f), 0, 255, 0) for f, _, _ in rows), np.uint8).reshape(-1, 32).copy()
    d = nt.decode(torch.from_numpy(rec), (3 if q.mirrored else q.arch), q.scheme, need_classical=False)
    python = np.concatenate([np.asarray(ex.quantised_cp_batch(q, {k: d[k][i:i + 4096] for k in ('f_stm', 'f_nstm', 'bucket')})) for i in range(0, len(rec), 4096)])
    engine = np.array([int(e) for _, e, _ in rows])
    wrong = int((engine != python).sum())
    stale = sum(m != '1' for _, _, m in rows)
    positions = len({f.rsplit(' ', 4)[0] + f.split()[1] for f, _, _ in rows})
    black = sum(f.split()[1] == 'b' for f, _, _ in rows)
    report[Path(path).name] = dict(hidden=q.hidden, compared=len(rows), distinct=positions, black_to_move=black, eval_mismatches=wrong, accumulator_mismatches=stale,
                                   max_abs_eval=int(np.abs(engine).max()), engine=out.stderr.strip())
    assert positions >= 1000 and wrong == 0 and stale == 0, report
print(json.dumps(dict(cases=dict(seen), nets=report), indent=1))
