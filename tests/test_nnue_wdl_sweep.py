import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import nnue_wdl_sweep as s


class SweepTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.a = argparse.Namespace(pack=root/"pack", recipe=root/"config.json",
                                    init_checkpoint=root/"init.pt", engine=root/"engine",
                                    tools=root/"tools", out=root/"out", device="cpu",
                                    owner_approved_gpu=False, threads=2)
        for p in (self.a.pack, self.a.tools, self.a.out):
            p.mkdir()
        files = []
        for split, n in (("train", 16), ("validation", 4)):
            name = split+".btd"
            p = self.a.pack/name
            p.write_bytes(bytes(32*n))
            files.append({"file": name, "rows": n, "split": split, "sha256": s.sha(p)})
        s.atomic_json(self.a.pack/"manifest.json", {"format":"BTDATA1","record_bytes":32,"files":files,"rows":{"train":16,"validation":4}})
        self.a.init_checkpoint.write_bytes(b"init")
        self.a.engine.write_bytes(b"engine")
        for name in ("nnue_train.py","nnue_export.py"):
            (self.a.tools/name).write_text("# fake tool\n")
        self.recipe = {"arch":"BT-A1","qat":True,"hidden":128,"seed":1,"epochs":2,"batch":4,
                       "lr":0.001,"lr_final_ratio":0.01,"weight_decay":0.1,"lambda":0.0,
                       "device_type":"cpu","torch":"mock", "pack_manifest_sha256":s.sha(self.a.pack/"manifest.json"),
                       "init_checkpoint_sha256":s.sha(self.a.init_checkpoint)}
        s.atomic_json(self.a.recipe,self.recipe)

    def test_same_recipe_and_only_target_changes(self):
        p = s.make_plan(self.a)
        self.assertEqual(p["steps"],8)
        self.assertEqual([a["lambda"] for a in p["arms"]],[0,.1,.25])
        def scrub(cmd):
            c = list(cmd)
            c[c.index("--out")+1] = "<arm>"
            c[c.index("--wdl-lambda")+1] = "<lambda>"
            return c
        self.assertEqual(scrub(p["arms"][0]["train"]),scrub(p["arms"][1]["train"]))
        self.assertEqual(scrub(p["arms"][0]["train"]),scrub(p["arms"][2]["train"]))

    def test_changed_checkpoint_or_shard_rejected(self):
        old = self.a.init_checkpoint.read_bytes()
        self.a.init_checkpoint.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"initial checkpoint"):
            s.make_plan(self.a)
        self.a.init_checkpoint.write_bytes(old)
        (self.a.pack/"train.btd").write_bytes(b"x"*512)
        with self.assertRaisesRegex(ValueError,"shard integrity"):
            s.make_plan(self.a)

    def test_no_gpu_without_approval(self):
        self.a.device = "cuda"
        with self.assertRaisesRegex(ValueError,"explicit approval"):
            s.make_plan(self.a)

    def test_device_must_match(self):
        self.a.device = "cuda"
        self.a.owner_approved_gpu = True
        with self.assertRaisesRegex(ValueError,"reference device"):
            s.make_plan(self.a)

    def fake_run(self, command, log):
        if "--init-checkpoint" in command:
            run = Path(command[command.index("--out")+1])
            cfg = dict(self.recipe, **{"lambda":float(command[command.index("--wdl-lambda")+1])})
            s.atomic_json(run/"config.json",cfg)
            (run/"checkpoint.pt").write_bytes(b"checkpoint")
        else:
            run = Path(command[command.index("--run")+1])
            (run/"final.bnn").write_bytes(b"net")
            s.atomic_json(run/"export.json",{
                "trained_steps":8,"file_sha256":s.sha(run/"final.bnn"),
                "pack_manifest_sha256":self.recipe["pack_manifest_sha256"],
                "engine_cross_check":{"positions":6,"mismatches":0}})

    def test_sequential_complete_resume_and_tamper(self):
        plan = s.make_plan(self.a)
        with patch.object(s,"run_logged",side_effect=self.fake_run) as run:
            s.execute(self.a,plan)
            self.assertEqual(run.call_count,6)
            self.assertTrue(all((self.a.out/a["name"]/"complete.json").exists() for a in plan["arms"]))
            s.execute(self.a,plan)
            self.assertEqual(run.call_count,6)
            (self.a.out/"wdl010"/"final.bnn").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"completed artifacts changed"):
                s.execute(self.a,plan)

    def test_failed_export_no_completion(self):
        plan = s.make_plan(self.a)
        def bad_export(cmd,log):
            self.fake_run(cmd,log)
            if "--run" in cmd:
                run = Path(cmd[cmd.index("--run")+1])
                r = s.read(run/"export.json")
                r["engine_cross_check"]["mismatches"] = 1
                s.atomic_json(run/"export.json",r)
        with patch.object(s,"run_logged",side_effect=bad_export):
            with self.assertRaisesRegex(ValueError,"export did not meet"):
                s.execute(self.a,plan)
        self.assertFalse((self.a.out/"wdl000"/"complete.json").exists())
        self.assertFalse((self.a.out/"wdl010").exists())

    def test_parallel_sweep_refused(self):
        (self.a.out/".running").mkdir()
        with self.assertRaisesRegex(ValueError,"already running"):
            s.execute(self.a,s.make_plan(self.a))

if __name__ == "__main__":
    unittest.main()
