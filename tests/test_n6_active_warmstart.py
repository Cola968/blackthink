import sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_active_warmstart import active_arrays,float_arrays

class ActivePairs(unittest.TestCase):
    def setUp(self):
        r=np.random.default_rng(42)
        self.arr=(r.integers(-15,16,(768,16),dtype=np.int16),r.integers(10,40,16,dtype=np.int16),
                  r.integers(-16,17,(8,32),dtype=np.int16),r.integers(-400,401,8,dtype=np.int32))
    def test_exact_native_sums(self):
        r=np.random.default_rng(7)
        for width in (16,32,256,512,768,1024):
            w,b,o,z=active_arrays(*self.arr,width,7)
            f=r.integers(0,768,(64,30));g=r.integers(0,768,(64,30));bucket=r.integers(0,8,64)
            def eval(a,b,c,d):
                x=np.clip(a[f].sum(1)+b,0,255)**2;y=np.clip(a[g].sum(1)+b,0,255)**2
                return (np.concatenate([x,y],1)*c[bucket]).sum(1)+d[bucket]
            np.testing.assert_array_equal(eval(*self.arr),eval(w,b,o,z))
            float_arrays((w,b,o,z))
    def test_immediate_gradients(self):
        w,b,o,z=active_arrays(*self.arr,32,9)
        # Analytic SCReLU derivative for non-saturated activation and output 0.
        # Pair inputs identical; opposite nonzero output weights cause opposite
        # feature gradients from the first nonzero residual.
        for h in (0,32):
            a=o[:,h+16:h+32:2];c=o[:,h+17:h+32:2]
            np.testing.assert_array_equal(a,-c);self.assertTrue(np.all(a!=0))
            np.testing.assert_array_equal((2*.4*a/64),-(2*.4*c/64))
        np.testing.assert_array_equal(w[:,16::2],w[:,17::2])
    def test_reject_bad_width(self):
        with self.assertRaises(ValueError):active_arrays(*self.arr,31,9)
if __name__=="__main__":unittest.main()
