import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).parents[1] / "tools" / "search_queue.py"
spec = importlib.util.spec_from_file_location("n6_search_queue", MODULE)
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)


def fake_uci(extra=()):
    lines = [
        "uciok",
        "option name EvalFile type string default <empty>",
        "option name Hash type spin default 16 min 1 max 4096",
        "option name Threads type spin default 1 min 1 max 64",
        "option name Move Overhead type spin default 30 min 0 max 5000",
        "option name Ponder type check default false",
    ]
    options = set()
    for candidate in queue.CANDIDATES.values():
        for setting in candidate:
            name = setting.split("=", 1)[0]
            if name != "ContHist4":  # absent from frozen RC1 UCI; add only when explicitly requested
                options.add(name)
    options.update(extra)
    for name in sorted(options):
        if name in {"HistGravity", "ContHist", "LmrHist", "CorrHist", "LmrAdapt", "NodeTM", "TM07",
                    "ThreatFutility", "ThreatLMR", "ThreatOrdering", "GuardKingPressure",
                    "GuardRootLMR", "Futility", "SEEPrune", "ContHist4"}:
            lines.append(f"option name {name} type spin default 0 min 0 max 1")
        elif name == "SoftTimePct":
            lines.append("option name SoftTimePct type spin default 50 min 25 max 125")
        elif name == "RFPMargin":
            lines.append("option name RFPMargin type spin default 80 min 0 max 400")
        elif name == "RFPDepth":
            lines.append("option name RFPDepth type spin default 6 min 0 max 12")
        elif name == "NMPBase":
            lines.append("option name NMPBase type spin default 3 min 1 max 8")
        elif name == "NMPDiv":
            lines.append("option name NMPDiv type spin default 6 min 1 max 32")
        elif name == "NMPMinDepth":
            lines.append("option name NMPMinDepth type spin default 3 min 2 max 12")
        elif name == "LMRBase":
            lines.append("option name LMRBase type spin default 75 min 0 max 300")
        elif name == "LMRDiv":
            lines.append("option name LMRDiv type spin default 225 min 50 max 600")
        elif name == "AspDelta":
            lines.append("option name AspDelta type spin default 25 min 5 max 200")
    return "\n".join(lines)


class SearchQueueTests(unittest.TestCase):
    def test_time_candidates_are_separate(self):
        self.assertEqual(set(queue.expand(["TIME"])), {"NodeTM", "TM07", "SoftTimePct75", "SoftTimePct100"})
        with self.assertRaisesRegex(ValueError, "clock-management"):
            queue.validate_mode(["NodeTM"], 10_000)
        with self.assertRaisesRegex(ValueError, "clock-management"):
            queue.validate_mode(["TM07=1"], 10_000)
        queue.validate_mode(["NodeTM"], None)
        with self.assertRaisesRegex(ValueError, "clock-management"):
            queue.validate_mode(["SoftTimePct100"], 10_000)
        queue.validate_mode(["SoftTimePct100"], None)

    def test_history_dependencies_are_pinned(self):
        self.assertIn("HistGravity=1", queue.opts_of("Cont"))
        self.assertIn("ContHist=1", queue.opts_of("Cont"))
        self.assertIn("HistGravity=1", queue.opts_of("LmrHist"))
        self.assertEqual(queue.opts_of("CorrHist"), ["CorrHist=1"])

    def test_unsupported_cont4_candidate_is_not_queued(self):
        with self.assertRaises(SystemExit):
            queue.expand(["Cont4"])

    def test_uci_preflight_accepts_supported_options(self):
        queue.validate_uci_options(fake_uci(), ["Cont", "SoftTimePct75"])

    def test_uci_preflight_rejects_silently_ignored_cont4_option(self):
        with self.assertRaisesRegex(ValueError, "ContHist4"):
            queue.validate_uci_options(fake_uci(), ["HistGravity=1+ContHist=1+ContHist4=1"])

    def test_uci_preflight_rejects_values_outside_engine_range(self):
        with self.assertRaisesRegex(ValueError, "outside.*range"):
            queue.validate_uci_options(fake_uci(), ["LMRBase=999"])

    def test_uci_preflight_rejects_missing_handshake(self):
        with self.assertRaisesRegex(ValueError, "uciok"):
            queue.validate_uci_options(fake_uci().replace("uciok\n", ""), ["Cont"])


if __name__ == "__main__":
    unittest.main()
