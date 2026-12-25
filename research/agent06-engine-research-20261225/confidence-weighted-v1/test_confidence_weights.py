"""Synthetic-only tests. No real chess positions, labels, or project model."""
import unittest
from confidence_weights import *

def row(i,c20=0,c80=0,b=0):
    return {"id":f"synth{i:05d}","bucket":b,"cp20":c20,"cp80":c80}

class TestSyntheticWeights(unittest.TestCase):
    def test_kernel_endpoints_and_symmetry(self):
        self.assertEqual(raw_q(0,0),Q)
        self.assertEqual(raw_q(0,100),5*Q//8)
        self.assertEqual(raw_q(100,0),raw_q(0,100))
        self.assertEqual(raw_q(-1000,2000),raw_q(-1000,1000))
        self.assertGreater(raw_q(-1000,1000),Q//4)
    def test_monotonic_raw(self):
        self.assertEqual(sorted([raw_q(0,x) for x in range(1001)],reverse=True),
                         [raw_q(0,x) for x in range(1001)])
    def test_stratum_and_total_mass(self):
        rows=[row(i,1000*i%201-100,i%9,b=i%4) for i in range(128)]
        weights=weight_rows(rows)
        self.assertEqual(sum(weights),len(rows)*Q)
        for b in range(4):
            self.assertEqual(sum(w for r,w in zip(rows,weights) if r["bucket"]==b),32*Q)
        self.assertEqual(weight_rows(rows),weights)
    def test_normalization_monotonic_and_permutation(self):
        rows=[row(i,i*20,0) for i in range(40)]
        weights=weight_rows(rows)
        self.assertEqual(weights,sorted(weights,reverse=True))
        self.assertEqual(dict(zip([r["id"] for r in rows],weights)),
                         dict(zip([r["id"] for r in reversed(rows)],weight_rows(reversed(rows)))))
    def test_equal_input(self):
        rows=[row(i,200,0) for i in range(32)]
        self.assertEqual(weight_rows(rows),[Q]*32)
    def test_sparse_stratum(self):
        rows=[row(i,20*i,0) for i in range(15)]+[row(i,10*i,50,b=1) for i in range(15,35)]
        weights=weight_rows(rows)
        self.assertEqual(weights[:15],[Q]*15)
        self.assertEqual(sum(weights[15:]),20*Q)
    def test_preflight_minimums(self):
        check_counts(12000,3000,11776)
        for args in [(11999,3000,11776),(12000,2999,11776),(12000,3000,11775),
                     (12000,3000,12032),(12000,3000,11648),(True,3000,11776)]:
            with self.assertRaises(Block):check_counts(*args)
    def test_reject_reference_or_dev_fields(self):
        for field in ("cp200k","dev_reference","split","outcome"):
            r=row(1);r[field]=0
            with self.assertRaises(Block):weight_rows([r])
    def test_reject_duplicate_and_noninteger(self):
        with self.assertRaises(Block):weight_rows([row(0),row(0)])
        for k,v in [("cp20",1.3),("cp80",True),("bucket",8),("bucket",False),("id","")]:
            r=row(2);r[k]=v
            with self.assertRaises(Block):weight_rows([r])
    def test_ess_failure(self):
        rows=[row(i,0 if i<20 else 1000,0) for i in range(100)]
        g=guard_report(rows,weight_rows(rows))
        self.assertIn("ESS_BELOW_75_PERCENT",g["failures"])
    def test_target_mean_shift_failure(self):
        rows=[row(i,-100,-100) if i<50 else row(i,1000,-31) for i in range(100)]
        g=guard_report(rows,weight_rows(rows))
        self.assertIn("BUCKET_PROBABILITY_MEAN_SHIFT",g["failures"])
    def test_exact_weight_receipt(self):
        rows=[row(i,10,5) for i in range(32)]; weights=weight_rows(rows)
        self.assertTrue(guard_report(rows,weights)["pass_weight_gate"])
        altered=weights.copy();altered[0]+=1;altered[1]-=1
        with self.assertRaises(Block):guard_report(rows,altered)
    def test_stated_scale_and_boundary_strata(self):
        self.assertEqual(SCALE,400)
        self.assertEqual(sigmoid_cp(0),.5)
        self.assertAlmostEqual(sigmoid_cp(1000),1-sigmoid_cp(-1000),places=15)
        self.assertEqual(bisect_right(CP_CUTS,-100),2)
        self.assertEqual(bisect_right(CP_CUTS,30),4)

if __name__=="__main__":
    unittest.main(verbosity=2)
