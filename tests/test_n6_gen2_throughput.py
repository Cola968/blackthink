"""Orchestration and real QC tests, with synthetic native worker records."""
import json
from pathlib import Path
import tempfile
import unittest
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from n6_native_qc import RECORD, expected_split, key, sha
from n6_gen2_throughput import parse_args, run


def record(g):
    return RECORD.pack((1 << 0) | (1 << (g + 1)), bytes([0xb5]) + bytes(15), 0, 1, 0, g)


def fake_campaign(a):
    assert a.nodes == a.fast_nodes
    a.out.mkdir()
    manifest = a.out / "run.json"
    manifest.write_text(json.dumps({"nodes": a.nodes, "stride": a.sample_every}))
    for w in range(a.workers):
        b = a.out / f"worker-{w:02d}" / "block-0"
        b.mkdir(parents=True)
        with (b / "games.tsv").open("w") as ledger, (b / "train.btd").open("wb") as t, (b / "validation.btd").open("wb") as v:
            for g in range(w, a.games, a.workers):
                split = int(expected_split(a.seed, g, a.validation_percent))
                ledger.write(f"{g}\t{split}\t-1\t1\tstalemate\n")
                (v if split else t).write(record(g))
    return {"games": a.games, "records": a.games, "config_sha256": sha(manifest)}


class Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = Path(self.tmp.name)
        engine, net, excl = [d / n for n in ("engine", "net", "exclusions")]
        engine.write_bytes(b"engine")
        net.write_bytes(b"net")
        excl.write_text(key(record(0)).hex() + "\n")
        self.a = parse_args(["--engine", str(engine), "--eval-file", str(net),
             "--exclude-keys", str(excl), "--out", str(d / "report"),
             "--engine-sha256", sha(engine), "--net-sha256", sha(net),
             "--case", "2500:2:1", "--case", "2500:2:3", "--games", "16",
             "--exclusive-cpu-confirmed", "--owner-approved-datagen"])

    def test_real_qc_and_discard(self):
        report = run(self.a, fake_campaign)
        self.assertEqual(report["status"], "complete-throughput-only")
        self.assertEqual(len(report["cases"]), 2)
        for row in report["cases"]:
            self.assertEqual(row["unique_train_records"] + row["unique_validation_records"], 15)
            self.assertEqual(row["raw_records"], 16)
            self.assertEqual(row["termination_counts"], {"stalemate": 16})
            self.assertGreater(row["unique_train_per_hour_with_qc"], 0)
        self.assertFalse(any(self.a.out.glob("*/raw")))
        self.assertFalse(any(self.a.out.glob("*/qc")))
        self.assertEqual(json.loads((self.a.out / "report.json").read_text()), report)

    def test_hash_refused(self):
        self.a.eval_file.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            run(self.a, fake_campaign)
        self.assertFalse(self.a.out.exists())

    def test_failure_retains_run(self):
        def fail(a):
            fake_campaign(a)
            raise RuntimeError("synthetic error")
        with self.assertRaisesRegex(RuntimeError, "synthetic error"):
            run(self.a, fail)
        self.assertEqual(json.loads((self.a.out / "report.json").read_text())["status"], "failed")
        self.assertTrue(any(self.a.out.glob("*/raw")))

    def test_refuse_missing_approval(self):
        self.a.exclusive_cpu_confirmed = False
        with self.assertRaisesRegex(ValueError, "approval"):
            run(self.a, fake_campaign)
        self.assertFalse(self.a.out.exists())


if __name__ == "__main__":
    unittest.main()
