import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_quality_gate import paired, milestones, SUITES, ROOT, sha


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
    def example(self, focus_remaining, new_errors, other_remaining=0):
        # 15 focus errors (8 quiet, 7 conversion) + 4 other baseline errors.
        items=[]
        for i in range(504):
            cat="quiet_defence" if i < 8 else "convert" if i < 15 else "king"
            old=i < 19
            new=(i < focus_remaining or 15 <= i < 15 + other_remaining
                 or 19 <= i < 19 + new_errors)
            items.append({"category":cat,"A":{"gross":old},"A0":{"gross":new}})
        return items
    def test_stage1_boundary(self):
        r=milestones(self.example(7,2,2),"A0")
        self.assertTrue(r["milestones"]["stage_1"]["achieved"])
        self.assertFalse(r["milestones"]["stage_2"]["achieved"])
        self.assertEqual(r["focus"]["baseline"],15)
        self.assertEqual(r["focus"]["candidate"],7)
    def test_stage2_boundary(self):
        r=milestones(self.example(3,1,1),"A0")
        self.assertTrue(r["milestones"]["stage_2"]["achieved"])
    def test_new_errors_not_hidden_by_lower_total(self):
        r=milestones(self.example(1,3),"A0")
        self.assertFalse(r["milestones"]["stage_1"]["checks"]["new_errors"])
        self.assertFalse(r["milestones"]["stage_1"]["achieved"])
    def test_focus_failure_even_with_low_total(self):
        r=milestones(self.example(8,0),"A0")
        self.assertFalse(r["milestones"]["stage_1"]["checks"]["focus_reduction"])
    def test_zero_focus_baseline_is_unproven(self):
        items=self.example(0,0)
        for r in items:
            r["A"]["gross"]=False
        r=milestones(items,"A0")
        self.assertIsNone(r["milestones"]["stage_1"]["checks"]["focus_reduction"])
        self.assertFalse(r["milestones"]["stage_1"]["achieved"])
    def test_incomplete_suite_fails(self):
        with self.assertRaises(ValueError):
            milestones(self.example(0,0)[:-1],"A0")
    def test_frozen_hashes(self):
        for file,count,digest in SUITES.values():
            self.assertEqual(sha(ROOT/"tests"/"data"/file),digest)


if __name__=="__main__":
    unittest.main()
