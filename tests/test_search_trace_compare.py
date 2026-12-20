import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.analyze_search_trace import (first_divergence, load_events,
                                        root_move_summary, root_position_keys, unmatched_signature_count, validate_output_path)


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
        self.assertIsNone(first_divergence([event(node_id=7)], [event(node_id=99)]))

    def test_score_or_reduction_divergence_is_noncausal(self):
        left = [event(), event(node_id=10, path=["e2e4", "e7e5", "g1f3"], ply=3, depth=4)]
        right = [event(score=18), left[1]]
        result = first_divergence(left, right)
        self.assertEqual(result["signature"]["move"], "g1f3")
        self.assertIn("correlation only", result["interpretation"])

    def test_reports_first_divergence_in_trace_order(self):
        early = event(path=["e2e4"], ply=1, move="e7e5")
        late = event(path=["d2d4"], ply=1, move="d7d5", score=3)
        result = first_divergence([early, late], [early, event(path=["d2d4"], ply=1, move="d7d5", score=4)])
        self.assertEqual(result["baseline"]["path"], ["d2d4"])

    def test_preserves_duplicate_signature_occurrences(self):
        left = [event(score=10), event(score=20)]
        right = [event(score=10, node_id=99), event(score=21, node_id=100)]
        result = first_divergence(left, right)
        self.assertEqual(result["baseline"]["score"], 20)
        self.assertEqual(result["candidate"]["score"], 21)

    def test_reports_missing_candidate_event(self):
        result = first_divergence([event(), event(path=["e2e4"], ply=1)],
                                  [event()])
        self.assertEqual(result["kind"], "missing_in_candidate")

    def test_counts_duplicate_signature_multiplicity(self):
        left = [event(), event(node_id=10)]
        self.assertEqual(unmatched_signature_count(left, [event()]), 1)
        self.assertEqual(unmatched_signature_count([event()], left), 0)

    def test_reports_move_rank_change(self):
        result = first_divergence([event(rank=4)], [event(rank=2)])
        self.assertEqual(result["baseline"]["rank"], 4)
        self.assertEqual(result["candidate"]["rank"], 2)

    def test_root_identity_requires_unique_empty_path_event(self):
        same = [event(ply=0, path=[], position_key="root-a", move="e2e4")]
        self.assertEqual(root_position_keys(same), ["root-a"])
        nested_only = [event(ply=1, path=["e2e4"], position_key="child")]
        self.assertEqual(root_position_keys(nested_only), [])
        ambiguous = same + [event(ply=0, path=[], position_key="root-b", move="d2d4")]
        self.assertEqual(root_position_keys(ambiguous), ["root-a", "root-b"])

    def test_root_order_is_sorted_by_rank(self):
        records = [event(ply=0, path=[], rank=2, move="d2d4"),
                   event(ply=0, path=[], rank=1, move="e2e4")]
        summary = root_move_summary(records, "d2d4")
        self.assertEqual(summary["4"]["ordered"], ["e2e4", "d2d4"])
        self.assertEqual(summary["4"]["reference_move"]["rank"], 2)

    def test_rejects_bad_schema_and_non_object(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.jsonl"
            path.write_text(json.dumps({"schema": 2}) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_events(path)
            path.write_text("[]\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_events(path)

    def test_rejects_boolean_schema_version(self):
        # In Python, True == 1; schema validation must still require an integer token.
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.jsonl"
            path.write_text(json.dumps(event(schema=True)) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "schema"):
                load_events(path)

    def test_enforces_record_cap(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.jsonl"
            path.write_text(json.dumps(event()) + "\n" + json.dumps(event(node_id=10)) + "\n",
                            encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exceeds record limit"):
                load_events(path, limit=1)

    def test_enforces_byte_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.jsonl"
            path.write_text(json.dumps(event()) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exceeds byte limit"):
                load_events(path, max_bytes=1)

    def test_enforces_line_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "trace.jsonl"
            path.write_text(json.dumps(event()) + " " * 65536 + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "record exceeds line limit"):
                load_events(path)

    def test_refuses_to_overwrite_input_trace(self):
        with tempfile.TemporaryDirectory() as temp:
            baseline = Path(temp) / "base.jsonl"
            candidate = Path(temp) / "candidate.jsonl"
            output = Path(temp) / "result.json"
            with self.assertRaisesRegex(ValueError, "must not overwrite"):
                validate_output_path(baseline, candidate, baseline)
            validate_output_path(baseline, candidate, output)


if __name__ == "__main__":
    unittest.main()
