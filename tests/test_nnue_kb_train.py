#!/usr/bin/env python3
"""BT-A2 (king buckets, material output buckets) trainer/exporter/engine tests. Needs torch + python-chess + numpy and BT_ENGINE.
Untrained random nets and made-up labels only; these tests exercise machinery and prove nothing about strength."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import chess  # noqa: F401
    import numpy as np
    import torch
except ImportError as e:
    print("skip: missing dependency:", e)
    sys.exit(0)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(HERE))
import nnue_export as ne  # noqa: E402
import nnue_train as nt  # noqa: E402
import nnue_pack  # noqa: E402
from test_nnue_train import make_pack, random_positions, run_train  # noqa: E402

ENGINE = os.environ.get("BT_ENGINE")


def random_state(arch, H, seed, activation=1):
    net = nt.BTNet(H, seed, arch=arch, activation=activation)
    g = torch.Generator().manual_seed(seed + 100)
    with torch.no_grad():
        net.ft.weight.copy_(torch.randn(net.nf + 1, H, generator=g) * (0.18 if arch == 3 else 0.3))  # A3: 88-term accumulator bound
        net.b0.copy_(torch.randn(H, generator=g) * 0.2)
        net.w1.copy_(torch.randn(*net.w1.shape, generator=g) * 0.3)
        net.b1.copy_(torch.randn(nt.BUCKETS, generator=g) * 0.1)
        net.clip_()
    return net


class A2Tests(unittest.TestCase):
    def test_widen_is_function_preserving_in_python(self):
        a1 = random_state(1, 32, 1)
        a2 = nt.BTNet(32, 2, arch=2)
        a2.load_state_dict(nt.widen_to_kb(a1.state_dict()))
        from nnue_pack import pack_board
        rec = np.frombuffer(b"".join(pack_board(b, 0, 255, 0) for b in random_positions(200, 5)), dtype=np.uint8).reshape(-1, 32).copy()
        r = torch.from_numpy(rec)
        with torch.no_grad():
            d1, d2 = nt.decode(r, 1, 0), nt.decode(r, 2, 0)
            p1 = a1(d1["f_stm"], d1["f_nstm"], d1["bucket"], qat=False)
            p2 = a2(d2["f_stm"], d2["f_nstm"], d2["bucket"], qat=False)
        self.assertTrue(torch.allclose(p1, p2, atol=1e-5), float((p1 - p2).abs().max()))

    @unittest.skipUnless(ENGINE, "set BT_ENGINE")
    def test_python_reference_equals_engine_a2(self):
        fens = [b.fen() for b in random_positions(80, 21)] + [
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 b - - 0 1",
            "4k3/8/8/8/8/8/8/4K2R w K - 0 1", "7k/8/8/8/8/8/8/K7 w - - 0 1"]
        with tempfile.TemporaryDirectory() as t:
            for scheme, act in ((0, 1), (1, 1), (0, 2), (1, 2)):
                for H in (32, 256):
                    net = random_state(2, H, 7 + H + scheme + act, act)
                    q = ne.quantise({"ft.weight": net.ft.weight, "b0": net.b0, "w1": net.w1, "b1": net.b1}, scheme=scheme)
                    self.assertEqual(q.activation, act)
                    p = Path(t) / f"a2_{scheme}_{act}_{H}.bnn"
                    ne.write_btnn(q, p)
                    again = ne.read_btnn(p)
                    self.assertEqual((again.arch, again.scheme, again.activation), (2, scheme, act))
                    bad = [(f, ne.ref_cp_fen(q, f), ne.engine_eval(ENGINE, p, f)) for f in fens]
                    bad = [x for x in bad if x[1] != x[2]]
                    self.assertEqual(bad, [], f"scheme {scheme} act {act} H {H}: Python reference and engine disagree")

    @unittest.skipUnless(ENGINE, "set BT_ENGINE")
    def test_widened_net_equals_a1_net_in_engine(self):
        fens = [b.fen() for b in random_positions(60, 33)]
        a1 = random_state(1, 32, 11)
        wide = nt.widen_to_kb(a1.state_dict())
        with tempfile.TemporaryDirectory() as t:
            q1 = ne.quantise({"ft.weight": a1.ft.weight, "b0": a1.b0, "w1": a1.w1, "b1": a1.b1})
            q2 = ne.quantise({"ft.weight": wide["ft.weight"], "b0": wide["b0"], "w1": wide["w1"], "b1": wide["b1"]})
            p1, p2 = Path(t) / "a1.bnn", Path(t) / "a2.bnn"
            ne.write_btnn(q1, p1)
            ne.write_btnn(q2, p2)
            e1 = [ne.engine_eval(ENGINE, p1, f) for f in fens]
            e2 = [ne.engine_eval(ENGINE, p2, f) for f in fens]
            self.assertEqual(e1, e2)

    @unittest.skipUnless(ENGINE, "set BT_ENGINE")
    def test_train_export_smoke_a2(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t) / "pack", random_positions(900, 4), 4)
            for scheme in (0, 1):
                out = Path(t) / f"run{scheme}"
                r = run_train(pack, out, epochs=2, arch=2, bucket_scheme=scheme, qat=True, save_best=True)
                self.assertEqual(r.returncode, 0, r.stdout[-400:] + r.stderr[-400:])
                cfg = json.loads((out / "config.json").read_text())
                self.assertEqual((cfg["arch"], cfg["bucket_scheme"]), ("BT-A2", scheme))
                rep = Path(t) / f"rep{scheme}.json"
                import subprocess
                e = subprocess.run([sys.executable, str(ROOT / "tools" / "nnue_export.py"), "--run", str(out), "--pack", str(pack), "--out", str(Path(t) / f"n{scheme}.bnn"),
                                    "--report", str(rep), "--engine", ENGINE, "--checkpoint", "best.pt"], capture_output=True, text=True, timeout=600)
                self.assertEqual(e.returncode, 0, e.stdout[-600:] + e.stderr[-600:])
                j = json.loads(rep.read_text())
                self.assertEqual(j["engine_cross_check"]["mismatches"], 0)
                self.assertLessEqual(j["fidelity_export_grid"]["max_abs_cp"], 1.1)
                self.assertEqual(j["arch"], "BT-A2")

    @unittest.skipUnless(ENGINE, "set BT_ENGINE")
    def test_train_export_smoke_pairwise(self):
        import subprocess
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t) / "pack", random_positions(900, 8), 8)
            out = Path(t) / "run"
            r = run_train(pack, out, epochs=2, arch=2, hidden=32, activation="pairwise", qat=True, save_best=True)
            self.assertEqual(r.returncode, 0, r.stdout[-400:] + r.stderr[-400:])
            rep = Path(t) / "rep.json"
            e = subprocess.run([sys.executable, str(ROOT / "tools" / "nnue_export.py"), "--run", str(out), "--pack", str(pack), "--out", str(Path(t) / "n.bnn"),
                                "--report", str(rep), "--engine", ENGINE, "--checkpoint", "best.pt"], capture_output=True, text=True, timeout=600)
            self.assertEqual(e.returncode, 0, e.stdout[-600:] + e.stderr[-600:])
            j = json.loads(rep.read_text())
            self.assertEqual((j["activation"], j["engine_cross_check"]["mismatches"]), ("pairwise", 0))
            self.assertLessEqual(j["fidelity_export_grid"]["max_abs_cp"], 1.1)
            # a pairwise net cannot seed a SCReLU run (different L1 shape)
            r2 = run_train(pack, Path(t) / "bad", epochs=1, arch=2, hidden=32, qat=True, init_checkpoint=out / "best.pt")
            self.assertNotEqual(r2.returncode, 0)

    @unittest.skipUnless(ENGINE, "set BT_ENGINE")
    def test_warm_start_a1_to_a2_trains(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t) / "pack", random_positions(900, 6), 6)
            r1 = run_train(pack, Path(t) / "a1", epochs=1, qat=True, save_best=True)
            self.assertEqual(r1.returncode, 0, r1.stdout[-300:] + r1.stderr[-300:])
            r2 = run_train(pack, Path(t) / "a2", epochs=1, qat=True, arch=2, init_checkpoint=Path(t) / "a1" / "best.pt")
            self.assertEqual(r2.returncode, 0, r2.stdout[-300:] + r2.stderr[-300:])
            self.assertIn("initialized model from checkpoint", r2.stdout)

    def test_factorization_folds_exactly_and_trains_the_factor(self):
        H = 32
        plain = random_state(2, H, 3)
        fac = nt.BTNet(H, 3, arch=2, factorize=True)
        sd = dict(plain.state_dict())
        g = torch.Generator().manual_seed(9)
        sd["factor"] = torch.randn(nt.NUM_FEATURES, H, generator=g) * 0.05
        fac.load_state_dict(sd)
        folded = nt.BTNet(H, 3, arch=2)
        folded.load_state_dict(nt.fold_factor(fac.state_dict()))
        n = 16
        f = torch.randint(0, nt.NUM_FEATURES_KB, (n, 12), generator=g)
        f[:, 8:] = nt.PAD_KB
        bucket = torch.randint(0, nt.BUCKETS, (n,), generator=g)
        for qat in (False, True):
            self.assertTrue(torch.equal(fac(f, f.flip(0), bucket, qat=qat), folded(f, f.flip(0), bucket, qat=qat)), f"qat={qat}")
        fac(f, f.flip(0), bucket, qat=False).sum().backward()
        self.assertGreater(float(fac.factor.grad.abs().sum()), 0.0)
        self.assertEqual(float(nt.fold_factor(fac.state_dict())["ft.weight"][nt.PAD_KB].abs().max()), 0.0)

    def test_widen_a2_to_a3_is_function_preserving_in_python(self):
        a2 = random_state(2, 32, 4)
        a3 = nt.BTNet(32, 4, arch=3)
        a3.load_state_dict(nt.widen_to_pf(a2.state_dict()))
        fens = [b.fen() for b in random_positions(60, 5)]
        rec = np.stack([np.frombuffer(nnue_pack.pack_board(chess.Board(f), 0, nnue_pack.WDL_UNKNOWN, 0), dtype=np.uint8) for f in fens])
        r = torch.from_numpy(rec.copy())
        d2, d3 = nt.decode(r, 2, 0), nt.decode(r, 3, 0)
        self.assertEqual(d3["f_stm"].shape[1], 64 + nt.PAWN_SLOTS)
        self.assertTrue(torch.equal(a2(d2["f_stm"], d2["f_nstm"], d2["bucket"], qat=False), a3(d3["f_stm"], d3["f_nstm"], d3["bucket"], qat=False)))

    @unittest.skipUnless(ENGINE, "set BT_ENGINE")
    def test_python_reference_equals_engine_a3(self):
        fens = [b.fen() for b in random_positions(120, 41)] + [
            "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 b - - 0 1",
            "4k3/pp3ppp/2p5/3pP3/3P4/2P5/PP3PPP/4K3 w - d6 0 1", "4k3/8/8/3P4/8/8/8/4K3 w - - 0 1", "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"]
        with tempfile.TemporaryDirectory() as t:
            for scheme, act in ((0, 1), (1, 2)):
                for H in (32, 64):
                    net = random_state(3, H, 17 + H + scheme + act, act)
                    q = ne.quantise({"ft.weight": net.ft.weight, "b0": net.b0, "w1": net.w1, "b1": net.b1}, scheme=scheme)
                    self.assertEqual(q.arch, 3)
                    p = Path(t) / f"a3_{scheme}_{act}_{H}.bnn"
                    ne.write_btnn(q, p)
                    again = ne.read_btnn(p)
                    self.assertEqual((again.arch, again.scheme, again.activation), (3, scheme, act))
                    bad = [(f, ne.ref_cp_fen(q, f), ne.engine_eval(ENGINE, p, f)) for f in fens]
                    bad = [x for x in bad if x[1] != x[2]]
                    self.assertEqual(bad, [], f"A3 scheme {scheme} act {act} H {H}: Python reference and engine disagree")

    def test_warm_start_a2_to_a3_trains(self):
        with tempfile.TemporaryDirectory() as t:
            pack = make_pack(Path(t) / "pack", random_positions(900, 8), 8)
            r1 = run_train(pack, Path(t) / "a2", epochs=1, qat=True, arch=2, save_best=True)
            self.assertEqual(r1.returncode, 0, r1.stdout[-300:] + r1.stderr[-300:])
            r2 = run_train(pack, Path(t) / "a3", epochs=1, qat=True, arch=3, init_checkpoint=Path(t) / "a2" / "best.pt")
            self.assertEqual(r2.returncode, 0, r2.stdout[-300:] + r2.stderr[-300:])
            self.assertIn("initialized model from checkpoint", r2.stdout)


if __name__ == "__main__":
    unittest.main()
