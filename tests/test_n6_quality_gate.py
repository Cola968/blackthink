import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_quality_gate import paired, SUITES, ROOT, sha


class QualityTests(unittest.TestCase):
    def test_paired(self):
        items=[{"A":{"gross":a},"A0":{"gross":b}} for a,b in
               [(True,False)]*8+[(False,True)]*2+[(True,True)]*4+[(False,False)]*490]
        r=paired(items,"A0")
        self.assertEqual((r["baseline"],r["candidate"],r["rescued"],r["new_errors"]),(12,6,8,2))
        self.assertAlmostEqual(r["mcnemar_exact_two_sided_p"],112/1024)
        self.assertEqual(r["relative_reduction"],.5)
    def test_no_errors(self):
        r=paired([{"A":{"gross":False},"A0":{"gross":False}}],"A0")
        self.assertIsNone(r["relative_reduction"])
        self.assertEqual(r["mcnemar_exact_two_sided_p"],1.)
    def test_frozen_hashes(self):
        for file,count,digest in SUITES.values():
            self.assertEqual(sha(ROOT/"tests"/"data"/file),digest)


if __name__=="__main__":
    unittest.main()
