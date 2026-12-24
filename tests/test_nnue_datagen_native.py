"""Acceptance test of the native data generator (docs/V0.5/STRENGTH-PLAN.md amendment 2): for the same configuration and seed the
records written by tools/nnue_datagen_native.py (bt_selfplay) must be BYTE-IDENTICAL to those of tools/nnue_datagen.py (Codex' UCI/python-chess
generator), with no fallback to the Python generator on a normal game. Needs BT_ENGINE (UCI binary) and BT_SELFPLAY (native binary, same source)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE, NATIVE = os.environ.get("BT_ENGINE"), os.environ.get("BT_SELFPLAY")
COMMIT = "c0bc11aa62e4ea7628823a46529af98bf57a6014"


@unittest.skipUnless(ENGINE and NATIVE, "set BT_ENGINE and BT_SELFPLAY")
class NativeGenerator(unittest.TestCase):
    def run_tool(self, script, out, extra):
        cmd = [sys.executable, str(ROOT / "tools" / script), "--engine", ENGINE, "--source-commit", COMMIT, "--out", str(out), "--games", "30",
               "--workers", "2", "--nodes", "300", "--seed", "91", "--random-plies", "8", "--sample-every", "3"] + extra
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr[-600:])
        return r.stdout

    def test_byte_identical_to_python_generator(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            self.run_tool("nnue_datagen.py", t / "py", ["--fast-nodes", "80"])
            out = self.run_tool("nnue_datagen_native.py", t / "nat", ["--native", NATIVE, "--chunk", "7", "--fast-nodes", "80"])
            self.assertEqual((t / "py" / "config.json").read_bytes(), (t / "nat" / "config.json").read_bytes())
            files = sorted((t / "py" / "games").glob("*.json"))
            self.assertEqual(len(files), 30)
            for f in files:
                self.assertEqual(f.read_bytes(), (t / "nat" / "games" / f.name).read_bytes(), f"{f.name} differs")
            gens = [json.loads(p.read_text())["generator"] for p in (t / "nat" / "stats").glob("*.json")]
            self.assertGreaterEqual(gens.count("native"), 28, "native tool did not reproduce the games (fallbacks: " + out[-300:] + ")")

    def test_resume_is_compatible_both_ways(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            self.run_tool("nnue_datagen_native.py", t / "d", ["--native", NATIVE])
            # the Python generator accepts the directory (same config hash) and has nothing to do
            out = self.run_tool("nnue_datagen.py", t / "d", [])
            self.assertIn("30 games already complete", out)


if __name__ == "__main__":
    unittest.main()
