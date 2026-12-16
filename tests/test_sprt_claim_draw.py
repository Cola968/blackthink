import importlib.util
import unittest
from pathlib import Path

import chess

MODULE = Path(__file__).parents[1] / "tools" / "sprt.py"
spec = importlib.util.spec_from_file_location("sprt_runner", MODULE)
sprt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sprt)


class ClaimDrawTests(unittest.TestCase):
    def test_claimable_50_move_draw_is_disabled_when_requested(self):
        board = chess.Board("8/8/8/8/8/2k5/5R2/6K1 w - - 100 51")
        self.assertTrue(board.is_valid())
        self.assertIsNotNone(sprt.terminal_outcome(board, claim_draw=True))
        self.assertIsNone(sprt.terminal_outcome(board, claim_draw=False))


if __name__ == "__main__":
    unittest.main()
