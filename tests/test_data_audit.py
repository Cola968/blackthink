import hashlib
import json
import random
import sys
from pathlib import Path

import chess
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import data_audit  # noqa: E402
import nnue_pack  # noqa: E402

VAL = {chess.PAWN: 100, chess.KNIGHT: 300, chess.BISHOP: 300, chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}


def material(b):
    return sum(VAL[p.piece_type] * (1 if p.color == b.turn else -1) for p in b.piece_map().values())


def positions(n, seed):
    rnd, out, seen = random.Random(seed), [], set()
    while len(out) < n:
        b = chess.Board()
        for ply in range(rnd.randrange(20, 140)):
            moves = list(b.legal_moves)
            if not moves:
                break
            captures = [m for m in moves if b.is_capture(m)]
            b.push(rnd.choice(captures if captures and rnd.random() < 0.6 else moves))
            if ply > 8 and ply % 5 == 0 and b.board_fen() not in seen:
                seen.add(b.board_fen())
                out.append(b.copy(stack=False))
    return out[:n]


@pytest.fixture(scope='module')
def boards():
    return positions(2600, 7)


def pack(path, boards, val, score=material, game=lambda i: i // 6):
    path.mkdir()
    files = []
    for name, split, bs in (('t.btd', 'train', boards), ('v.btd', 'validation', val)):
        data = b''.join(nnue_pack.pack_board(b, max(-990, min(990, score(b))), 2 if score(b) > 0 else 0, game(i)) for i, b in enumerate(bs))
        (path / name).write_bytes(data)
        files.append(dict(file=name, split=split, rows=len(bs), sha256=hashlib.sha256(data).hexdigest()))
    (path / 'manifest.json').write_text(json.dumps(dict(format='BTDATA1', record_bytes=32, files=files)))
    return path


def test_clean_pack_passes(tmp_path, boards):
    r = data_audit.audit(pack(tmp_path / 'p', boards[:2200], boards[2200:]))
    assert r['verdict'] == 'PASS', r['fail']
    assert 0.4 < r['splits']['train']['black_to_move'] < 0.6
    assert abs(sum(r['features']['king_bucket_share']) - 1) < 0.01


def test_single_colour_fails_and_can_be_waived(tmp_path, boards):
    white = [b for b in boards if b.turn]
    p = pack(tmp_path / 'p', white[:1100], white[1100:])
    assert 'side_to_move' in data_audit.audit(p)['fail']
    r = data_audit.audit(p, waive=['side_to_move'])
    assert r['verdict'] == 'PASS' and any('WAIVED' in w for w in r['warnings'])


def test_white_perspective_scores_fail(tmp_path, boards):
    p = pack(tmp_path / 'p', boards[:2200], boards[2200:], score=lambda b: material(b) * (1 if b.turn else -1))
    assert 'perspective' in data_audit.audit(p)['fail']


def test_mirrored_split_overlap_and_duplicates(tmp_path, boards):
    leak = [b.mirror() for b in boards[:100]]
    assert 'split_overlap' in data_audit.audit(pack(tmp_path / 'p', boards[:2200], leak + boards[2200:2400]))['fail']
    assert 'duplicates' in data_audit.audit(pack(tmp_path / 'q', boards[:400] * 4, boards[2200:]))['fail']


def test_thinning_is_deterministic_balanced_and_trainer_guard(tmp_path, boards):
    import nnue_train
    import thin_pack
    p = pack(tmp_path / 'p', boards[:2200], boards[2200:])
    for name in ('a', 'b'):
        thin_pack.main(['--pack', str(p), '--out', str(tmp_path / name), '--keep', '0.6'])
    assert (tmp_path / 'a/t.btd').read_bytes() == (tmp_path / 'b/t.btd').read_bytes()
    r = data_audit.audit(tmp_path / 'a')
    assert 1100 < r['splits']['train']['rows'] < 1550 and r['verdict'] == 'PASS', r['fail']
    nnue_train.check_side_to_move(p)
    white = [b for b in boards if b.turn]
    w = pack(tmp_path / 'w', white[:1100], white[1100:])
    with pytest.raises(ValueError, match='black-to-move share 0.000'):
        nnue_train.check_side_to_move(w)
    nnue_train.check_side_to_move(w, allow_single_colour=True)
