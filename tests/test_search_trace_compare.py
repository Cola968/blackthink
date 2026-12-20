import json
import tempfile
import unittest
from pathlib import Path

from tools.analyze_search_trace import first_divergence, load_events, root_move_summary


def event(**overrides):
    record = {
        "schema": 1, "run_id": "r", "iteration": 4, "node_id": 9,
        "position_key": "ab12", "path": ["e2e4", "e7e5"],
        "ply": 2, "depth": 6, "event": "move", "move": "g1f3",
        "rank": 3, "decision": "searched", "score": 22, "bound": "upper",
        "alpha": 20, "beta": 21, "reduction_initial": 2,
        "reduction_final": 1, "searched_depth": 4, "nodes_delta": 99,
        "tt": {"hit": False}
    }
    record.update(overrides)
    return record


class TraceCompareTests(unittest.TestCase):
    def test_alignment_ignores_run_local_node_id(self):
        left = event(node_id=7)
        right = event(node_id=99)
        self.assertIsNone(first_divergence([left], [right]))

    def test_reports_first_score_or_reduction_divergence_as_noncausal(self):
        left = [event(), event(node_id=10, path=["e2e4", "e7e5", "g1f3"], ply=3, depth=4)]
        right = [event(score=18), left[1]]
        result = first_divergence(left, right)
        self.assertEqual(result["signature"]["move"], "g1f3")
        self.assertIn("correlation only", result["interpretation"])

    def test_reports_move_rank_change(self):
        left = [event(rank=4)]
        right = [event(rank=2)]
        result = first_divergence(left, right)
        self.assertEqual(result["baseline"]["rank"], 4)
        self.assertEqual(result["candidate"]["rank"], 2)

    def test_root_order_is_sorted_by_rank(self):
        records = [event(ply=0, path=[], rank=2, move="d2d4"),
                   event(ply=0, path=[], rank=1, move="e2e4")]
        summary = root_move_summary(records, "d2d4")
        self.assertEqual(summary["4"]["ordered"], ["e2e4", "d2d4"])
        self.assertEqual(summary["4"]["reference_move"]["rank"], 2)

    def test_rejects_bad_schema_and_same_output_path(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.jsonl"
            path.write_text(json.dumps({"schema": 2}) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_events(path)


if __name__ == "__main__":
    unittest.main()
