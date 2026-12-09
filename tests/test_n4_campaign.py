import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
from n4_campaign import atomic_text, campaign_lock, extended_game_count  # noqa: E402


class N4CampaignControllerTests(unittest.TestCase):
    def test_atomic_text_and_deterministic_target_extension(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "state" / "range.json"
            atomic_text(p, '{"games": 10}\n')
            self.assertEqual(p.read_text(encoding="utf-8"), '{"games": 10}\n')
        self.assertEqual(extended_game_count(1000, 1000, 100), 100)
        self.assertGreater(extended_game_count(25000, 20000, 1000), 1000)
        self.assertEqual(extended_game_count(25000, 0, 1000), 2000)

    def test_duplicate_campaign_owner_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            child = Path(d) / "child.py"
            child.write_text(
                "import sys; from pathlib import Path; "
                f"sys.path.insert(0, {str(TOOLS)!r}); "
                "from n4_campaign import campaign_lock\n"
                f"with campaign_lock(Path({str(d)!r})):\n    pass\n",
                encoding="utf-8",
            )
            with campaign_lock(Path(d)):
                result = subprocess.run([sys.executable, str(child)], capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("already has an owner", result.stderr)

    def test_status_is_read_only_for_artifacts(self):
        with tempfile.TemporaryDirectory() as d:
            proc = subprocess.run([sys.executable, str(TOOLS / "n4_campaign.py"), "--root", d, "--status"],
                                  capture_output=True, text=True, timeout=10)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn('"games": 0', proc.stdout)
            self.assertIn('"packed_positions": null', proc.stdout)
            self.assertFalse((Path(d) / "campaign-config.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
