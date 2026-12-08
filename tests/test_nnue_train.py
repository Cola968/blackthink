#!/usr/bin/env python3
"""Tests for the V0.5 data pack, trainer and exporter (docs/V0.5/CONTRACT.md sections 5-6).

Needs torch + python-chess + numpy (use the interpreter that has them: cmake -DBT_PYTHON=...). Environment:
  BT_ENGINE   path of a built `blackthink` (enables engine cross-checks and the real datagen->pack->train->export run)
  BT_GENNET   path of the built `gen_testnet` (random untrained nets for the Python-vs-engine inference cross-check)
All labels in the synthetic tests are made up (material + noise); they only exercise the machinery and prove nothing about strength.
"""
import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import chess
    import numpy as np
    import torch
except ImportError as e:  # pragma: no cover
    print("skip: missing dependency:", e)
    sys.exit(0)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import nnue_export as ne  # noqa: E402
import nnue_pack as npk  # noqa: E402
import nnue_train as nt  # noqa: E402
from nnue_data import atomic_text, canonical, file_digest, verify_dataset  # noqa: E402
from nnue_features import encode_fen  # noqa: E402

ENGINE = os.environ.get("BT_ENGINE")
GENNET = os.environ.get("BT_GENNET")
VAL = {chess.PAWN: 100, chess.KNIGHT: 310, chess.BISHOP: 330, chess.ROOK: 500, chess.QUEEN: 950, chess.KING: 0}


def random_positions(n, seed):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        b = chess.Board()
        for _ in range(rng.randint(4, 120)):
            moves = list(b.legal_moves)
            if not moves or b.is_game_over():
                break
            b.push(rng.choice(moves))
        if len(b.piece_map()) >= 2:
            out.append(b.copy(stack=False))
    return out


def material_cp(board):
    s = sum(VAL[p.piece_type] * (1 if p.color == board.turn else -1) for p in board.piece_map().values())
    return s


def make_pack(path, positions, seed, val_games=2, games=8):
    """Synthetic BTDATA pack: position i belongs to game i % games; games < val_games are validation."""
    rng = random.Random(seed)
    path = Path(path)
    path.mkdir(parents=True)
    rows = {"train": [], "validation": []}
    for i, b in enumerate(positions):
        g = i % games
        cp = max(-1000, min(1000, material_cp(b) + rng.randint(-40, 40)))
        wdl = 2 if cp > 150 else 0 if cp < -150 else 1
        rows["validation" if g < val_games else "train"].append(npk.pack_board(b, cp, wdl, g))
    files = []
    for split in ("train", "validation"):
        name = f"{split}-000.btd"
        (path / name).write_bytes(b"".join(rows[split]))
        files.append({"file": name, "split": split, "rows": len(rows[split]), "source_rows": len(rows[split]), "sha256": file_digest(path / name)})
    m = {"schema": 1, "format": "BTDATA1", "record_bytes": 32, "label_source": "own", "files": files,
         "rows": {s: len(rows[s]) for s in rows}, "dropped": {"teacher_mate": 0}}
    atomic_text(path / "manifest.json", canonical(m))
    return path


def run_train(pack, out, **kw):
    cmd = [sys.executable, str(ROOT / "tools" / "nnue_train.py"), "--pack", str(pack), "--out", str(out), "--hidden", "16",
           "--batch", "64", "--log-every", "5", "--seed", "3", "--lr", "3e-3", "--threads", "1"]
    for k, v in kw.items():
        flag = f"--{k.replace('_', '-')}"
        if isinstance(v, bool):
            if v:
                cmd.append(flag)
        else:
            cmd += [flag, str(v)]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=600)


class DataTests(unittest.TestCase):
    def test_record_roundtrip_and_features_match_codex_oracle(self):
        positions = random_positions(300, 1)
        recs = [npk.pack_board(b, max(-900, min(900, material_cp(b))), 1 + (i % 3) - 1, i) for i, b in enumerate(positions)]
        for b, r in zip(positions, recs):
            u = npk.unpack_record(r)
            self.assertEqual({sq: p for sq, p in b.piece_map().items()}, u["pieces"])
            self.assertEqual(u["stm"], 0 if b.turn == chess.WHITE else 1)
        d = nt.decode(torch.from_numpy(np.frombuffer(b"".join(recs), dtype=np.uint8).reshape(-1, 32).copy()))
        for i, b in enumerate(positions):
            f_stm, f_nstm = encode_fen(b.fen())  # Codex's independent encoder: side-to-move perspective first
            got_stm = sorted(x for x in d["f_stm"][i].tolist() if x != nt.PAD)
            got_nstm = sorted(x for x in d["f_nstm"][i].tolist() if x != nt.PAD)
            self.assertEqual(got_stm, f_stm)
            self.assertEqual(got_nstm, f_nstm)
            self.assertEqual(int(d["bucket"][i]), min(7, max(0, (len(b.piece_map()) - 2) // 4)))
        self.assertEqual(int(d["score"][5]), max(-900, min(900, material_cp(positions[5]))))

    def test_pack_verify_detects_leakage_and_corruption(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t) / "p", random_positions(200, 2), 2)
            self.assertEqual(npk.verify_pack(pack)["rows"]["train"] + npk.verify_pack(pack)["rows"]["validation"], 200)
            # a game in both splits -> leakage must be rejected even if the manifest checksum is fixed up
            data = bytearray((pack / "validation-000.btd").read_bytes())
            data[28:32] = (5).to_bytes(4, "little")  # game 5 is a training game
            (pack / "validation-000.btd").write_bytes(bytes(data))
            m = json.loads((pack / "manifest.json").read_text())
            for f in m["files"]:
                f["sha256"] = file_digest(pack / f["file"])
            atomic_text(pack / "manifest.json", canonical(m))
            with self.assertRaises(ValueError):
                npk.verify_pack(pack)
            data[0] ^= 1  # plain corruption without updating the checksum
            (pack / "validation-000.btd").write_bytes(bytes(data))
            with self.assertRaises(ValueError):
                npk.verify_pack(pack)


class TrainerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.pack = make_pack(Path(cls.tmp.name) / "pack", random_positions(6000, 7), 7)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_loss_decreases_and_weights_stay_inside_the_clip(self):
        out = Path(self.tmp.name) / "run_a"
        r = run_train(self.pack, out, epochs=8, lr=1e-2)
        self.assertEqual(r.returncode, 0, r.stderr)
        val = [json.loads(l)["val_loss"] for l in (out / "metrics.jsonl").read_text().splitlines() if "val_loss" in l]
        self.assertEqual(len(val), 8)
        self.assertLess(val[-1], val[0] * 0.5, f"validation loss did not fall: {val}")
        sd = torch.load(out / "checkpoint.pt", weights_only=True)["model"]
        for k in ("ft.weight", "b0", "w1"):
            self.assertLessEqual(float(sd[k].abs().max()), nt.CLIP + 1e-6)
        self.assertEqual(float(sd["ft.weight"][nt.PAD].abs().max()), 0.0)

    def test_resume_is_bit_identical(self):
        a, b = Path(self.tmp.name) / "run_full", Path(self.tmp.name) / "run_split"
        self.assertEqual(run_train(self.pack, a, epochs=3).returncode, 0)
        r1 = run_train(self.pack, b, epochs=3, stop_after_steps=7)  # mid-epoch stop
        self.assertEqual(r1.returncode, 0, r1.stderr)
        self.assertIn("stopped at step 7", r1.stdout)
        r2 = run_train(self.pack, b, epochs=3)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("resumed at step 7", r2.stdout)
        sa = torch.load(a / "checkpoint.pt", weights_only=True)
        sb = torch.load(b / "checkpoint.pt", weights_only=True)
        self.assertEqual(sa["step"], sb["step"])
        for k in sa["model"]:
            self.assertTrue(torch.equal(sa["model"][k], sb["model"][k]), f"resume changed {k}")
        # the same run twice is also identical (determinism)
        c = Path(self.tmp.name) / "run_again"
        self.assertEqual(run_train(self.pack, c, epochs=3).returncode, 0)
        sc = torch.load(c / "checkpoint.pt", weights_only=True)
        self.assertTrue(all(torch.equal(sa["model"][k], sc["model"][k]) for k in sa["model"]))

    def test_best_checkpoint_tracks_lowest_validation_loss(self):
        out = Path(self.tmp.name) / "run_best"
        r = run_train(self.pack, out, epochs=5, qat=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        vals = [json.loads(l)["val_loss"] for l in (out / "metrics.jsonl").read_text().splitlines() if "val_loss" in l]
        best = torch.load(out / "best_checkpoint.pt", weights_only=True)
        self.assertAlmostEqual(best["best_val_loss"], min(vals), places=8)
        self.assertEqual(best["step"], (vals.index(min(vals)) + 1) * (6000 * 6 // 8 // 64))

    def test_compatible_qat_checkpoint_warmstarts_with_fresh_run(self):
        source = Path(self.tmp.name) / "run_source_qat"
        target = Path(self.tmp.name) / "run_warmstart"
        r = run_train(self.pack, source, epochs=2, qat=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        init = source / "best_checkpoint.pt"
        r = run_train(self.pack, target, epochs=1, qat=True, init_checkpoint=init, stop_after_steps=1)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("initialized model from checkpoint sha256=", r.stdout)
        state = torch.load(target / "checkpoint.pt", weights_only=True)
        self.assertEqual(state["step"], 1)
        self.assertEqual(state["config"]["init_checkpoint_sha256"], nt.sha256_file(init))

    def test_changed_configuration_cannot_resume(self):
        out = Path(self.tmp.name) / "run_cfg"
        self.assertEqual(run_train(self.pack, out, epochs=1).returncode, 0)
        r = run_train(self.pack, out, epochs=2, lr=1e-2)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("resume rejected", r.stderr + r.stdout)

    def test_gpu_needs_owner_approval(self):
        r = run_train(self.pack, Path(self.tmp.name) / "run_gpu", epochs=1, device="cuda")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("owner's explicit go-ahead", r.stderr + r.stdout)
        self.assertFalse((Path(self.tmp.name) / "run_gpu" / "checkpoint.pt").exists())

    def test_export_quantisation_report_and_loader(self):
        out = Path(self.tmp.name) / "run_exp"
        self.assertEqual(run_train(self.pack, out, epochs=3).returncode, 0)
        net_path, rep = Path(self.tmp.name) / "net.bnn", Path(self.tmp.name) / "rep.json"
        cmd = [sys.executable, str(ROOT / "tools" / "nnue_export.py"), "--run", str(out), "--pack", str(self.pack), "--out", str(net_path), "--report", str(rep)]
        if ENGINE:
            cmd += ["--engine", ENGINE]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        report = json.loads(rep.read_text())
        self.assertEqual(report["hidden"], 16)
        self.assertEqual(report["pack_manifest_sha256"], nt.sha256_file(self.pack / "manifest.json"))
        e = report["float_vs_quantised_validation"]
        self.assertGreater(e["positions"], 0)
        self.assertLess(e["max_abs_cp"], 60.0, e)  # quantisation error of a tiny net, published in the report either way
        q = ne.read_btnn(net_path)
        self.assertEqual(q.provenance.hex(), report["pack_manifest_sha256"])  # header offset 88 carries the data manifest hash
        if ENGINE:
            self.assertEqual(report["engine_cross_check"]["mismatches"], 0)

    def test_qat_forward_matches_export_quantisation(self):
        net = nt.BTNet(128, 17, qat=True)
        state = net.state_dict()
        q = ne.quantise({"ft.weight": state["ft.weight"], "b0": state["b0"],
                         "w1": state["w1"], "b1": state["b1"]})
        positions = random_positions(128, 19)
        records = [npk.pack_board(b, 0, 1, i) for i, b in enumerate(positions)]
        data = np.frombuffer(b"".join(records), dtype=np.uint8).reshape(-1, 32).copy()
        err = ne.float_vs_quantised(net, q, data, batch=32)
        self.assertLess(err["max_abs_cp"], 1.1, err)  # integer centipawn truncation contributes < 1 cp

    def test_bounds_are_enforced_by_the_exporter(self):
        z = lambda *s: np.zeros(s, dtype=np.int64)  # noqa: E731
        ok = ne.QNet(z(768, 16), z(16), z(8, 32), z(8))
        ok.check_bounds()
        w0 = z(768, 16); w0[0, 0] = 900
        with self.assertRaises(ValueError):
            ne.QNet(w0, z(16), z(8, 32), z(8)).check_bounds()
        w1 = z(8, 32); w1[2, 3] = 129
        with self.assertRaises(ValueError):
            ne.QNet(z(768, 16), z(16), w1, z(8)).check_bounds()
        with self.assertRaises(ValueError):
            ne.QNet(z(768, 24), z(24), z(8, 48), z(8)).check_bounds()  # hidden not a multiple of 16


@unittest.skipUnless(ENGINE and GENNET, "set BT_ENGINE and BT_GENNET for the engine cross-checks")
class EngineCrossCheck(unittest.TestCase):
    def test_python_reference_equals_engine_on_random_nets(self):
        fens = [b.fen() for b in random_positions(60, 11)] + [
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 b - - 0 1"]
        with tempfile.TemporaryDirectory() as t:
            for mode, H, seed in ((0, 16, 1), (0, 128, 2), (1, 64, 3), (1, 512, 4)):
                p = Path(t) / f"n{mode}_{H}.bnn"
                subprocess.run([GENNET, str(p), str(H), str(seed), str(mode)], check=True)
                q = ne.read_btnn(p)
                bad = [(f, ne.ref_cp_fen(q, f), ne.engine_eval(ENGINE, p, f)) for f in fens]
                bad = [x for x in bad if x[1] != x[2]]
                self.assertEqual(bad, [], f"mode {mode} H {H}: Python reference and engine disagree")


@unittest.skipUnless(ENGINE, "set BT_ENGINE for the real-engine pipeline test")
class RealPipeline(unittest.TestCase):
    def test_datagen_export_pack_train_export_engine(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            sh = lambda *a: subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True, timeout=900)  # noqa: E731
            commit = "0123456789abcdef0123456789abcdef01234567"
            r = sh(ROOT / "tools/nnue_datagen.py", "--engine", ENGINE, "--source-commit", commit, "--out", t / "run", "--games", 24,
                   "--workers", 2, "--nodes", 2000)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = sh(ROOT / "tools/nnue_data.py", "export", "--source", t / "run", "--out", t / "data", "--shards", 2,
                   "--validation-percent", 25, "--exclude-openings", ROOT / "tools/openings/balanced_8ply.txt")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertGreater(verify_dataset(t / "data")["positions"], 0)
            manifest = json.loads((t / "data/manifest.json").read_text())
            self.assertTrue(manifest["export"]["opening_exclusion_positions"])
            self.assertEqual(sh(ROOT / "tools/nnue_pack.py", "pack", "--dataset", t / "data", "--out", t / "pack").returncode, 0)
            self.assertEqual(sh(ROOT / "tools/nnue_pack.py", "verify", "--pack", t / "pack").returncode, 0)
            # the generator is resumable and byte-compatible: a second call with more games only plays the new ones
            r = sh(ROOT / "tools/nnue_datagen.py", "--engine", ENGINE, "--source-commit", commit, "--out", t / "run", "--games", 26,
                   "--workers", 2, "--nodes", 2000)
            self.assertIn("24 games already complete", r.stdout)
            r = run_train(t / "pack", t / "tr", epochs=2, batch=32)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = sh(ROOT / "tools/nnue_export.py", "--run", t / "tr", "--pack", t / "pack", "--out", t / "n.bnn", "--report", t / "r.json", "--engine", ENGINE)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)

