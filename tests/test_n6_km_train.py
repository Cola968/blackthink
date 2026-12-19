#!/usr/bin/env python3
"""Pure-logic tests of tools/n6_km_train.py (no GPU, no training, fake paths)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import n6_km_train as km  # noqa: E402


def fake_root(t, hold=None, ctl=None, child=None):
    r = Path(t)
    (r / "auto").mkdir(parents=True, exist_ok=True)
    (r / "ctl9").mkdir(exist_ok=True)
    if hold is not None:
        (r / "auto" / "PAUSE").write_text(hold, encoding="utf-8")
    if ctl is not None:
        (r / "ctl9" / "RUNNING").write_text(str(ctl))
    if child is not None:
        (r / "auto" / "state.json").write_text(json.dumps({"child": {"pid": child}}))
    return r


def mk_pack(d, rows):
    d.mkdir(parents=True)
    files = []
    for n, (split, r) in enumerate(rows):
        (d / f"{n}.btd").write_bytes(b"x")
        files.append({"file": f"{n}.btd", "rows": r, "sha256": "0" * 64, "split": split})
    (d / "manifest.json").write_text(json.dumps({"files": files}))


class T(unittest.TestCase):
    def test_hold_ctl_child_gpu(self):
        with tempfile.TemporaryDirectory() as t:
            ok = lambda: 5
            self.assertEqual(km.preconditions(fake_root(t), t, ok, lambda p: True, lambda s: None), [])
        with tempfile.TemporaryDirectory() as t:
            w = km.preconditions(fake_root(t, hold="\ufeffhold review"), t, ok, lambda p: True, lambda s: None)
            self.assertTrue(any("HOLD" in x for x in w))
        with tempfile.TemporaryDirectory() as t:  # plain PAUSE does not block
            self.assertEqual(km.preconditions(fake_root(t, hold="note"), t, ok, lambda p: True, lambda s: None), [])
        with tempfile.TemporaryDirectory() as t:
            w = km.preconditions(fake_root(t, ctl=123, child=77), t, ok, lambda p: p == 123, lambda s: None)
            self.assertTrue(any("ctl9" in x for x in w) and not any("child" in x for x in w))
            w = km.preconditions(fake_root(t, ctl=123, child=77), t, ok, lambda p: p == 77, lambda s: None)
            self.assertTrue(any("child" in x for x in w) and not any("ctl9" in x for x in w))
            w = km.preconditions(fake_root(t, ctl="garbage"), t, ok, lambda p: True, lambda s: None)
            self.assertFalse(any("ctl9" in x for x in w))
        with tempfile.TemporaryDirectory() as t:
            self.assertTrue(km.preconditions(fake_root(t), t, lambda: 90, lambda p: True, lambda s: None))
            seq = iter([90, 10, 90])  # not 3 consecutive
            self.assertEqual(km.preconditions(fake_root(t), t, lambda: next(seq), lambda p: True, lambda s: None), [])
            self.assertTrue(km.preconditions(fake_root(t), t, lambda: None, lambda p: True, lambda s: None))  # unreadable -> refuse

    def test_lease_module(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIsNone(km.lease_check(t, t))
            (Path(t) / "n6_leases.py").write_text("def any_active(root):\n    return ['gpu']\n")
            self.assertIn("lease active", km.lease_check(t, t))
            (Path(t) / "n6_leases.py").write_text("x = 1\n")
            self.assertIn("exposes no", km.lease_check(t, t))

    def test_pack_and_epochs(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            mk_pack(r / "pack-auto-10-train", [("train", 100), ("validation", 5)])
            mk_pack(r / "pack-auto-11-train", [("train", 40_000_000), ("train", 5_000_000), ("validation", 1_000_000)])
            (r / "pack-auto-12-train").mkdir()  # incomplete: no manifest -> ignored
            k, d = km.newest_train_pack(r)
            self.assertEqual(k, 11)
            self.assertEqual(km.pack_rows(d), (45_000_000, 1_000_000))
            ep, spe, steps = km.plan_epochs(45_000_000, 120000)
            self.assertEqual((spe, ep, steps), (2746, 44, 120824))
            with self.assertRaises(ValueError):
                km.plan_epochs(100, 10)

    def test_pool_links_no_copy(self):
        with tempfile.TemporaryDirectory() as t:
            r = Path(t)
            mk_pack(r / "pack-auto-9", [("train", 10), ("validation", 2)])
            mk_pack(r / "pack-auto-8", [("train", 20), ("validation", 3)])
            d = km.build_pool(r, [9, 8], r / "pool")
            m = json.loads((d / "manifest.json").read_text())
            self.assertEqual([(f["split"], f["rows"]) for f in m["files"]], [("train", 10), ("validation", 2), ("train", 20)])
            self.assertEqual((d / "p0-0.btd").stat().st_ino, (r / "pack-auto-9" / "0.btd").stat().st_ino)

    def test_commands_and_gates(self):
        c = km.train_cmd("py", "tools", "P", "R", 512, 44, 16384, 1e-3, 0.01, 0.25, 6, True, 1000)
        for x in ("--king-mirror", "--qat", "--save-best", "--bucket-scheme", "--owner-approved-gpu"):
            self.assertIn(x, c)
        self.assertIn("1", c[c.index("--bucket-scheme") + 1])
        self.assertNotIn("--king-mirror", km.train_cmd("py", "tools", "P", "R", 512, 44, 16384, 1e-3, 0.01, 0.25, 6, False, 1000))
        self.assertNotIn("--init-checkpoint", c)
        s = km.sprt_cmds("py", "sprt.py", "e.exe", "c.bnn", "b.bnn", "o.txt", "sd", "t")
        f = s["fixed25k"]
        self.assertEqual(f.count("Singular=1"), 2)
        self.assertEqual(f[f.index("--nodes") + 1], "25000")
        self.assertEqual(f[f.index("--elo1") + 1], "15")
        self.assertIn("10+0.1", list(s.values())[1])
        good = {"q3_gates": {"Q3_FID_x": True, "a": True}, "engine_cross_check": {"positions": 5, "mismatches": 0}, "qat_run": True}
        self.assertTrue(km.gates_ok(good)[0])
        bad = dict(good, engine_cross_check={"positions": 5, "mismatches": 1})
        self.assertFalse(km.gates_ok(bad)[0])
        self.assertFalse(km.gates_ok({"q3_gates": {}})[0])
        self.assertFalse(km.gates_ok(dict(good, qat_run=False))[0])

    def test_state_machine_resumes(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.json"
            s = km.State(p)
            self.assertEqual(s.next_stage(), "build_engine")
            s.mark("build_engine")
            s.mark("pool", pack="X")
            s2 = km.State(p)  # restart
            self.assertEqual((s2.next_stage(), s2.d["pack"]), ("train", "X"))
            for st in ("train", "export", "parity"):
                s2.mark(st)
            self.assertIsNone(km.State(p).next_stage())

    def test_gpu_busy(self):
        self.assertEqual(km.gpu_busy(lambda: 50, sleep=lambda s: None)[0], True)
        self.assertEqual(km.gpu_busy(lambda: 30, sleep=lambda s: None)[0], False)


if __name__ == "__main__":
    unittest.main()
