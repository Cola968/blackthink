"""Isolated test doubles: no engines, training, network or Windows calls."""
import datetime as dt
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "automation" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

class SprtCompletion(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.m = load("n4_fast_gate_chain")
        self.m.G = Path(self.temp.name)
        self.m.LOG = self.m.G / "chain.log"
        self.m.CUTOFF = dt.datetime.now() + dt.timedelta(hours=1)

    def invoke(self, rc, output):
        class Fake:
            returncode = rc
            def __init__(self, cmd, stdout, stderr):
                stdout.write(output.encode())
            def wait(self, timeout=None):
                return rc
        with patch.object(self.m.subprocess, "Popen", Fake):
            self.m.sprt("test", "a", [], "b", [], ["--nodes", "10"], 1, 40, 0, 6)

    def test_failure_after_prior_verdict_resumes(self):
        (self.m.G / "test.log").write_text("verdict: H1 accepted\n")
        self.invoke(1, "error\n")
        self.assertFalse((self.m.G / "test.done.json").exists())
        self.assertTrue(json.loads((self.m.G / "test.attempt.json").read_text())["preliminary"])
        self.invoke(0, "verdict: INCONCLUSIVE\n")
        self.assertEqual(json.loads((self.m.G / "test.done.json").read_text())["returncode"], 0)

    def test_zero_exit_without_verdict_is_not_done(self):
        self.invoke(0, "no verdict\n")
        self.assertFalse((self.m.G / "test.done.json").exists())

    def test_nonzero_exit_with_verdict_is_not_done(self):
        self.invoke(1, "verdict: H1 accepted\n")
        self.assertFalse((self.m.G / "test.done.json").exists())

    def test_legacy_marker_without_journal_refused(self):
        (self.m.G / "test.done.json").write_text('{"verdict":null,"preliminary":true}')
        with self.assertRaises(RuntimeError):
            self.invoke(0, "verdict: INCONCLUSIVE\n")

class CalibrationCompletion(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.m = load("n5_calibration_rerun_anchor")
        self.m.RUN = Path(self.temp.name)
        self.m.LOG = self.m.RUN / "campaign.log"
        (self.m.RUN / "plan.json").write_text(json.dumps({"commands": {"anchor": ["fastchess"]}}))

    def invoke(self, engine_rc=0, audit_rc=0, report=None):
        from types import SimpleNamespace
        def fake(cmd, **kwargs):
            if "-recover" in cmd:
                return SimpleNamespace(returncode=engine_rc)
            if report is not None:
                (self.m.RUN / "strong-report.json").write_text(json.dumps(report))
            return SimpleNamespace(returncode=audit_rc, stdout="", stderr="")
        with patch.object(self.m.subprocess, "run", fake):
            return self.m.rerun(0)

    def test_runner_error_no_marker(self):
        self.assertEqual(self.invoke(engine_rc=2), 1)
        self.assertFalse((self.m.RUN / "DONE2").exists())

    def test_audit_error_no_marker_even_with_stale_report(self):
        (self.m.RUN / "strong-report.json").write_text('{"eligible":true}')
        self.assertEqual(self.invoke(audit_rc=2), 1)
        self.assertFalse((self.m.RUN / "DONE2").exists())

    def test_existing_anchor_requires_fresh_audit(self):
        (self.m.RUN / "anchor-0.done").write_text("ok")
        self.assertEqual(self.invoke(), 1)
        self.assertFalse((self.m.RUN / "DONE2").exists())

    def test_ineligible_completion_distinct_from_rating(self):
        self.assertEqual(self.invoke(report={"eligible": False}), 0)
        self.assertFalse(json.loads((self.m.RUN / "DONE2").read_text())["audit_eligible"])

    def test_eligible_completion(self):
        self.assertEqual(self.invoke(report={"eligible": True}), 0)
        self.assertTrue(json.loads((self.m.RUN / "DONE2").read_text())["audit_eligible"])

if __name__ == "__main__":
    unittest.main()
