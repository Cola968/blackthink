import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml
from challenge_clock import update_config, widen_challenge


class ChallengeClockTests(unittest.TestCase):
    def fixture(self):
        return {"token": "dummy-local-secret", "engine": {"name": "blackthink.exe"},
                "challenge": {"concurrency": 1, "min_base": 180, "max_base": 1800,
                              "min_increment": 0, "max_increment": 10,
                              "time_controls": ["blitz", "rapid"], "modes": ["rated", "casual"],
                              "variants": ["standard"], "block_list": ["test-user"]},
                "matchmaking": {"allow_matchmaking": False}}

    def test_reproduce_and_allow_1_plus_13(self):
        original = self.fixture()
        config = copy.deepcopy(original)
        self.assertEqual(widen_challenge(config), ["min_base", "max_increment"])
        c = config["challenge"]
        self.assertLessEqual(c["min_base"], 60)
        self.assertGreaterEqual(c["max_base"], 60)
        self.assertLessEqual(c["min_increment"], 13)
        self.assertGreaterEqual(c["max_increment"], 13)
        self.assertIn("rapid", c["time_controls"])
        self.assertIn("casual", c["modes"])
        original["challenge"].update(min_base=60, max_increment=13)
        self.assertEqual(config, original)
        self.assertEqual(widen_challenge(config), [])

    def test_preserve_already_wide_clock(self):
        config = self.fixture()
        config["challenge"].update(min_base=0, max_increment=180)
        before = copy.deepcopy(config)
        self.assertEqual(widen_challenge(config), [])
        self.assertEqual(config, before)

    def test_add_required_category_without_removing_existing(self):
        config = self.fixture()
        config["challenge"].update(time_controls=["blitz"], modes=["rated"])
        widen_challenge(config)
        self.assertEqual(config["challenge"]["time_controls"], ["blitz", "rapid"])
        self.assertEqual(config["challenge"]["modes"], ["rated", "casual"])

    def test_invalid_config_is_not_written(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.yml"
            config = self.fixture()
            config["challenge"]["max_increment"] = "invalid"
            data = yaml.safe_dump(config).encode()
            p.write_bytes(data)
            with self.assertRaises(ValueError):
                update_config(p)
            self.assertEqual(p.read_bytes(), data)
            self.assertEqual(list(Path(d).iterdir()), [p])

    def test_atomic_update_and_idempotence(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.yml"
            p.write_text(yaml.safe_dump(self.fixture()), encoding="utf-8")
            update_config(p)
            changed = p.read_bytes()
            self.assertEqual(update_config(p), [])
            self.assertEqual(p.read_bytes(), changed)
            self.assertEqual(list(Path(d).iterdir()), [p])

    def test_supervisor_configures_before_client_start(self):
        import json
        import time
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "config.yml").write_text(yaml.safe_dump(self.fixture()), encoding="utf-8")
            (root / "lichess-bot.py").write_text("""import pathlib, yaml
c = yaml.safe_load(pathlib.Path('config.yml').read_text())['challenge']
assert c['min_base'] <= 60 and c['max_increment'] >= 13
pathlib.Path('verified').touch()
print('401 Unauthorized', flush=True)
""", encoding="utf-8")
            logs = root / "logs"
            logs.mkdir()
            (logs / "supervisor-state.json").write_text(json.dumps({"failures": 0, "not_before": 0}))
            r = subprocess.run([sys.executable, str(Path(__file__).with_name("supervise_bot.py")),
                                "--bot-root", str(root), "--log-dir", str(logs), "--ensure-rapid-clock"],
                               env={**os.environ, "LICHESS_BOT_TOKEN": "dummy-local-secret"},
                               capture_output=True, text=True, timeout=10)
            self.assertEqual(r.returncode, 3)
            self.assertTrue((root / "verified").exists())
            log = (logs / "supervisor.log").read_text()
            self.assertIn("1+13 Rapid challenge clock configured", log)
            self.assertNotIn("dummy-local-secret", log)


if __name__ == "__main__":
    unittest.main()
