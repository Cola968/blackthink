#!/usr/bin/env python3
"""tools/holdout_manifest.py against independent references: python-chess mirrors and the production packer tools/nnue_pack.py."""
import json, random, sys, tempfile, unittest, hashlib
from pathlib import Path

import chess
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import holdout_manifest as hm  # noqa: E402
import nnue_pack  # noqa: E402


def random_boards(n, seed=1):
    rnd = random.Random(seed); out = []
    while len(out) < n:
        b = chess.Board()
        for _ in range(rnd.randrange(4, 120)):
            moves = list(b.legal_moves)
            if not moves:
                break
            b.push(rnd.choice(moves))
        out.append(b)
    return out


def digest_of(board):
    b, stm = hm.fen_board(board.board_fen(), 'w' if board.turn else 'b')
    return int(hm.canon_digests(b[None], np.array([stm], np.uint8))[0])


def records(boards):
    return b''.join(nnue_pack.pack_board(b, 0, 255, i) for i, b in enumerate(boards))


class KeyTests(unittest.TestCase):
    def test_key_equals_production_network_key(self):
        for b in random_boards(200):
            board, stm = hm.fen_board(b.board_fen(), 'w' if b.turn else 'b')
            key = hm.keys25(board[None], np.array([stm], np.uint8))[0].tobytes()
            self.assertEqual(key, nnue_pack.network_key(nnue_pack.pack_board(b, 0, 255, 0)))

    def test_all_four_symmetries_share_one_digest(self):
        for b in random_boards(100, 2):
            want = digest_of(b)
            h = b.transform(chess.flip_horizontal)
            for other in (b.mirror(), h, h.mirror()):
                self.assertEqual(digest_of(other), want, b.fen())

    def test_different_positions_differ(self):
        boards = random_boards(300, 3)
        self.assertEqual(len({digest_of(b) for b in boards}), len({min(x.board_fen() + str(x.turn) for x in
            (b, b.mirror(), b.transform(chess.flip_horizontal), b.transform(chess.flip_horizontal).mirror())) for b in boards}))

    def test_record_decoding(self):
        boards = random_boards(100, 4)
        a = np.frombuffer(records(boards), np.uint8).reshape(-1, 32)
        got = hm.canon_digests(*hm.record_boards(a))
        self.assertEqual([int(x) for x in got], [digest_of(b) for b in boards])


class FilterTests(unittest.TestCase):
    def make(self, tmp, excluded):
        d = np.unique(np.array([digest_of(b) for b in excluded], np.uint64)).astype('<u8').tobytes()
        (tmp / 'tierA-positions.u64').write_bytes(d)
        (tmp / 'tierB-positions.u64').write_bytes(b'')
        files = lambda t, x: {f'tier{t}-positions.u64': hashlib.sha256(x).hexdigest()}
        (tmp / 'manifest.json').write_text(json.dumps(dict(version=hm.VERSION, tiers={'A': dict(files=files('A', d)), 'B': dict(files=files('B', b''))})))

    def test_removes_every_symmetric_copy_and_keeps_order(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); boards = random_boards(60, 5); held = boards[:10]; clean = boards[10:]
            self.make(t, held)
            rows = clean[:20] + [held[0], held[1].mirror(), held[2].transform(chess.flip_horizontal)] + clean[20:]
            (t / 'in.btd').write_bytes(records(rows))
            hm.main(['filter', '--manifest', str(t), '--in', str(t / 'in.btd'), '--out', str(t / 'out.btd'), '--report', str(t / 'r.json')])
            out = (t / 'out.btd').read_bytes()
            want = records(rows)
            self.assertEqual(out, want[:20 * 32] + want[23 * 32:])
            self.assertEqual(json.loads((t / 'r.json').read_text())['removed'], 3)
            with self.assertRaises(SystemExit):   # never overwrite
                hm.main(['filter', '--manifest', str(t), '--in', str(t / 'in.btd'), '--out', str(t / 'out.btd')])

    def test_rejects_tampered_manifest_and_truncated_pack(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); self.make(t, random_boards(3, 6))
            (t / 'in.btd').write_bytes(records(random_boards(3, 7))[:-1])
            with self.assertRaises(SystemExit):
                hm.main(['filter', '--manifest', str(t), '--in', str(t / 'in.btd'), '--out', str(t / 'o.btd')])
            (t / 'tierA-positions.u64').write_bytes(b'\0' * 8)
            with self.assertRaises(SystemExit):
                hm.load(t, 'A')


if __name__ == '__main__':
    unittest.main()
