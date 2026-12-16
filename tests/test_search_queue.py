import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).parents[1] / "tools" / "search_queue.py"
spec = importlib.util.spec_from_file_location("n6_search_queue", MODULE)
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)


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
        self.assertIn("ContHist=1", queue.opts_of("Cont4"))
        self.assertIn("ContHist4=1", queue.opts_of("Cont4"))
        self.assertIn("HistGravity=1", queue.opts_of("LmrHist"))
        self.assertEqual(queue.opts_of("CorrHist"), ["CorrHist=1"])


if __name__ == "__main__":
    unittest.main()

