import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import chess
import nnue_data as nd
import nnue_pack as npk
import nnue_mix as mix


def board(moves):
    b = chess.Board()
    for m in moves.split():
        b.push_uci(m)
    return b


def create_input(root, name, seed, teacher, groups):
    pack = root / name
    pack.mkdir()
    source = {"seed": seed}
    if teacher:
        source["eval_file_sha256"] = teacher
    dataset = root / (name + "-dataset.json")
    dataset.write_text(nd.canonical({"source_config": source,
                                     "source_config_sha256": nd.digest(nd.canonical(source).encode())}))
    files = []
    for split, positions in groups.items():
        shard = pack / (split + "-000.btd")
        shard.write_bytes(b"".join(npk.pack_board(board(moves), score, 1, game) for moves, score, game in positions))
        files.append({"file": shard.name, "split": split, "rows": len(positions), "sha256": nd.file_digest(shard)})
    (pack / "manifest.json").write_text(nd.canonical({"schema": 1, "format": "BTDATA1", "record_bytes": 32,
        "dedup": "network", "label_source": "own", "source_manifest_sha256": nd.file_digest(dataset),
        "files": files, "rows": {k: len(v) for k, v in groups.items()}}))
    return pack, dataset


class MixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old, self.om = create_input(self.root, "old", 1, None, {
            "train": [("e2e4", 11, 0), ("g1f3", 12, 0), ("d2d4", 13, 1), ("c2c4", 99, 1)],
            "validation": [("a2a3", 22, 2)]})
        self.new, self.nm = create_input(self.root, "new", 2, "a"*64, {
            "train": [("a2a3", 33, 0), ("b2b3", 44, 0), ("b2b4", 45, 1), ("g2g3", 46, 1)],
            "validation": [("h2h3", 55, 2)]})
        self.openings = self.root / "openings.txt"
        self.openings.write_text("c2c4 e7e5\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_mix(self, name, rows=4):
        return mix.mix(self.old, self.new, self.om, self.nm, self.root / name,
                       rows, 25, 4, [self.openings])

    def test_quota_dedup_openings_and_games(self):
        m = self.run_mix("out")
        self.assertEqual(m["selected"]["train"], {"old":1, "new":3})
        self.assertEqual(m["counts"]["train_new_duplicate"], 1)
        self.assertEqual(m["counts"]["train_old_opening"], 1)
        self.assertEqual(m["rows"], {"train":4, "validation":2})
        self.assertEqual(npk.verify_pack(self.root / "out")["rows"], m["rows"])
        rec = (self.root / "out/train-001.btd").read_bytes()
        self.assertTrue(all(int.from_bytes(rec[k+28:k+32], "little") >= 2**31 for k in range(0,len(rec),32)))

    def test_determinism(self):
        a = self.run_mix("a")
        b = self.run_mix("b")
        self.assertEqual(a, b)

    def test_insufficient_rows(self):
        with self.assertRaisesRegex(ValueError, "need"):
            self.run_mix("out", 12)
        self.assertFalse((self.root / "out").exists())

    def test_manifest_mismatch(self):
        self.nm.write_text("{}")
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.run_mix("out")

    def test_corrupt_shard(self):
        with (self.new / "train-000.btd").open("ab") as f:
            f.write(b"x")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.run_mix("out")

    def test_existing_output(self):
        self.run_mix("out")
        with self.assertRaisesRegex(ValueError, "output exists"):
            self.run_mix("out")


if __name__ == "__main__":
    unittest.main()
