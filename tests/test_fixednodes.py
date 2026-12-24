"""Fixed-node mode must never turn wall time into chess forfeits."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

import chess
import chess.engine

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import sprt


class FixedNodes(unittest.TestCase):
    def test_equal_node_limit_no_clock(self):
        for cand_white in (True, False):
            engine = Mock()
            engine.play.return_value = chess.engine.PlayResult(chess.Move.from_uci("d8h4"), None)
            _, result, reason, forfeiter = sprt.play(
                {"candidate": engine, "baseline": engine}, cand_white,
                "f2f3 e7e5 g2g4", 0, 0, nodes=5000)
            limit = engine.play.call_args.args[1]
            self.assertEqual(limit.nodes, 5000)
            self.assertIsNone(limit.white_clock)
            self.assertIsNone(limit.black_clock)
            self.assertEqual((result, reason, forfeiter), ("0-1", "checkmate", None))

    @unittest.skipUnless(os.environ.get("BT_ENGINE"), "real UCI engine not provided")
    def test_real_pair_resume_and_mode_rejection(self):
        engine = os.environ["BT_ENGINE"]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            openings = root / "openings.txt"
            openings.write_text("f2f3 e7e5 g2g4\n", encoding="utf-8")
            state, pgn = root / "state.jsonl", root / "games.pgn"
            cmd = [sys.executable, str(ROOT / "tools/sprt.py"), "--candidate", engine,
                   "--baseline", engine, "--openings", str(openings), "--concurrency", "1",
                   "--max-pairs", "1", "--state", str(state), "--pgn", str(pgn), "--no-sprt-stop"]
            first = subprocess.run(cmd + ["--nodes", "500"], capture_output=True, text=True, timeout=30, check=True)
            self.assertIn("nodes 500 per move", first.stdout)
            record = json.loads(state.read_text())
            self.assertEqual(record["nodes"], 500)
            self.assertEqual(record["forfeits"], [])
            self.assertEqual(record["game_points"], [0.0, 1.0])
            self.assertEqual(pgn.read_text().count('[NodeLimit "500"]'), 2)
            before = state.read_bytes()
            resumed = subprocess.run(cmd + ["--nodes", "500"], capture_output=True, text=True, timeout=30, check=True)
            self.assertIn("resumed 1 finished pairs", resumed.stdout)
            for mode in (["--nodes", "1000"], ["--tc", "3+0.03"], ["--nodes", "0"]):
                result = subprocess.run(cmd + mode, capture_output=True, text=True, timeout=30)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(state.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
