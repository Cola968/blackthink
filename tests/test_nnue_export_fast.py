"""Regression tests for the conservative fast replay and disposable dedup index."""
import random
import sys
import tempfile
import unittest
from pathlib import Path
import chess

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import nnue_data as d
from test_nnue_data import fixture

class FastExportTests(unittest.TestCase):
    def assert_walk(self, board, moves):
        tracker = d._ReplayClaims(board)
        for move in moves:
            self.assertEqual(tracker.outcome(board), board.outcome(claim_draw=True))
            board.push(move)
            tracker.pushed(board)
        self.assertEqual(tracker.outcome(board), board.outcome(claim_draw=True))

    def test_repetition_and_claim_next_move(self):
        board=chess.Board()
        moves=[chess.Move.from_uci(u) for u in ["g1f3","g8f6","f3g1","f6g8"]*4]
        self.assert_walk(board,moves)

    def test_fifty_move_precedence(self):
        for clock in (98,99,100,149,150):
            board=chess.Board(f"8/8/8/8/8/4k3/8/R3K3 w - - {clock} 100")
            self.assert_walk(board,[])

    def test_random_walks(self):
        rng=random.Random(9213)
        for _ in range(10):
            board=chess.Board()
            tracker=d._ReplayClaims(board)
            for _ in range(100):
                expected=board.outcome(claim_draw=True)
                self.assertEqual(tracker.outcome(board), expected)
                if expected is not None: break
                board.push(rng.choice(list(board.legal_moves)))
                tracker.pushed(board)

    def test_order_and_worker_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/"source"; c,_=fixture()
            d.atomic_text(source/"config.json",d.canonical(c))
            for i in range(48):
                _,g=fixture(i)
                d.atomic_text(d.game_path(source,i),d.canonical(g))
            a=d.export_dataset(source,root/"single",shards=2,workers=1)
            b=d.export_dataset(source,root/"multi",shards=2,workers=2)
            self.assertEqual(a,b)
            for f in a["files"]:
                self.assertEqual((root/"single"/f["file"]).read_bytes(),(root/"multi"/f["file"]).read_bytes())
            self.assertEqual(d.verify_dataset(root/"multi")["positions"],4)

if __name__=="__main__":
    unittest.main()
