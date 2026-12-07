#!/usr/bin/env python3
import random
from pathlib import Path
import sys
import unittest
import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import nnue_features as f


class FeatureTests(unittest.TestCase):
    def test_index_bijection(self):
        for perspective in (chess.WHITE, chess.BLACK):
            values = {f.feature_index(chess.Piece(t, c), sq, perspective)
                      for c in (chess.WHITE, chess.BLACK)
                      for t in chess.PIECE_TYPES for sq in chess.SQUARES}
            self.assertEqual(values, set(range(768)))

    def test_perspective_symmetry(self):
        board = chess.Board()
        self.assertEqual(f.encode(board, chess.WHITE), f.encode(board, chess.BLACK))
        for move in ("e2e4", "c7c5", "g1f3", "d7d6"):
            board.push_uci(move)
        self.assertEqual(f.encode(board, chess.WHITE), f.encode(board.mirror(), chess.BLACK))
        self.assertEqual(f.encode_fen(board.fen())[0], f.encode(board, board.turn))

    def compare(self, board, move):
        after = board.copy()
        after.push(move)
        for pov in (chess.WHITE, chess.BLACK):
            before = set(f.encode(board, pov))
            removed, added = f.delta(board, move, pov)
            self.assertTrue(set(removed) <= before)
            self.assertEqual((before - set(removed)) | set(added), set(f.encode(after, pov)))

    def test_special_moves(self):
        cases = [
            ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1", 2, 2),
            ("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1", "e8c8", 2, 2),
            ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6", 2, 1),
            ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q", 1, 1),
            ("1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7b8n", 2, 1),
        ]
        for fen, uci, nr, na in cases:
            b = chess.Board(fen)
            mv = b.parse_uci(uci)
            self.compare(b, mv)
            r, a = f.delta(b, mv, chess.WHITE)
            self.assertEqual((len(r), len(a)), (nr, na))

    def test_random_game_replay(self):
        rng = random.Random(51)
        count = 0
        for _ in range(10):
            board = chess.Board()
            for _ in range(60):
                if board.is_game_over():
                    break
                move = rng.choice(sorted(board.legal_moves, key=lambda m: m.uci()))
                self.compare(board, move)
                board.push(move)
                count += 1
        self.assertGreater(count, 400)

    def test_invalid_position(self):
        with self.assertRaises(ValueError):
            f.encode(chess.Board(None), chess.WHITE)
        with self.assertRaises(ValueError):
            f.delta(chess.Board(), chess.Move.from_uci("e2e5"), chess.WHITE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
