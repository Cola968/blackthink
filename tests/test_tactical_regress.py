import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import chess
from mine_tactical_regress import tactical_case,mates_in_one,winning_in_two,epd

class Tactical(unittest.TestCase):
    def test_exact_own_mate_two(self):
        b=chess.Board("8/6q1/8/5K2/2b5/5k2/8/8 b - - 11 74")
        original=b.fen()
        self.assertEqual(mates_in_one(b),[])
        hit=tactical_case(b,b.parse_san("Qf7+"),True)
        self.assertEqual(hit[0],"missed-mate2")
        self.assertEqual([b.san(m) for m in hit[1]],["Qh6"])
        self.assertTrue(winning_in_two(b,b.parse_san("Qh6")))
        self.assertIsNone(tactical_case(b,b.parse_san("Qh6"),True))
        self.assertEqual(b.fen(),original)
    def test_mate_one_and_terminal_guard(self):
        b=chess.Board()
        for m in ("f2f3","e7e5","g2g4"):b.push_uci(m)
        hit=tactical_case(b,b.parse_uci("a7a6"))
        self.assertEqual(hit[0],"missed-mate1")
        self.assertIn(b.parse_uci("d8h4"),hit[1])
        self.assertIsNone(tactical_case(b,b.parse_uci("d8h4")))
        b.push_uci("d8h4")
        self.assertEqual(mates_in_one(b),[])
if __name__=="__main__":unittest.main()
