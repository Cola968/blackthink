import sys
from pathlib import Path
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n4_wdl_calibrate import probabilities, fit

class WdlTest(unittest.TestCase):
    def test_symmetry(self):
        x=np.array([-600.,0,600.])
        p=probabilities(x,220,90)
        np.testing.assert_allclose(p.sum(1),1)
        np.testing.assert_allclose(p,p[::-1,::-1])
    def test_recover_known_model(self):
        cp=np.arange(-32768,32768)
        h=np.zeros((len(cp),3),dtype=np.int64)
        mask=(abs(cp)<=1000)&(cp%10==0)
        h[mask]=np.rint(probabilities(cp[mask],220,90)*100000).astype(np.int64)
        r=fit(h,h)
        self.assertAlmostEqual(r["K_cp"],220,delta=.1)
        self.assertAlmostEqual(r["draw_margin_cp"],90,delta=.1)

if __name__=="__main__":
    unittest.main()
