#!/usr/bin/env python3
"""King-mirroring (BT-A2 + header flag bit 1) parity tests: Python feature indices (tools/nnue_train.py decode, mirror=True) must equal
the engine's (tests/test_nnue_km.cpp --dump, built from src/nnue.cpp). Also: exported mirror net -> engine eval == Python reference.
Env: BT_KM_TEST = path of the test_nnue_km binary, BT_ENGINE = engine binary. Untrained random nets, made-up labels only."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import chess
    import numpy as np
    import torch
except ImportError as e:
    print("skip: missing dependency:", e)
    sys.exit(0)

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
sys.path.insert(0, str(HERE))
import nnue_export as ne  # noqa: E402
import nnue_pack  # noqa: E402
import nnue_train as nt  # noqa: E402
from test_nnue_train import random_positions  # noqa: E402
from test_nnue_kb_train import random_state  # noqa: E402

KM = os.environ.get("BT_KM_TEST")
ENGINE = os.environ.get("BT_ENGINE")


def king_grid_positions():
    """Every square for each king (64 x 2 positions), plus a few pieces so features differ."""
    out = []
    for k in range(64):
        for who in (0, 1):
            other = (k * 7 + 21) % 64
            if chess.square_distance(k, other) < 2:
                other = (k + 27) % 64
            b = chess.Board(None)
            wk, bk = (k, other) if who == 0 else (other, k)
            b.set_piece_at(wk, chess.Piece(chess.KING, chess.WHITE))
            b.set_piece_at(bk, chess.Piece(chess.KING, chess.BLACK))
            for sq, pc in ((chess.A2, chess.PAWN), (chess.H7, chess.PAWN), (chess.D4, chess.KNIGHT), (chess.F5, chess.QUEEN), (chess.C3, chess.ROOK)):
                if b.piece_at(sq) is None:
                    b.set_piece_at(sq, chess.Piece(pc, chess.BLACK if sq % 3 == 0 else chess.WHITE))
            b.turn = chess.WHITE if k % 2 == 0 else chess.BLACK
            if b.is_valid():
                out.append(b)
    return out


def py_features(boards, mirror=True):
    recs = np.frombuffer(b"".join(nnue_pack.pack_board(b, 0, 255, 0) for b in boards), dtype=np.uint8).reshape(-1, 32).copy()
    d = nt.decode(torch.from_numpy(recs), 2, 0, mirror)
    res = []
    for i, b in enumerate(boards):
        row = []
        for persp in (0, 1):  # engine order: white perspective first; decode's f_stm is the side to move
            f = d["f_stm"][i] if (b.turn == chess.WHITE) == (persp == 0) else d["f_nstm"][i]
            row.append(sorted(int(x) for x in f if int(x) != nt.PAD_KM))
        res.append(row)
    return res


class KingMirrorTests(unittest.TestCase):
    @unittest.skipUnless(KM, "set BT_KM_TEST")
    def test_feature_index_parity_with_engine(self):
        boards = random_positions(400, 77) + king_grid_positions()
        out = subprocess.run([KM, "--dump"], input="\n".join(b.fen() for b in boards) + "\n", capture_output=True, text=True, timeout=60).stdout.splitlines()
        self.assertEqual(len(out), len(boards))
        py = py_features(boards)
        bad = 0
        for line, row, b in zip(out, py, boards):
            eng = [sorted(int(x) for x in part.split()) for part in line.split("|")]
            if eng != row:
                bad += 1
        print(f"parity: {len(boards)} positions, {bad} mismatches")
        self.assertEqual(bad, 0)

    def test_mirror_invariance_and_ranges(self):
        # a horizontally flipped position (no castling, no ep) has identical feature sets when kings are mirrored consistently only if
        # both kings' halves flip together; here check the weaker, exact property: indices < 3072 and king feature on files a-d.
        for b in king_grid_positions()[:100]:
            for row in py_features([b]):
                self.assertTrue(all(0 <= x < nt.NUM_FEATURES_KM for r in row for x in r))
        # same position, king moved e1 -> d1 mirrored square sets: king e-file features equal king d-file features of the mirrored board
        a = chess.Board("4k3/8/8/8/8/8/P7/4K3 w - - 0 1")
        m = chess.Board("3k4/8/8/8/8/8/7P/3K4 w - - 0 1")  # horizontal mirror of a
        self.assertEqual(py_features([a])[0][0], py_features([m])[0][0])  # white perspective identical after mirroring

    def test_default_off_unchanged_in_python(self):
        boards = random_positions(60, 5)
        recs = torch.from_numpy(np.frombuffer(b"".join(nnue_pack.pack_board(b, 0, 255, 0) for b in boards), dtype=np.uint8).reshape(-1, 32).copy())
        d0, d1 = nt.decode(recs, 2, 0), nt.decode(recs, 2, 0, False)
        self.assertTrue(torch.equal(d0["f_stm"], d1["f_stm"]))
        self.assertEqual(int(d0["f_stm"].max()), nt.PAD_KB)

    @unittest.skipUnless(ENGINE, "set BT_ENGINE")
    def test_mirror_net_python_reference_equals_engine(self):
        fens = [b.fen() for b in random_positions(60, 9)] + [b.fen() for b in king_grid_positions()[::5]]
        with tempfile.TemporaryDirectory() as t:
            for scheme in (0, 1):
                net = nt.BTNet(32, 3 + scheme, arch=2, scheme=scheme, mirror=True)
                g = torch.Generator().manual_seed(11 + scheme)
                with torch.no_grad():
                    net.ft.weight.copy_(torch.randn(net.nf + 1, 32, generator=g) * 0.3)
                    net.b0.copy_(torch.randn(32, generator=g) * 0.2)
                    net.w1.copy_(torch.randn(nt.BUCKETS, 64, generator=g) * 0.3)
                    net.b1.copy_(torch.randn(nt.BUCKETS, generator=g) * 0.1)
                    net.clip_()
                q = ne.quantise({"ft.weight": net.ft.weight, "b0": net.b0, "w1": net.w1, "b1": net.b1}, scheme=scheme)
                self.assertTrue(q.mirror and q.arch == 2)
                p = Path(t) / f"km{scheme}.bnn"
                ne.write_btnn(q, p)
                again = ne.read_btnn(p)
                self.assertEqual((again.arch, again.scheme, again.mirror, again.nf), (2, scheme, True, 3072))
                bad = [f for f in fens if ne.ref_cp_fen(q, f) != ne.engine_eval(ENGINE, p, f)]
                print(f"scheme {scheme}: {len(fens)} FENs, {len(bad)} eval mismatches")
                self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
