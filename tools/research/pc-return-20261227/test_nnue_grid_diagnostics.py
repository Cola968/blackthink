import unittest
import numpy as np
from nnue_grid_diagnostics import compare, stats

CFG = dict(arch="BT-A2", hidden=16, qat=True, bucket_scheme=1)
def model():
    return dict([("ft.weight", np.zeros((6145, 16))),
                 ("b0", np.zeros(16)), ("w1", np.zeros((8, 32))), ("b1", np.zeros(8))])

class GridDiagnosticTests(unittest.TestCase):
    def test_subgrid_stagnation(self):
        a,b=model(),model()
        b["w1"][3,0] = .45/64
        r=compare(a,b,CFG,CFG)
        self.assertTrue(r["all_export_grid_values_unchanged"])
        d=r["tensors"]["w1"]["output_buckets"][3]
        self.assertEqual(d["unchanged_integer_moved_at_least_quarter_grid"],1)
        self.assertEqual(d["unchanged_integer_near_boundary_within_0_1_grid"],1)

    def test_crossed_boundary_and_ties(self):
        self.assertEqual(stats(np.array([0.,1.]),np.array([.5,1.5]),1)["integer_changed"],1)
        a,b=model(),model()
        b["w1"][3,0] = .51/64
        b["ft.weight"][768,0] = .51/255
        r=compare(a,b,CFG,CFG)
        self.assertFalse(r["all_export_grid_values_unchanged"])
        self.assertEqual(r["tensors"]["w1"]["output_buckets"][3]["integer_changed"],1)
        self.assertEqual(r["tensors"]["ft.weight"]["king_buckets"][1]["integer_changed"],1)

    def test_shape_and_nonfinite(self):
        a,b=model(),model(); b["b0"][0]=np.nan
        with self.assertRaises(ValueError): compare(a,b,CFG,CFG)
        b=model(); b["w1"]=np.zeros((7,32))
        with self.assertRaises(ValueError): compare(a,b,CFG,CFG)

    def test_reject_incompatible_metadata(self):
        with self.assertRaises(ValueError): compare(model(),model(),CFG,dict(CFG,bucket_scheme=0))
        with self.assertRaises(ValueError): compare(model(),model(),CFG,dict(CFG,virtual_features=True))

    def test_reject_nonzero_padding(self):
        a,b=model(),model(); b["ft.weight"][-1,0]=1
        with self.assertRaises(ValueError): compare(a,b,CFG,CFG)

if __name__=="__main__":
    unittest.main()
