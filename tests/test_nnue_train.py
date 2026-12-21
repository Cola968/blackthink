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
import struct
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
        cmd += [f"--{k.replace('_', '-')}"] + ([] if v is True else [str(v)])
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


class A3Tests(unittest.TestCase):
    def test_a3_mirror_feature_mapping_matches_independent_board_oracle(self):
        positions = random_positions(80, 313)
        recs = [npk.pack_board(b, 0, npk.WDL_UNKNOWN, i) for i, b in enumerate(positions)]
        d = nt.decode(torch.from_numpy(np.frombuffer(b"".join(recs), dtype=np.uint8).reshape(-1, 32).copy()), 3, 0)

        def expected(board, perspective):
            king = board.king(perspective)
            ko = king if perspective == chess.WHITE else chess.square_mirror(king)
            mirror = chess.square_file(ko) >= 4
            file = chess.square_file(ko)
            folded_file = 7 - file if mirror else file
            bucket = (chess.square_rank(ko) // 2) * 2 + folded_file // 2
            out = []
            for sq, piece in board.piece_map().items():
                rel = 0 if piece.color == perspective else 1
                oriented = sq if perspective == chess.WHITE else chess.square_mirror(sq)
                if mirror:
                    oriented ^= 7
                out.append(bucket * 768 + rel * 384 + (piece.piece_type - 1) * 64 + oriented)
            return sorted(out)

        for i, board in enumerate(positions):
            got_stm = sorted(x for x in d["f_stm"][i].tolist() if x != nt.PAD_KB)
            got_nstm = sorted(x for x in d["f_nstm"][i].tolist() if x != nt.PAD_KB)
            self.assertEqual(got_stm, expected(board, board.turn))
            self.assertEqual(got_nstm, expected(board, not board.turn))

    def test_wide_a3_initialization_preserves_quantized_eval_and_has_gradients(self):
        parent = nt.BTNet(512, 991, qat=True, arch=3)
        with torch.no_grad():
            parent.ft.weight.zero_()
            parent.b0.fill_(0.5)
            parent.w1.zero_()
            parent.b1.fill_(0.1)
        parent_state = parent.state_dict()
        wide_state = nt.widen_a3_state(parent_state, 768)
        wide = nt.BTNet(768, 991, qat=True, arch=3)
        wide.load_state_dict(wide_state, strict=True)

        boards = random_positions(20, 992)
        recs = [npk.pack_board(b, 2000, 2, i) for i, b in enumerate(boards)]
        d = nt.decode(torch.from_numpy(np.frombuffer(b"".join(recs), dtype=np.uint8).reshape(-1, 32).copy()), 3, 0)
        q_parent = ne.quantise({k: parent_state[k] for k in ("ft.weight", "b0", "w1", "b1")}, arch=3)
        q_wide = ne.quantise({k: wide_state[k] for k in ("ft.weight", "b0", "w1", "b1")}, arch=3)
        self.assertTrue(torch.equal(ne.quantised_cp_batch(q_parent, d), ne.quantised_cp_batch(q_wide, d)))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "wide-a3.bnn"
            ne.write_btnn(q_wide, p)
            image = p.read_bytes()
            self.assertEqual(struct.unpack_from("<III", image, 4), (3, 3, 3))
            roundtrip = ne.read_btnn(p)
            self.assertEqual(roundtrip.arch, 3)
            self.assertTrue(torch.equal(ne.quantised_cp_batch(q_wide, d), ne.quantised_cp_batch(roundtrip, d)))

        # Match both the trainer default and Claude's Gen16 learning rate.
        # Quantization can delay when a zero output channel becomes nonzero, so
        # bound the test and report a deterministic failure if gradients stall.
        for lr in (1e-3, 2e-4):
            candidate = nt.BTNet(768, 991, qat=True, arch=3)
            candidate.load_state_dict(wide_state, strict=True)
            optimizer = torch.optim.AdamW(
                [candidate.ft.weight, candidate.b0, candidate.w1, candidate.b1],
                lr=lr, weight_decay=0.0)
            candidate.zero_grad(set_to_none=True)
            nt.loss_of(candidate, d, 0.0).backward()
            added_w1_grad = (candidate.w1.grad[:, 512:768].abs().sum() +
                             candidate.w1.grad[:, 768 + 512:768 + 768].abs().sum())
            self.assertGreater(float(added_w1_grad), 0.0, f"no added output gradient at lr={lr}")

            active_added_output = False
            for _ in range(512):
                optimizer.step()
                candidate.clip_()
                _, _, q_w1, _ = candidate.grid_params()
                active_added_output = bool(torch.count_nonzero(q_w1[:, 512:768]).item() or
                                           torch.count_nonzero(q_w1[:, 768 + 512:768 + 768]).item())
                if active_added_output:
                    break
                optimizer.zero_grad(set_to_none=True)
                nt.loss_of(candidate, d, 0.0).backward()
            self.assertTrue(active_added_output,
                            f"AdamW never activated a quantized added output channel at lr={lr}")
            optimizer.zero_grad(set_to_none=True)
            nt.loss_of(candidate, d, 0.0).backward()
            self.assertGreater(float(candidate.ft.weight.grad[:nt.NUM_FEATURES_KB, 512:].abs().sum()), 0.0,
                               f"no added feature-row gradient at lr={lr}")
            self.assertGreater(float(candidate.b0.grad[512:].abs().sum()), 0.0,
                               f"no added bias gradient at lr={lr}")

    def test_a3_wide_cli_warm_start_uses_expanded_checkpoint(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            pack = make_pack(root / "pack", random_positions(800, 119), 120, val_games=2, games=8)
            parent = nt.BTNet(512, 991, qat=True, arch=3)
            source = root / "a3-h512.pt"
            torch.save({
                "model": parent.state_dict(),
                "step": 17,
                "config": {"arch": "BT-A3", "hidden": 512, "bucket_scheme": 0,
                           "qat": True, "residual": False},
            }, source)
            run = root / "a3-h640-run"
            result = run_train(pack, run, arch=3, hidden=640, qat=True, widen_init=True,
                               init_checkpoint=source, stop_after_steps=1, lr=0)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            trained = torch.load(run / "checkpoint.pt", map_location="cpu", weights_only=True)
            self.assertEqual(trained["step"], 1)
            self.assertEqual(trained["model"]["ft.weight"].shape, (nt.NUM_FEATURES_KB + 1, 640))
            self.assertTrue(json.loads((run / "config.json").read_text())["widen_init"])
            expected = nt.widen_a3_state(parent.state_dict(), 640)
            for key, tensor in expected.items():
                self.assertTrue(torch.equal(trained["model"][key], tensor), key)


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

    def test_warm_start_transfers_weights_only(self):
        a, b, c = (Path(self.tmp.name) / n for n in ("ws_src", "ws_dst", "ws_bad"))
        self.assertEqual(run_train(self.pack, a, epochs=2, qat=True).returncode, 0)
        src = a / "checkpoint.pt"
        # lr 0: the warm-started run must end with exactly the source weights (and have a fresh step counter)
        r = run_train(self.pack, b, epochs=1, qat=True, lr=0, init_checkpoint=src)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("initialized model from checkpoint", r.stdout)
        sa, sb = torch.load(src, weights_only=True), torch.load(b / "checkpoint.pt", weights_only=True)
        self.assertTrue(all(torch.equal(sa["model"][k], sb["model"][k]) for k in sa["model"]))
        self.assertTrue(json.loads((b / "config.json").read_text())["init_checkpoint_sha256"])
        # QAT mode / size mismatch is refused
        self.assertNotEqual(run_train(self.pack, c, epochs=1, init_checkpoint=src).returncode, 0)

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
        err = ne.float_vs_quantised(net, q, data, batch=32, forward="grid")
        self.assertLess(err["max_abs_cp"], 1.1, err)  # integer centipawn truncation contributes < 1 cp

    def test_qat_fidelity_saturated_net(self):
        # Q3-FID on a net whose hidden units sit at both clamp ends (large weights): the grid forward must still equal the integer reference
        # (< 1.1 cp) while the plain float forward of the same weights must NOT (otherwise the test could not tell the two apart).
        net = nt.BTNet(64, 5, qat=True)
        g = torch.Generator().manual_seed(11)
        with torch.no_grad():
            net.ft.weight.copy_(torch.randn(nt.NUM_FEATURES + 1, 64, generator=g) * 0.45)
            net.ft.weight[nt.PAD] = 0
            net.b0.copy_(torch.randn(64, generator=g) * 0.4)
            net.w1.copy_(torch.randn(nt.BUCKETS, 128, generator=g) * 0.5)
            net.b1.copy_(torch.randn(nt.BUCKETS, generator=g) * 0.8)
        sd = net.state_dict()
        q = ne.quantise({"ft.weight": sd["ft.weight"], "b0": sd["b0"], "w1": sd["w1"], "b1": sd["b1"]})
        # the training grid IS the export grid: integers recovered from the fake-quantised tensors equal the exported integers exactly
        with torch.no_grad():
            g0, gb0, g1, gb1 = [t.double() for t in net.grid_params()]
        self.assertTrue(np.array_equal(np.rint(g0[:nt.NUM_FEATURES].numpy() * nt.QA).astype(np.int64), q.w0[:nt.NUM_FEATURES]))
        self.assertTrue(np.array_equal(np.rint(gb0.numpy() * nt.QA).astype(np.int64), q.b0))
        self.assertTrue(np.array_equal(np.rint(g1.numpy() * nt.QB).astype(np.int64), q.w1))
        self.assertTrue(np.array_equal(np.rint(gb1.numpy() * nt.QA * nt.QA * nt.QB).astype(np.int64), q.b1))
        positions = random_positions(300, 23)
        data = np.frombuffer(b"".join(npk.pack_board(b, 0, 1, i) for i, b in enumerate(positions)), dtype=np.uint8).reshape(-1, 32).copy()
        d = nt.decode(torch.from_numpy(data))
        acc = (net.b0 + net.ft(d["f_stm"])).detach()
        self.assertGreater(float((acc < 0).float().mean()), 0.1)
        self.assertGreater(float((acc > 1).float().mean()), 0.1)
        grid = ne.float_vs_quantised(net, q, data, batch=64, forward="grid")
        plain = ne.float_vs_quantised(net, q, data, batch=64, forward="plain")
        self.assertLess(grid["max_abs_cp"], 1.1, grid)
        self.assertGreater(plain["mean_abs_cp"], 3 * grid["mean_abs_cp"], (plain, grid))

    def test_network_key_and_pack_dedup_flag(self):
        b1 = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
        b2 = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w - - 5 9")  # same placement and side to move, other castling rights/clocks
        b3 = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1")
        k = lambda b: npk.network_key(npk.pack_board(b, 10, 1, 0))  # noqa: E731
        self.assertEqual(k(b1), k(b2))
        self.assertNotEqual(k(b1), k(b3))
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t) / "p", random_positions(60, 4), 4)
            m = json.loads((pack / "manifest.json").read_text())
            self.assertEqual(npk.verify_pack(pack)["label_source"], "own")  # old manifests without a dedup field still verify
            # claim network de-duplication but plant a duplicate row in the train shard: verify must refuse
            shard = pack / "train-000.btd"
            data = shard.read_bytes()
            shard.write_bytes(data + data[:32])
            m["dedup"] = "network"
            for f in m["files"]:
                if f["file"] == "train-000.btd":
                    f["rows"] += 1
                    f["sha256"] = file_digest(shard)
            m["rows"]["train"] += 1
            (pack / "manifest.json").write_text(canonical(m))
            with self.assertRaisesRegex(ValueError, "network key"):
                npk.verify_pack(pack)

    def test_datagen_refuses_single_colour_sampling(self):
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "nnue_datagen.py"), "--engine", "none", "--source-commit", "x", "--out", "none",
                            "--games", "1", "--sample-every", "4"], capture_output=True, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("same side to move", r.stderr)

    def test_save_best_and_export_from_best(self):
        out = Path(self.tmp.name) / "run_best"
        r = run_train(self.pack, out, epochs=4, save_best=True, qat=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        best = torch.load(out / "best.pt", map_location="cpu", weights_only=True)
        vals = [json.loads(l)["val_loss"] for l in (out / "metrics.jsonl").read_text().splitlines() if '"val_loss"' in l]
        self.assertAlmostEqual(best["val_loss"], min(vals), places=9)
        rep = Path(self.tmp.name) / "rep_best.json"
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "nnue_export.py"), "--run", str(out), "--pack", str(self.pack), "--out",
                            str(Path(self.tmp.name) / "best.bnn"), "--report", str(rep), "--checkpoint", "best.pt"], capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        report = json.loads(rep.read_text())
        self.assertTrue(report["qat_run"])
        self.assertLessEqual(report["fidelity_export_grid"]["max_abs_cp"], 1.1)
        self.assertEqual(report["trained_steps"], best["step"])

    def test_bounds_are_enforced_by_the_exporter(self):
        z = lambda *s: np.zeros(s, dtype=np.int64)  # noqa: E731
        ok = ne.QNet(z(768, 16), z(16), z(8, 32), z(8))
        ok.check_bounds()
        legacy_max = ne.QNet(z(768, 512), z(512), z(8, 1024), z(8))
        legacy_max.check_bounds()
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "h512.bnn"
            ne.write_btnn(legacy_max, p)
            self.assertEqual(ne.read_btnn(p).hidden, 512)
        too_wide = ne.QNet(z(768, 768), z(768), z(8, 1536), z(8))
        with self.assertRaises(ValueError):
            too_wide.check_bounds()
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

    def test_python_a3_wide_reference_equals_engine_v3(self):
        rng = np.random.default_rng(771)
        q = ne.QNet(rng.integers(-2, 3, size=(nt.NUM_FEATURES_KB, 640), dtype=np.int16).astype(np.int64),
                    np.zeros(640, dtype=np.int64),
                    rng.integers(-4, 5, size=(8, 1280), dtype=np.int16).astype(np.int64),
                    np.zeros(8, dtype=np.int64), arch=3)
        fens = [b.fen() for b in random_positions(12, 772)] + [
            "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
            "4k3/8/8/8/8/8/8/4K3 b - - 0 1"]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a3-h640-v3.bnn"
            ne.write_btnn(q, p)
            image = p.read_bytes()
            self.assertEqual(struct.unpack_from("<III", image, 4), (3, 3, 3))
            bad = [(fen, ne.ref_cp_fen(q, fen), ne.engine_eval(ENGINE, p, fen)) for fen in fens]
            self.assertEqual([(fen, ref, got) for fen, ref, got in bad if ref != got], [])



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
            pm = json.loads((t / "pack/manifest.json").read_text())
            self.assertEqual(pm["dedup"], "network")
            self.assertGreater(pm["stm_black_fraction"], 0.3)  # default sample step 3 samples both colours
            self.assertLess(pm["stm_black_fraction"], 0.7)
            self.assertEqual(sh(ROOT / "tools/nnue_pack.py", "verify", "--pack", t / "pack").returncode, 0)
            # the generator is resumable and byte-compatible: a second call with more games only plays the new ones
            r = sh(ROOT / "tools/nnue_datagen.py", "--engine", ENGINE, "--source-commit", commit, "--out", t / "run", "--games", 26,
                   "--workers", 2, "--nodes", 2000)
            self.assertIn("24 games already complete", r.stdout)
            r = run_train(t / "pack", t / "tr", epochs=2, batch=32)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = sh(ROOT / "tools/nnue_export.py", "--run", t / "tr", "--pack", t / "pack", "--out", t / "n.bnn", "--report", t / "r.json", "--engine", ENGINE)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_playout_cap_randomisation_caps(self):
        import argparse
        import chess.engine
        import nnue_data as nd
        commit = "0123456789abcdef0123456789abcdef01234567"
        mk = lambda **kw: argparse.Namespace(engine=ENGINE, source_commit=commit, seed=7, nodes=1000, hash_mb=16, random_plies=8,  # noqa: E731
                                              max_plies=60, sample_every=3, games=1, **kw)
        base = nd.make_config(mk())
        self.assertNotIn("fast_nodes", base)  # absent key = behaviour and config unchanged
        with self.assertRaises(ValueError):
            nd.make_config(mk(fast_nodes=1000))
        cfg = nd.make_config(mk(fast_nodes=100))
        self.assertEqual(cfg["fast_nodes"], 100)
        caps = []
        real = chess.engine.SimpleEngine.play

        def spy(self_, board, limit, **kw):
            caps.append((len(board.move_stack), limit.nodes))
            return real(self_, board, limit, **kw)

        chess.engine.SimpleEngine.play = spy
        try:
            rec = nd.validate_game(nd.simulate(ENGINE, cfg, 0), cfg)
            self.assertEqual(caps[0][0], 8)  # random plies are not searched
            for ply, cap in caps:
                self.assertEqual(cap, 1000 if (ply - 8) % 3 == 0 else 100, (ply, cap))
            self.assertEqual([s_["ply"] for s_ in rec["samples"]], list(range(8, len(rec["moves"]), 3)))
            caps.clear()
            nd.simulate(ENGINE, base, 0)
            self.assertTrue(all(cap == 1000 for _, cap in caps))
        finally:
            chess.engine.SimpleEngine.play = real


def engine_lines(engine, cmds):
    out = subprocess.run([str(engine)], input="\n".join(cmds + ["quit"]) + "\n", capture_output=True, text=True, timeout=120).stdout
    return out.splitlines()


@unittest.skipUnless(ENGINE, "set BT_ENGINE for the classical-port / hybrid tests")
class HybridTests(unittest.TestCase):
    def test_classical_port_equals_engine(self):
        boards = random_positions(400, 21)
        fens = [b.fen() for b in boards] + ["r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
                                            "4k3/8/8/8/8/8/PPPPPPPP/3QK3 b - - 0 1", "4kb2/8/8/8/8/8/8/2B1KB2 w - - 0 1"]
        cmds = []
        for f in fens:
            cmds += [f"position fen {f}", "eval"]
        got = [int(l.split()[3]) for l in engine_lines(ENGINE, cmds) if l.startswith("info string eval ") and "classical" in l]
        recs = [npk.pack_board(chess.Board(f), 0, 1, 0) for f in fens]
        d = nt.decode(torch.from_numpy(np.frombuffer(b"".join(recs), dtype=np.uint8).reshape(-1, 32).copy()))
        mine = [int(x) for x in d["classical"].tolist()]
        self.assertEqual(len(got), len(fens))
        bad = [(f, a, b) for f, a, b in zip(fens, got, mine) if a != b]
        self.assertEqual(bad, [], "Python port of the classical evaluation differs from the engine")

    def test_residual_training_export_and_engine_hybrid(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            pack = make_pack(t / "pack", random_positions(2400, 31), 31, val_games=2, games=8)
            r = run_train(pack, t / "run", epochs=3, qat=True, residual=True, save_best=True)
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            self.assertTrue(json.loads((t / "run" / "config.json").read_text()).get("residual"))
            rep = t / "rep.json"
            e = subprocess.run([sys.executable, str(ROOT / "tools" / "nnue_export.py"), "--run", str(t / "run"), "--checkpoint", "best.pt", "--pack",
                                str(pack), "--out", str(t / "n.bnn"), "--report", str(rep), "--engine", str(ENGINE)], capture_output=True, text=True, timeout=600)
            self.assertEqual(e.returncode, 0, e.stderr[-800:])
            self.assertTrue(json.loads(rep.read_text())["residual_run"])
            q = ne.read_btnn(t / "n.bnn")
            fens = [b.fen() for b in random_positions(80, 41)]
            cmds = [f"setoption name EvalFile value {t / 'n.bnn'}", "setoption name EvalMode value hybrid"]
            for f in fens:
                cmds += [f"position fen {f}", "eval"]
            lines = [l for l in engine_lines(ENGINE, cmds) if l.startswith("info string eval ") and "NNUE" in l]
            self.assertEqual(len(lines), len(fens))
            recs = [npk.pack_board(chess.Board(f), 0, 1, 0) for f in fens]
            d = nt.decode(torch.from_numpy(np.frombuffer(b"".join(recs), dtype=np.uint8).reshape(-1, 32).copy()))
            bad = [(f, int(l.split()[3]), ne.ref_cp_fen(q, f) + int(c)) for f, l, c in zip(fens, lines, d["classical"].tolist())]
            bad = [x for x in bad if x[1] != x[2]]
            self.assertEqual(bad, [], "engine hybrid evaluation != Python integer reference + classical")


if __name__ == "__main__":
    unittest.main(verbosity=2)

