import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from n4_milestone_pipeline import PrefixState, estimated_games, parse_notifications, scan_prefix


class N4MilestonePipelineTests(unittest.TestCase):
    def test_estimated_game_trigger_is_conservative(self):
        self.assertEqual(253_081, estimated_games(5_000_000, 22.72, 1.15))

    def test_prefix_reconciliation_ignores_gaps(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for idx in (0, 1, 3):
                (root / f"{idx:09d}.json").write_text("{}")
            self.assertEqual(2, scan_prefix(root))
            state = PrefixState(0)
            state.add([1, 3])
            self.assertEqual(0, state.get())
            state.add([0, 2])
            self.assertEqual(4, state.get())

    def test_windows_notification_parser_handles_add_and_rename(self):
        def rec(action, name, next_offset=0):
            encoded = name.encode("utf-16le")
            return (next_offset.to_bytes(4, "little") + action.to_bytes(4, "little") +
                    len(encoded).to_bytes(4, "little") + encoded)

        payload = rec(1, "000000007.json", 40) + rec(5, "000000009.json")
        self.assertEqual([7, 9], parse_notifications(payload))


if __name__ == "__main__":
    unittest.main()
