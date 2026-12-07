#!/usr/bin/env python3
"""Offline unit tests; the optional integration test uses a real Blackthink binary."""
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import sys

import chess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import nnue_data as d


def fixture(index=0):
    # Synthetic labels strictly for unit tests (not a training dataset).
    config = {"schema": 1, "seed": 5, "random_plies": 0, "max_plies": 4, "sample_every": 1}
    board = chess.Board()
    moves = ["f2f3", "e7e5", "g2g4", "d8h4"]
    samples = []
    for ply, uci in enumerate(moves):
        samples.append({"ply": ply, "fen": board.fen(), "position_id": d.position_id(board),
                        "score_cp": -10, "mate": None, "bestmove": uci})
        board.push_uci(uci)
    return config, {"schema": 1, "index": index, "engine_name": "Blackthink fixture",
                    "config_sha256": d.digest(d.canonical(config).encode()), "moves": moves,
                    "samples": samples, "result": "0-1", "termination": "CHECKMATE"}


class DataTests(unittest.TestCase):
    def test_replay_rejects_tampering(self):
        c, g = fixture()
        self.assertEqual(d.validate_game(g, c), g)
        for key, value in [("result", "1-0"), ("termination", "PLY_LIMIT"), ("moves", ["e2e5"])]:
            bad = copy.deepcopy(g)
            bad[key] = value
            with self.assertRaises(ValueError):
                d.validate_game(bad, c)
        bad = copy.deepcopy(g)
        bad["samples"][0]["fen"] = bad["samples"][1]["fen"]
        with self.assertRaises(ValueError):
            d.validate_game(bad, c)
        bad = copy.deepcopy(g)
        bad["samples"][0]["mate"] = 1
        with self.assertRaises(ValueError):
            d.validate_game(bad, c)

    def test_side_to_move_and_leakage_keys(self):
        self.assertEqual(d.result_stm("0-1", chess.WHITE), 0.0)
        self.assertEqual(d.result_stm("0-1", chess.BLACK), 1.0)
        self.assertIsNone(d.result_stm("*", chess.BLACK))
        a = chess.Board()
        b = chess.Board(a.fen())
        b.halfmove_clock = 42
        self.assertNotEqual(d.position_id(a), d.position_id(b))
        self.assertEqual(d.leakage_id(a), d.leakage_id(b))

    def test_export_repeatable_and_deduplicated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            c, g = fixture()
            d.atomic_text(source / "config.json", d.canonical(c))
            for i in range(2):
                _, g = fixture(i)
                d.atomic_text(d.game_path(source, i), d.canonical(g))
            a = d.export_dataset(source, root / "one", shards=2, validation_percent=50)
            b = d.export_dataset(source, root / "two", shards=2, validation_percent=50)
            self.assertEqual(a, b)
            self.assertEqual(sum(f["rows"] for f in a["files"]), 4)
            self.assertEqual(a["filters"]["duplicate"], 4)
            self.assertEqual(d.verify_dataset(root / "one")["positions"], 4)
            with self.assertRaises(ValueError):
                d.export_dataset(source, root / "one")
            shard = root / "one" / next(f["file"] for f in a["files"] if f["rows"])
            with shard.open("a") as f:
                f.write("corrupt\n")
            with self.assertRaisesRegex(ValueError, "checksum"):
                d.verify_dataset(root / "one")

    def test_unfinished_results_never_invented(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            c, g = fixture()
            c["max_plies"] = 3
            g["moves"] = g["moves"][:3]
            g["samples"] = g["samples"][:3]
            g.update(result="*", termination="PLY_LIMIT", config_sha256=d.digest(d.canonical(c).encode()))
            d.atomic_text(r / "games" / "000000000.json", d.canonical(g))
            d.atomic_text(r / "config.json", d.canonical(c))
            a = d.export_dataset(r, r / "normal", shards=1)
            self.assertEqual(sum(f["rows"] for f in a["files"]), 0)
            b = d.export_dataset(r, r / "eval", shards=1, include_unfinished=True)
            self.assertEqual(sum(f["rows"] for f in b["files"]), 3)
            for f in b["files"]:
                for line in (r / "eval" / f["file"]).read_text().splitlines():
                    self.assertIsNone(json.loads(line)["result_stm"])

    def test_second_coordinator_cannot_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with d.generation_lock(out):
                with self.assertRaisesRegex(ValueError, "generation lock"):
                    with d.generation_lock(out):
                        self.fail("a second coordinator acquired the same output")
            with d.generation_lock(out):
                self.assertTrue((out / ".generate.lock").is_file())

    def test_worker_failure_preserves_successful_inflight_game(self):
        config, expected = fixture(1)

        def simulate(engine, config, index):
            if index == 0:
                raise ValueError("simulated worker failure")
            return expected

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with patch.object(d, "ProcessPoolExecutor", ThreadPoolExecutor), patch.object(d, "simulate", simulate):
                with self.assertRaisesRegex(RuntimeError, "failed for game 0"):
                    d.generate_parallel(None, config, out, iter(range(2)), 2)
            self.assertFalse(d.game_path(out, 0).exists())
            self.assertEqual(d.read_json(d.game_path(out, 1)), expected)


@unittest.skipUnless(os.environ.get("BT_ENGINE") and os.environ.get("BT_SOURCE_COMMIT"),
                     "set BT_ENGINE and BT_SOURCE_COMMIT for real self-play")
class Integration(unittest.TestCase):
    def test_fixed_nodes_resume_and_repeatability(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = SimpleNamespace(engine=Path(os.environ["BT_ENGINE"]), source_commit=os.environ["BT_SOURCE_COMMIT"],
                                   out=root / "a", games=2, seed=20261207, nodes=2000, hash_mb=16,
                                   random_plies=8, max_plies=20, sample_every=2)
            d.generate(args)
            original = d.file_digest(d.game_path(args.out, 0))
            args.games = 5
            args.workers = 2
            d.generate(args)
            self.assertEqual(original, d.file_digest(d.game_path(args.out, 0)))
            expected = [d.file_digest(d.game_path(args.out, i)) for i in range(args.games)]
            # A stopped parallel run may have committed higher indices first.
            for i in (1, 3):
                d.game_path(args.out, i).unlink()
            orphan = args.out / "games" / ".tmp-interrupted"
            orphan.write_text("partial", encoding="utf-8")
            args.workers = 4
            d.generate(args)
            self.assertEqual(expected, [d.file_digest(d.game_path(args.out, i)) for i in range(args.games)])
            args.out = root / "b"
            args.workers = 8
            d.generate(args)
            for i in range(args.games):
                self.assertEqual(d.file_digest(d.game_path(root / "a", i)), d.file_digest(d.game_path(root / "b", i)))
            ma = d.export_dataset(root / "a", root / "exp_a", shards=2, include_unfinished=True, validation_percent=50)
            mb = d.export_dataset(root / "b", root / "exp_b", shards=2, include_unfinished=True, validation_percent=50)
            self.assertEqual(ma, mb)
            self.assertGreater(d.verify_dataset(root / "exp_a")["positions"], 0)
            args.nodes += 1
            with self.assertRaisesRegex(ValueError, "resume rejected"):
                d.generate(args)


if __name__ == "__main__":
    unittest.main(verbosity=2)
