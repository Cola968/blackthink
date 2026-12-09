#!/usr/bin/env python3
"""The folded feature transformer must stay inside the BTNN export bounds."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import nnue_train as nt
import nnue_export as ne


class FactorBoundsTests(unittest.TestCase):
    def test_python_loader_rejects_pairwise_width_and_arch_that_cpp_rejects(self):
        for nf, h in ((nt.NUM_FEATURES_KB, 16), (nt.NUM_FEATURES, 32)):
            q = ne.QNet(np.zeros((nf, h), dtype=np.int64), np.zeros(h, dtype=np.int64),
                        np.zeros((nt.BUCKETS, h), dtype=np.int64), np.zeros(nt.BUCKETS, dtype=np.int64))
            with self.assertRaises(ValueError):
                q.check_bounds()
            with tempfile.TemporaryDirectory() as td:
                path = Path(td) / "malformed.bnn"
                ne.write_btnn(q, path)
                with self.assertRaises(ValueError):
                    ne.read_btnn(path)

    def test_folded_weights_stay_exportable_at_clip_extremes(self):
        for activation in (1, 2):
            net = nt.BTNet(32, 7, qat=True, arch=2, activation=activation, factorize=True)
            with torch.no_grad():
                net.ft.weight.zero_()
                net.factor.zero_()
                net.factor[0, 0] = nt.CLIP
                net.factor[1, 1] = -nt.CLIP
                for bucket in range(nt.KING_BUCKETS):
                    net.ft.weight[bucket * nt.NUM_FEATURES, 0] = nt.CLIP
                    net.ft.weight[bucket * nt.NUM_FEATURES + 1, 1] = -nt.CLIP
                    net.ft.weight[bucket * nt.NUM_FEATURES + 2, 2] = .25
                net.ft.weight[net.pad] = 100
            net.clip_()
            folded = nt.fold_factor(net.state_dict())
            q = ne.quantise(folded)
            self.assertLessEqual(np.abs(q.w0).max(), round(nt.CLIP * nt.QA))
            self.assertTrue(torch.equal(folded["ft.weight"][net.pad], torch.zeros(32)))
            for bucket in range(nt.KING_BUCKETS):
                self.assertEqual(float(folded["ft.weight"][bucket * nt.NUM_FEATURES + 2, 2]), .25)
            self.assertTrue(torch.equal(net.factor[0, 0], torch.tensor(nt.CLIP)))
            grid, *_ = net.grid_params()
            self.assertTrue(np.array_equal(np.rint(grid[:net.nf].detach().double().numpy() * nt.QA).astype(np.int64), q.w0[:net.nf]))


if __name__ == "__main__":
    unittest.main()
