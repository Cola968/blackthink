import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "campaign_loop.py"
sys.path.insert(0, str(SCRIPT.parent))
from campaign_loop import acquire_exclusive  # noqa: E402


class CampaignLoopTests(unittest.TestCase):
    def make_campaign(self, root: Path) -> Path:
        manifest = {
            "campaign_id": "loop-test",
            "stages": [{
                "id": "write-artifact",
                "command": [sys.executable, "-c", "from pathlib import Path; Path('artifact.txt').write_text('v1')"],
                "cwd": ".",
                "restart_mode": "idempotent",
                "resource": "cpu",
                "artifacts": [{"path": "artifact.txt"}],
            }],
        }
        path = root / "manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return path

    def invoke(self, manifest: Path, action: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), str(manifest), action],
                              capture_output=True, text=True, timeout=30)

    def test_resume_verify_torn_tail_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self.make_campaign(root)
            first = self.invoke(manifest, "resume")
            self.assertEqual(first.returncode, 0, first.stderr)
            events_path = root / "events.jsonl"
            events_before = events_path.read_bytes()
            self.assertEqual(len(events_before.splitlines()), 2)
            with events_path.open("ab") as f:
                f.write(b'{"event":"torn')
            resumed = self.invoke(manifest, "resume")
            self.assertEqual(resumed.returncode, 0, resumed.stderr)
            self.assertEqual(events_path.read_bytes(), events_before)
            self.assertEqual(self.invoke(manifest, "verify-only").returncode, 0)
            (root / "artifact.txt").write_text("tampered", encoding="utf-8")
            tampered = self.invoke(manifest, "verify-only")
            self.assertEqual(tampered.returncode, 2)
            self.assertIn("artifact changed", tampered.stderr)

    def test_exclusive_campaign_lock(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = self.make_campaign(root)
            lock = root / "campaign.lock"
            lock.write_text("held", encoding="utf-8")
            result = self.invoke(manifest, "resume")
            self.assertEqual(result.returncode, 2)
            self.assertTrue(lock.exists())
            self.assertFalse((root / "events.jsonl").exists())

    def test_refused_gpu_lock_does_not_remove_existing_lock(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "gpu.lock"
            path.write_text("owned by another process", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                acquire_exclusive(path, "new owner")
            self.assertEqual(path.read_text(encoding="utf-8"), "owned by another process")


if __name__ == "__main__":
    unittest.main()
