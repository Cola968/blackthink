import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import lichess_diagnosis as diagnosis  # noqa: E402


class LichessDiagnosisTests(unittest.TestCase):
    def test_completed_results_terminations_clocks_and_eval_annotations(self):
        pgn = '''[Event "fixture"]
[White "Blackthink"]
[Black "Opponent"]
[Result "1-0"]
[Termination "Normal"]
[TimeControl "60+1"]

1. e4 {[%clk 0:00:58] [%eval +0.3]} e5 {[%clk 0:00:57] [%eval +0.1]} 2. Bc4 {[%clk 0:00:56] [%eval +0.1]} Nc6 {[%clk 0:00:56] [%eval +0.3]} 3. Qh5 {[%clk 0:00:55] [%eval +0.2]} Nf6 {[%clk 0:00:55] [%eval +0.4]} 4. Qxf7# {[%clk 0:00:54] [%eval #1]} 1-0
'''
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.pgn"
            path.write_text(pgn, encoding="utf-8")
            result = diagnosis.analyze_pgns(Path(temp), limit=10)
        self.assertEqual(result["completed_games"], 1)
        self.assertEqual(result["outcomes_blackthink"], {"win": 1})
        self.assertEqual(result["terminations"], {"checkmate": 1})
        self.assertEqual(result["eval_annotation_positions"], 7)
        self.assertEqual(result["blackthink_elapsed_per_move_seconds"]["count"], 4)
        self.assertEqual(result["blackthink_elapsed_per_move_seconds"]["median"], 2.0)
        self.assertEqual(result["pgn_parse_errors"], 0)

    def test_time_forfeit_and_unfinished_game_are_not_mislabeled(self):
        forfeited = '''[Event "fixture"]
[White "Opponent"]
[Black "Blackthink"]
[Result "0-1"]
[Termination "Time forfeit"]
[TimeControl "120+1"]

1. e4 0-1
'''
        unfinished = '''[Event "fixture"]
[White "Blackthink"]
[Black "Opponent"]
[Result "*"]

1. d4 *
'''
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "finished.pgn").write_text(forfeited, encoding="utf-8")
            (root / "unfinished.pgn").write_text(unfinished, encoding="utf-8")
            result = diagnosis.analyze_pgns(root, limit=10)
        self.assertEqual(result["completed_games"], 1)
        self.assertEqual(result["incomplete_or_unfinished_files"], 1)
        self.assertEqual(result["terminations"], {"time_forfeit": 1})
        self.assertEqual(result["outcomes_blackthink"], {"win": 1})

    def test_adverse_eval_jump_is_only_a_triage_signal(self):
        pgn = '''[Event "fixture"]
[White "Opponent"]
[Black "Blackthink"]
[Result "0-1"]
[Termination "Normal"]
[TimeControl "60+0"]

1. e4 {[%eval +0.0]} e5 {[%eval +4.0]} 0-1
'''
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.pgn"
            path.write_text(pgn, encoding="utf-8")
            result = diagnosis.analyze_pgns(Path(temp), limit=10)
        self.assertEqual(result["candidate_adverse_eval_jumps_ge_300cp"], 1)
        self.assertIn("not proven blunders", result["eval_annotation_caveat"])

    def test_compact_engine_log_metrics_and_network_events(self):
        log = """2026-12-11 10:00:00 INFO Searching for wtime 5000
2026-12-11 10:00:01 INFO Depth: 10
2026-12-11 10:00:01 INFO Nodes: 1.2M
2026-12-11 10:00:01 INFO Speed: 400Knps
2026-12-11 10:00:02 requests.exceptions.ReadTimeout: Read timed out
2026-12-11 10:00:03 DEBUG engine.py process_exited during clean shutdown
"""
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "engine.log"
            path.write_text(log, encoding="utf-8")
            result = diagnosis.analyze_log(path)
        self.assertEqual(result["search_start_records"], 1)
        self.assertEqual(result["depth_updates"]["median"], 10)
        self.assertEqual(result["nps_updates"]["median"], 400_000)
        self.assertEqual(result["network_or_engine_log_events"], {"read_timeout": 1})


if __name__ == "__main__":
    diagnosis.lower_priority()
    unittest.main()
