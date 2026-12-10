import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "tools" / "run_campaign.py"


class RunCampaignPreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.bins = self.root / "bins"
        self.bins.mkdir()
        suffix = ".exe" if os.name == "nt" else ""
        for name in ("a", "b"):
            (self.bins / f"blackthink-{name}{suffix}").touch()
        self.out = self.root / "results"
        self.manifest = self.root / "manifest.json"
        self.write_manifest()

    def tearDown(self):
        self.tmp.cleanup()

    def write_manifest(self, name="trial"):
        self.manifest.write_text(json.dumps({"common": ["--tc", "1+0.01"], "runs": [
            {"name": name, "candidate": "a", "baseline": "b", "args": ["--max-pairs", "1"]}
        ]}), encoding="utf-8")

    def run_cli(self, *args, env=None):
        cmd = [sys.executable, str(SCRIPT), str(self.manifest), "--bins", str(self.bins), "--out", str(self.out), *args]
        return subprocess.run(cmd, text=True, capture_output=True, env=env)

    def test_check_only_validates_without_creating_output(self):
        result = self.run_cli("--check-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no files created", result.stdout)
        self.assertFalse(self.out.exists())

    def test_dry_run_does_not_create_output(self):
        result = self.run_cli("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("dry run complete", result.stdout)
        self.assertFalse(self.out.exists())

    def test_unknown_selection_and_unsafe_names_fail_preflight(self):
        result = self.run_cli("--check-only", "--only", "missing")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.out.exists())
        self.write_manifest("../outside")
        result = self.run_cli("--dry-run")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.out.exists())
        self.manifest.write_text(json.dumps({"runs": [
            {"name": "trial", "candidate": "../binary", "baseline": "b", "args": []}
        ]}), encoding="utf-8")
        result = self.run_cli("--check-only")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.out.exists())

    def test_normal_run_creates_output_and_invokes_sprt(self):
        marker = self.root / "invoked"
        fake = REPO / "tools" / "sprt.py"
        original = fake.read_bytes() if fake.exists() else None
        try:
            fake.write_text("import os\nfrom pathlib import Path\nPath(os.environ['CAMPAIGN_TEST_MARKER']).write_text('yes')\n", encoding="utf-8")
            env = os.environ.copy()
            env["CAMPAIGN_TEST_MARKER"] = str(marker)
            result = self.run_cli(env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(marker.exists())
            self.assertTrue((self.out / "trial.txt").exists())
        finally:
            if original is None:
                fake.unlink(missing_ok=True)
            else:
                fake.write_bytes(original)

    def test_pcr_pipeline_rejects_bad_stage_before_creating_state(self):
        root = self.root / "pcr-root"
        env = os.environ.copy()
        env["PCR_ROOT"] = str(root)
        result = subprocess.run([sys.executable, str(REPO / "tools" / "pcr_pipeline.py"),
                                 "invalid", "--check-only"], text=True, capture_output=True, env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown stage", result.stderr)
        self.assertFalse(root.exists())


if __name__ == "__main__":
    unittest.main()

