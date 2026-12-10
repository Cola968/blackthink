import random
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import chess
from sprt import PositionAdjudicator, adjudicate_position


def positions(seed=4242, games=30):
    rng = random.Random(seed)
    for _ in range(games):
        b = chess.Board()
        seq = []
        for _ in range(160):
            if adjudicate_position(b): break
            move = rng.choice(list(b.legal_moves))
            seq.append(move)
            b.push(move)
        yield seq


class TestTracker(unittest.TestCase):
    def compare(self, board, moves):
        t = PositionAdjudicator(board)
        self.assertEqual(t.outcome(board), adjudicate_position(board))
        for move in moves:
            board.push(move)
            t.record(board)
            self.assertEqual(t.outcome(board), adjudicate_position(board))

    def test_random_games(self):
        for seq in positions():
            self.compare(chess.Board(), seq)

    def test_prospective_vs_actual(self):
        b = chess.Board()
        seq = [chess.Move.from_uci(m) for m in
               ("g1f3 g8f6 f3g1 f6g8 "*2).split()]
        self.compare(b, seq)
        self.assertTrue(b.is_repetition(3))
        self.assertIsNotNone(adjudicate_position(b))

    def test_thresholds(self):
        for hm in (98, 99, 100, 149, 150):
            self.compare(chess.Board(f"4k3/8/8/8/8/8/8/R3K3 w - - {hm} 1"),
                         [chess.Move.from_uci("a1a2")])

    def test_en_passant_rights(self):
        self.compare(chess.Board(), [chess.Move.from_uci(m) for m in
            "e2e4 a7a6 e4e5 d7d5 e5d6".split()])
        legal = chess.Board("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1")
        illegal = chess.Board("4r1k1/8/8/3pP3/8/8/8/4K3 w - d6 0 1")
        self.assertIsNotNone(PositionAdjudicator.key(legal)[-1])
        self.assertIsNone(PositionAdjudicator.key(illegal)[-1])

    def test_terminal_positions(self):
        for fen in ("7k/6Q1/6K1/8/8/8/8/8 b - - 100 1",
                    "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1",
                    "4k3/8/8/8/8/8/8/4K3 w - - 0 1"):
            self.compare(chess.Board(fen), [])


if __name__ == "__main__":
    unittest.main()
