"""Studio monitor tests. Run: python -m unittest discover -s tests -p test_studio.py"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("studio", Path(__file__).resolve().parents[1] / "tools/studio.py")
studio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(studio)


class StudioTests(unittest.TestCase):
    def test_training_ignores_partial_and_nonfinite(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "train.jsonl"
            p.write_text('{"step":1,"loss":0.5}\n{"step":2,"loss":NaN}\n{"step":3,"loss":0.3}', encoding="utf-8")
            self.assertEqual(studio.training_samples(p), [{"step":1,"loss":0.5}, {"step":2}])
            self.assertEqual(studio.training_samples(None), [])

    def test_only_final_matches(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            raw = "pairs 80 games 161 W/D/L 88/51/22 Elo +149.8 [+107.8, +196.3]"
            (p / "A_s3_vs_v02.txt").write_text(raw)
            self.assertEqual(studio.completed_matches(p), [])
            (p / "A_s3_vs_v02.txt").write_text(raw + "\nfinal: pairs 100 games 200 W/D/L 108/60/32 Elo +139.0 [+101.0, +180.4]\nverdict: H1 accepted (PASS)   wall time 554 s\n")
            result = studio.completed_matches(p)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["elo"], 139.0)
            self.assertEqual(result[0]["games"], 200)

    def test_snapshot(self):
        s = studio.State()
        s.update(moves=["e4"], status="playing")
        self.assertEqual(s.snapshot()["moves"], ["e4"])
        self.assertEqual(s.snapshot()["result"], "*")

    def test_real_uci_score_conversion(self):
        try:
            import chess
            import chess.engine
        except ImportError:
            self.skipTest("optional python-chess not installed")
        board = chess.Board()
        board.push_uci("e2e4")
        r = studio.search_metrics(board, {"score": chess.engine.PovScore(chess.engine.Cp(30), chess.BLACK), "lowerbound":True, "depth":5, "pv":[chess.Move.from_uci("e7e5")]})
        self.assertEqual(r["cp"], -30)
        self.assertEqual(r["bound"], "upper")
        self.assertIn("e5", r["pv"])


if __name__ == "__main__":
    unittest.main()
