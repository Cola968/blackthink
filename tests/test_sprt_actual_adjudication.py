import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import chess
from sprt import adjudicate_position, valid_adjudication_state, ADJUDICATION_VERSION

class AdjudicationTests(unittest.TestCase):
    def test_prospective_repetition_is_not_terminal(self):
        b=chess.Board()
        for move in ('g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1').split():b.push_uci(move)
        self.assertTrue(b.can_claim_threefold_repetition())
        self.assertFalse(b.is_repetition(3))
        self.assertIsNone(adjudicate_position(b))
        b.push_uci('f6g8')
        self.assertEqual(adjudicate_position(b).termination,chess.Termination.THREEFOLD_REPETITION)

    def test_prospective_50_move_is_not_terminal(self):
        b=chess.Board('8/6K1/8/4k3/1Q3n2/8/8/8 w - - 99 120')
        self.assertTrue(b.can_claim_fifty_moves())
        self.assertIsNone(adjudicate_position(b))
        b.push_uci('b4e1')
        self.assertEqual(adjudicate_position(b).termination,chess.Termination.FIFTY_MOVES)

    def test_mate_precedes_fifty_move(self):
        b=chess.Board('7k/6Q1/6K1/8/8/8/8/8 b - - 100 50')
        self.assertEqual(adjudicate_position(b).termination,chess.Termination.CHECKMATE)

    def test_legacy_state_rejected(self):
        self.assertTrue(valid_adjudication_state({}))
        self.assertFalse(valid_adjudication_state({0: {"idx":0}}))
        self.assertFalse(valid_adjudication_state({0: {"adjudication":"old"}}))
        self.assertTrue(valid_adjudication_state({0: {"adjudication":ADJUDICATION_VERSION}}))

if __name__=='__main__': unittest.main()
