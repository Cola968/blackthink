#!/usr/bin/env python3
"""Unit tests plus optional real-UCI repeatability and resume test."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

import chess
import chess.engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import nnue_data as d
import nnue_rescore as r
from test_nnue_data import fixture


class TeacherTests(unittest.TestCase):
    def test_score_orientation_and_bounds(self):
        b = chess.Board()
        b.push_uci("e2e4")
        info = {"score": chess.engine.PovScore(chess.engine.Cp(123), chess.WHITE),
                "pv": [chess.Move.from_uci("e7e5")], "nodes": 100, "depth": 3}
        engine = SimpleNamespace(analyse=lambda *a, **kw: info)
        self.assertEqual(r.teacher_label(engine, b, 100)["score_cp"], -123)
        info["lowerbound"] = True
        with self.assertRaisesRegex(ValueError, "bound"):
            r.teacher_label(engine, b, 100)
        info.pop("lowerbound")
        info["score"] = chess.engine.PovScore(chess.engine.Mate(2), chess.BLACK)
        label = r.teacher_label(engine, b, 100)
        self.assertIsNone(label["score_cp"])
        self.assertEqual(label["mate"], 2)
        info["pv"] = [chess.Move.from_uci("a1a8")]
        with self.assertRaisesRegex(ValueError, "legal PV"):
            r.teacher_label(engine, b, 100)

    def test_reject_invalid_labels(self):
        b = chess.Board()
        label = {"score_cp": 0, "mate": None, "bestmove": "e2e4", "nodes": 1, "depth": 1}
        r.validate_label(label, b)
        for key, value in [("nodes", None), ("depth", 0), ("mate", 3),
                           ("score_cp", True), ("bestmove", "0000")]:
            with self.assertRaises(ValueError):
                r.validate_label({**label, key: value}, b)

    def test_paths_and_writer_lock(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t)
            with self.assertRaises(ValueError):
                r.check_paths(path, path / "out")
            with r.lock(path):
                with self.assertRaisesRegex(ValueError, "locked"):
                    with r.lock(path):
                        pass
            self.assertFalse((path / ".writer").exists())


@unittest.skipUnless(os.environ.get("BT_TEACHER"), "set BT_TEACHER to a real UCI binary")
class RealTeacherTests(unittest.TestCase):
    def test_rescore_preserve_repeat_resume_and_detect_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            raw = root / "raw"
            c, g = fixture()
            d.atomic_text(raw / "config.json", d.canonical(c))
            d.atomic_text(d.game_path(raw, 0), d.canonical(g))
            source = root / "source"
            original = d.export_dataset(raw, source, shards=2, validation_percent=50)
            args = SimpleNamespace(source=source, out=root / "a", teacher=Path(os.environ["BT_TEACHER"]),
                                   teacher_source="test fixture binary (hash recorded)",
                                   teacher_license="internal smoke test only", nodes=10000, hash_mb=16)
            a = r.rescore(args)
            self.assertEqual(a["rows"], 4)
            args.out = root / "b"
            self.assertEqual(a, r.rescore(args))
            for entry in a["files"]:
                self.assertEqual(d.file_digest(root / "a" / entry["file"]),
                                 d.file_digest(root / "b" / entry["file"]))
            self.assertEqual(d.read_json(source / "manifest.json"), original)
            name = next(e["file"] for e in a["files"] if e["rows"])
            (args.out / "manifest.json").unlink()
            (args.out / (name + ".receipt.json")).unlink()
            self.assertEqual(a, r.rescore(args))
            args.nodes = 20000
            with self.assertRaisesRegex(ValueError, "resume rejected"):
                r.rescore(args)
            with (args.out / name).open("a") as f:
                f.write("bad\n")
            with self.assertRaisesRegex(ValueError, "receipt mismatch"):
                r.verify(source, args.out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
