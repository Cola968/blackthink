#!/usr/bin/env python3
"""Regression tests for the production trainer's epoch order and decode work."""
import hashlib
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import nnue_train as nt


def make_pack(root):
    root.mkdir()
    files = []
    for split, count in (("train", 17), ("validation", 8)):
        rows = []
        for i in range(count):
            # White king e1, white pawn on a2..h2, black king e8.
            occ = (1 << 4) | (1 << (8 + i % 8)) | (1 << 60)
            row = struct.pack("<Q", occ) + bytes([5, 11]) + bytes(14)
            row += struct.pack("<hBBI", i * 19 - 100, i % 3, i % 2, i)
            rows.append(row)
        name = f"{split}.btd"
        data = b"".join(rows)
        (root / name).write_bytes(data)
        files.append(dict(file=name, split=split, rows=count,
                          sha256=hashlib.sha256(data).hexdigest()))
    (root / "manifest.json").write_text(json.dumps(dict(
        format="BTDATA1", record_bytes=32, files=files)))
    return root


def run_train(pack, out, *, stop=0, residual=False):
    cmd = ["nnue_train.py", "--pack", str(pack), "--out", str(out),
           "--arch", "2", "--hidden", "16", "--epochs", "2", "--batch", "4",
           "--seed", "7", "--threads", "1", "--qat", "--save-best",
           "--log-every", "1"]
    if stop:
        cmd += ["--stop-after-steps", str(stop)]
    if residual:
        cmd += ["--residual"]
    with patch.object(sys, "argv", cmd):
        nt.main()


class EfficiencyTests(unittest.TestCase):
    def test_one_shuffle_per_epoch(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pack = make_pack(root / "pack")
            with patch.object(torch, "randperm", wraps=torch.randperm) as shuffle:
                run_train(pack, root / "run")
            self.assertEqual(shuffle.call_count, 2)

    def test_batch_order_matches_legacy_algorithm(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pack = make_pack(root / "pack")
            rows = torch.from_numpy(nt.load_split(pack, "train"))
            expected = []
            for epoch in range(2):
                for batch in range(4):
                    g = torch.Generator().manual_seed(7 * 1000003 + epoch)
                    perm = torch.randperm(17, generator=g)
                    expected.append(rows[perm[batch * 4:(batch + 1) * 4]])
            seen = []
            decode = nt.decode

            def observe(rec, *args, **kwargs):
                if rec.size(0) == 4:
                    seen.append(rec.clone())
                return decode(rec, *args, **kwargs)

            with patch.object(nt, "decode", side_effect=observe):
                run_train(pack, root / "run")
            self.assertEqual(len(seen), len(expected))
            for actual, want in zip(seen, expected):
                self.assertTrue(torch.equal(actual, want))

    def test_pure_network_does_not_compute_classical_eval(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pack = make_pack(root / "pack")
            with patch.object(nt, "classical_cp", wraps=nt.classical_cp) as evaluate:
                run_train(pack, root / "pure")
                self.assertEqual(evaluate.call_count, 0)
                run_train(pack, root / "hybrid", residual=True)
                self.assertGreater(evaluate.call_count, 0)

    def test_decode_without_classical_preserves_other_tensors(self):
        with tempfile.TemporaryDirectory() as td:
            pack = make_pack(Path(td) / "pack")
            recs = torch.from_numpy(nt.load_split(pack, "train"))
            for arch, scheme in ((1, 0), (2, 0), (2, 1)):
                full = nt.decode(recs, arch, scheme)
                pure = nt.decode(recs, arch, scheme, include_classical=False)
                self.assertEqual(set(pure), set(full) - {"classical"})
                for key in pure:
                    self.assertTrue(torch.equal(full[key], pure[key]), key)

    def test_split_load_is_single_pass_and_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            pack = make_pack(Path(td) / "pack")
            data = (pack / "train.btd").read_bytes()
            # A second shard in manifest order must follow the first.
            m = json.loads((pack / "manifest.json").read_text())
            rev = b"".join(reversed([data[i:i + 32] for i in range(0, len(data), 32)]))
            (pack / "second.btd").write_bytes(rev)
            m["files"].append(dict(file="second.btd", split="train", rows=17,
                                   sha256=hashlib.sha256(rev).hexdigest()))
            (pack / "manifest.json").write_text(json.dumps(m))
            with patch.object(nt, "sha256_file", side_effect=AssertionError("re-reads shard")):
                self.assertEqual(nt.load_split(pack, "train", 1).tobytes(), data)
                self.assertEqual(nt.load_split(pack, "train").tobytes(), data + rev)
            for broken in (rev[:-1], rev + b"X", b"X" + rev[1:]):
                (pack / "second.btd").write_bytes(broken)
                with self.assertRaises(ValueError):
                    nt.load_split(pack, "train")

    def test_mid_epoch_resume_preserves_parameters_and_best(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pack = make_pack(root / "pack")
            a, b = root / "full", root / "resumed"
            run_train(pack, a)
            run_train(pack, b, stop=3)
            run_train(pack, b)
            for filename in ("checkpoint.pt", "best.pt"):
                x = torch.load(a / filename, weights_only=True)
                y = torch.load(b / filename, weights_only=True)
                self.assertEqual(x["step"], y["step"])
                self.assertEqual(x["config"], y["config"])
                for key in x["model"]:
                    self.assertTrue(torch.equal(x["model"][key], y["model"][key]), key)
                if filename == "best.pt":
                    self.assertEqual(x["val_loss"], y["val_loss"])


if __name__ == "__main__":
    unittest.main()
