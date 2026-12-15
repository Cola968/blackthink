import unittest

from n6_iteration_transition import find_transitions


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.verdicts = {"13": {"acceptable": ["b7g7"], "gross": ["f5g7"]}}
        self.rows = [
            {"run_id": "13-H512-25k", "case_id": "13", "net": "H512", "budget": 25000,
             "depth": 6, "nodes": 10000, "bestmove": "b7g7", "score": {"cp": 551},
             "pv": ["b7g7", "e8d7"], "completed": True},
            {"run_id": "13-H512-25k", "case_id": "13", "net": "H512", "budget": 25000,
             "depth": 7, "nodes": 17082, "bestmove": "f5g7", "score": {"cp": 361},
             "pv": ["f5g7", "e8d7"], "completed": True},
        ]

    def test_detects_completed_transition_and_joins_exact_root_key(self):
        root = [{"run_id": "13-H512-25k", "depth": 7, "move": "f5g7",
                 "order": 4, "nodes": 2048, "lmr": 2, "pvs_researches": 1}]
        got = find_transitions(self.rows, self.verdicts, root)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["transition"]["from"]["bestmove"], "b7g7")
        self.assertEqual(got[0]["transition"]["to"]["bestmove"], "f5g7")
        self.assertEqual(got[0]["transition"]["to"]["root_event"][0]["lmr"], 2)
        self.assertEqual(got[0]["causal_status"], "not_established")

    def test_unknown_move_is_never_called_gross(self):
        rows = [dict(self.rows[0]), dict(self.rows[1], bestmove="e6c4")]
        self.assertEqual(find_transitions(rows, self.verdicts), [])

    def test_incomplete_iteration_is_rejected(self):
        rows = [dict(self.rows[0], completed=False)]
        with self.assertRaisesRegex(ValueError, "explicitly completed"):
            find_transitions(rows, self.verdicts)

    def test_mixed_context_is_rejected(self):
        rows = [dict(self.rows[0]), dict(self.rows[1], budget=100000)]
        with self.assertRaisesRegex(ValueError, "mixed case/net/budget"):
            find_transitions(rows, self.verdicts)


if __name__ == "__main__":
    unittest.main()

