import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml
from engine_preflight import check_engine


@unittest.skipUnless(os.getenv("BT_ENGINE"), "BT_ENGINE must point to a real Blackthink binary")
class EnginePreflightTests(unittest.TestCase):
    def setup_config(self, root, options=None, binary=None):
        p = Path(binary or os.environ["BT_ENGINE"]).resolve()
        config = {"token": "dummy-offline-secret", "engine": {
            "dir": str(p.parent), "name": p.name, "protocol": "uci",
            "uci_options": options or {"Hash": 16}}}
        (root/"config.yml").write_text(yaml.safe_dump(config))

    def test_real_blackthink_both_colours(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.setup_config(root)
            check_engine(root)

    def test_unsupported_option(self):
        import chess.engine
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.setup_config(root, {"UnsupportedBlackthinkOption": 1})
            with self.assertRaises(chess.engine.EngineError):
                check_engine(root)

    def test_missing_binary_does_not_launch_online_client(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.setup_config(root, binary=root/"missing.exe")
            (root/"lichess-bot.py").write_text("from pathlib import Path\nPath('client-started').touch()\n")
            logs = root/"logs"
            logs.mkdir()
            (logs/"supervisor-state.json").write_text('{"failures":0,"not_before":0}')
            p = subprocess.run([sys.executable, str(Path(__file__).with_name("supervise_bot.py")),
                                "--bot-root", str(root), "--log-dir", str(logs), "--engine-preflight"],
                               env={**os.environ,"LICHESS_BOT_TOKEN":"dummy-offline-secret"},
                               capture_output=True, timeout=10)
            self.assertEqual(p.returncode, 5)
            self.assertFalse((root/"client-started").exists())
            log = (logs/"supervisor.log").read_text()
            self.assertIn("Offline UCI preflight failed: FileNotFoundError", log)
            self.assertNotIn("dummy-offline-secret", log)


if __name__ == "__main__":
    unittest.main()
