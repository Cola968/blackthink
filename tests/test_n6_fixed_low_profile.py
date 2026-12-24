"""Regression tests for the explicit low-node native campaign option."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import n6_scale100 as scale


class FixedLowTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        engine, net = d / "engine", d / "net"
        engine.write_bytes(b"engine")
        net.write_bytes(b"net")
        self.a = argparse.Namespace(engine=engine, net=net, root=d/"campaign",
            seed=7, hash=16, block_games=16, opening=8, max_plies=400,
            sample_every=1, profile="warm40", deep_percent=0, teacher_param=[],
            execute=True, exclusive_cpu_confirmed=True, owner_approved_datagen=True,
            experimental_profile_confirmed=True, scale_approved=False, raw_train_target=100,
            workers=2, max_games=64, timeout=30)

    def test_legacy_config_unchanged(self):
        expected = dict(schema="n6-scale100-v1", engine_sha256=scale.sha(self.a.engine),
            net_sha256=scale.sha(self.a.net), seed=7, hash=16, block_games=16,
            opening_plies=8, max_plies=400, sample_every=1, profile="warm40",
            deep_percent=0, validation_percent=10, nodes=40000)
        self.assertEqual(scale.cfg(self.a), expected)
        self.a.nodes = 40000
        self.assertEqual(scale.cfg(self.a), expected)
        self.a.profile = "spike-narrow"
        self.a.deep_percent = 5
        self.assertEqual(scale.cfg(self.a)["nodes"], 40000)

    def test_low_node_worker_argv(self):
        self.a.root.mkdir()
        self.a.profile = "fixed-low"
        self.a.nodes = 2500
        self.a.teacher_param = ["CorrLimit=64"]
        cfg = scale.cfg(self.a)
        self.assertEqual(cfg["nodes"], 2500)
        with patch.object(scale.subprocess, "run") as process, patch.object(scale, "check_block", return_value={"ok": True}):
            scale.one(self.a, cfg, 0)
        cmd = process.call_args.args[0]
        self.assertEqual(cmd[cmd.index("--nodes")+1], "2500")
        self.assertNotIn("--experimental-soft-profile", cmd)
        self.assertNotIn("--fast-nodes", cmd)  # C++ default 0 means same budget for every ply
        self.assertNotIn("--deep-sample-percent", cmd)
        self.assertEqual(cmd[cmd.index("--param")+1], "CorrLimit=64")

    def test_legacy_soft_arguments_unchanged(self):
        self.a.root.mkdir()
        self.a.profile = "spike-narrow"
        self.a.deep_percent = 5
        cfg = scale.cfg(self.a)
        with patch.object(scale.subprocess, "run") as process, patch.object(scale, "check_block", return_value={"ok": True}):
            scale.one(self.a, cfg, 0)
        cmd = process.call_args.args[0]
        self.assertEqual(cmd[cmd.index("--nodes")+1], "40000")
        self.assertEqual(cmd[cmd.index("--experimental-soft-profile")+1], "spike-narrow")
        self.assertEqual(cmd[cmd.index("--deep-sample-percent")+1], "5")

    def test_reject_invalid_profile_combinations_before_output(self):
        for profile, nodes, deep in [("warm40", 2500, 0), ("spike-narrow", 5000, 0),
                ("fixed-low", 40000, 0), ("fixed-low", 1999, 0), ("fixed-low", 8001, 0),
                ("fixed-low", 2500, 5)]:
            self.a.profile, self.a.nodes, self.a.deep_percent = profile, nodes, deep
            with self.subTest(profile=profile, nodes=nodes, deep=deep):
                with self.assertRaises(ValueError):
                    scale.run(self.a)
                self.assertFalse(self.a.root.exists())

    def test_reject_campaign_resume_with_different_budget(self):
        self.a.root.mkdir()
        self.a.profile, self.a.nodes = "fixed-low", 2500
        scale.save(self.a.root/"campaign.json", scale.cfg(self.a))
        self.a.nodes = 5000
        with self.assertRaisesRegex(ValueError, "teacher/config mismatch"):
            scale.run(self.a)
        self.assertFalse((self.a.root/"owner.lock").exists())
        self.assertEqual(json.loads((self.a.root/"campaign.json").read_text())["nodes"], 2500)

    def test_explicit_approval_remains_required(self):
        self.a.profile, self.a.nodes = "fixed-low", 2500
        self.a.experimental_profile_confirmed = False
        with self.assertRaisesRegex(ValueError, "explicitly confirmed"):
            scale.run(self.a)
        self.assertFalse(self.a.root.exists())


if __name__ == "__main__":
    unittest.main()
