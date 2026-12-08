"""Real-engine optional integration tests for N2 teacher mode."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import nnue_data as nd
from types import SimpleNamespace

ENGINE, NATIVE, NET = [os.environ.get(k) for k in ("BT_ENGINE","BT_SELFPLAY","BT_N2_NET")]


@unittest.skipUnless(ENGINE and NATIVE and NET, "set BT_ENGINE, BT_SELFPLAY, BT_N2_NET")
class TeacherNative(unittest.TestCase):
    def test_uci_native_parity_and_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "games"
            args = ["--engine", ENGINE, "--native", NATIVE, "--eval-file", NET,
                    "--source-commit", "0"*40, "--out", str(out), "--games", "3",
                    "--seed", "807", "--nodes", "2000", "--max-plies", "100", "--workers", "1"]
            cmd = [sys.executable, str(ROOT / "tools/nnue_datagen_native.py"), *args]
            subprocess.run(cmd, check=True, capture_output=True)
            cfg = nd.read_json(out / "config.json")
            self.assertEqual(cfg["eval_file_sha256"], nd.file_digest(NET))
            for i in range(3):
                rec = nd.read_json(nd.game_path(out, i))
                self.assertEqual(rec, nd.simulate(ENGINE, cfg, i, eval_file=NET))
            r = subprocess.run(cmd, check=True, capture_output=True, text=True)
            self.assertIn("3 games already complete, 0 to play", r.stdout)

    def test_bad_net_is_not_classical_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            net = Path(tmp) / "bad.bnn"
            net.write_bytes(b"not a network")
            p = subprocess.run([NATIVE, "--eval-file", str(net)], input="", text=True, capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            with self.assertRaisesRegex(ValueError, "failed to load"):
                nd.preflight_teacher(ENGINE, {"eval_file_sha256": nd.file_digest(net)}, net)


if __name__ == "__main__":
    unittest.main()
