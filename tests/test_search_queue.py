import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).parents[1] / "tools" / "search_queue.py"
spec = importlib.util.spec_from_file_location("n6_search_queue", MODULE)
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)


class SearchQueueTests(unittest.TestCase):
    def test_time_candidates_are_separate(self):
        self.assertEqual(set(queue.expand(["TIME"])), {"NodeTM", "TM07"})
        with self.assertRaisesRegex(ValueError, "clock-management"):
            queue.validate_mode(["NodeTM"], 10_000)
        with self.assertRaisesRegex(ValueError, "clock-management"):
            queue.validate_mode(["TM07=1"], 10_000)
        queue.validate_mode(["NodeTM"], None)

    def test_uci_option_preflight_rejects_unknown_and_out_of_range(self):
        output = """id name FakeEngine
option name Hash type spin default 16 min 1 max 4096
option name Ponder type check default false
option name EvalFile type string default
option name IIR type spin default 0 min 0 max 1
option name CorrHist type spin default 0 min 0 max 1
option name CorrMinor type spin default 0 min 0 max 1
option name CorrMajor type spin default 0 min 0 max 1
option name CorrCont2 type spin default 0 min 0 max 1
uciok
"""
        specs = queue.parse_uci_options(output)
        queue.validate_uci_assignments(
            specs, ["Hash=64", "Ponder=false", "EvalFile=net.bnn", "IIR=1"]
        )
        with self.assertRaisesRegex(ValueError, "does not declare"):
            queue.validate_uci_assignments(specs, ["DiagNoTTCut=1"])
        with self.assertRaisesRegex(ValueError, "outside"):
            queue.validate_uci_assignments(specs, ["Hash=99999"])
        with self.assertRaisesRegex(ValueError, "exact advertised spelling"):
            queue.validate_uci_assignments(specs, ["hash=64"])
        for dimension in ("CorrMinor", "CorrMajor", "CorrCont2"):
            with self.subTest(dimension=dimension):
                with self.assertRaisesRegex(ValueError, "require CorrHist=1"):
                    queue.validate_uci_assignments(specs, [f"{dimension}=1"])
                queue.validate_uci_assignments(specs, ["CorrHist=1", f"{dimension}=1"])
        with self.assertRaisesRegex(ValueError, "uciok"):
            queue.parse_uci_options("id name Incomplete")

    def test_unused_correction_exclusion_option_is_not_advertised(self):
        uci_source = MODULE.parents[1] / "src" / "uci.cpp"
        self.assertNotIn('"CorrExcl"', uci_source.read_text(encoding="utf-8"))

    def test_history_dependencies_are_pinned(self):
        self.assertIn("HistGravity=1", queue.opts_of("Cont"))
        self.assertIn("ContHist=1", queue.opts_of("Cont4"))
        self.assertIn("ContHist4=1", queue.opts_of("Cont4"))
        self.assertIn("HistGravity=1", queue.opts_of("LmrHist"))
        self.assertEqual(queue.opts_of("CorrHist"), ["CorrHist=1"])
        self.assertEqual(queue.opts_of("CorrMinorOnCorrHist"), ["CorrHist=1", "CorrMinor=1"])
        self.assertEqual(queue.opts_of("CorrMajorOnCorrHist"), ["CorrHist=1", "CorrMajor=1"])
        self.assertEqual(queue.opts_of("CorrCont2OnCorrHist"), ["CorrHist=1", "CorrCont2=1"])


if __name__ == "__main__":
    unittest.main()

