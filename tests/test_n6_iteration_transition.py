import unittest

from n6_iteration_transition import find_transitions, parse_uci_log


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

    def test_raw_uci_requires_explicit_completed_roottrace_and_preserves_metrics(self):
        log = """info string roottrace begin depth 6
info string roottrace end move b7g7 index 0 r 0 nodes 10000 spent 9000 stop 0
info string roottrace attempt depth 6 status complete
info depth 6 seldepth 8 score cp 551 nodes 10000 nps 800000 pv b7g7 e8d7
info string roottrace begin depth 7
info string roottrace end move f5g7 index 2 r 3 nodes 25000 spent 15000 stop 0
info string roottrace attempt depth 7 status complete
info depth 7 seldepth 10 score cp 361 nodes 25000 nps 750000 pv f5g7 e8d7
info string roottrace begin depth 8
info string roottrace attempt depth 8 status stop
info depth 8 seldepth 11 score cp 100 nodes 30000 pv b7g7 e8d7
"""
        rows, events = parse_uci_log(log, run_id="run", case_id="13", net="H512", budget=25000)
        self.assertEqual([r["depth"] for r in rows], [6, 7])
        self.assertEqual(rows[1]["score"], {"cp": 361})
        self.assertEqual(rows[1]["nodes"], 25000)
        self.assertEqual(events[1]["r"], 3)
        self.assertEqual(events[1]["move"], "f5g7")


if __name__ == "__main__":
    unittest.main()

