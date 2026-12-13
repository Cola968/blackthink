import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_error_audit import analyze,audit

def row(i,best,a,b):
    def entry(v):
        return dict(loss_cp=v,gross=best>=-150 and v>=150,completed_pv=True,move="a2a3")
    return dict(fen=str(i),category="quiet_defence",judge_best_cp=best,A=entry(a),B=entry(b))

class TestErrorAudit(unittest.TestCase):
    def test_equal_totals_hide_regression(self):
        r=analyze([row(1,200,160,20),row(2,200,20,600)],"B")
        self.assertEqual(r["severity"]["150"],dict(baseline=1,candidate=1,rescued=1,new_errors=1))
        self.assertEqual(r["severity"]["500"]["candidate"],1)
        self.assertEqual(r["winning_to_losing"]["new_errors"],1)
        self.assertEqual(r["new_or_worsened_gross"][0]["fen"],"2")
    def test_already_lost(self):
        r=analyze([row(1,-200,20,600)],"B")
        self.assertEqual(r["severity"]["150"]["candidate"],0)
        self.assertEqual(r["already_lost_distribution"]["B"]["worst"],600)
    def test_already_gross_worsens(self):
        r=analyze([row(1,200,160,400)],"B")
        self.assertEqual(r["severity"]["150"]["new_errors"],0)
        self.assertEqual(len(r["new_or_worsened_gross"]),1)
    def test_bad_rows(self):
        r=row(1,200,160,20)
        with self.assertRaises(ValueError):analyze([r,r],"B")
        r["B"]["gross"]=True
        with self.assertRaises(ValueError):analyze([r],"B")
    def test_report_pairing(self):
        rs=[row(i,200,160 if i==0 else 0,0) for i in range(504)]
        m=dict(rows=rs,comparisons={"B":dict(baseline=1,candidate=0,rescued=1,new_errors=0)},no_pv=dict(A=0,B=0))
        report=dict(stage="dev",nets=dict(A="a",B="b"),suite_sha256="s",exe_sha256="e",judge_sha256="j",results={"25k":m,"12ms":m})
        self.assertTrue(audit(report,"B")["lower_gross_both"])
        m["comparisons"]["B"]["baseline"]=2
        with self.assertRaises(ValueError):audit(report,"B")
    def test_strict_eight(self):
        for count in (8,9):
            rs=[row(i,200,160 if i<19 else 0,160 if i<count else 0) for i in range(504)]
            m=dict(rows=rs,comparisons={"B":dict(baseline=19,candidate=count,rescued=19-count,new_errors=0)},no_pv=dict(A=0,B=0))
            report=dict(stage="dev",nets=dict(A="a",B="b"),suite_sha256="s",exe_sha256="e",judge_sha256="j",results={"25k":m,"12ms":m})
            self.assertEqual(audit(report,"B")["strict_target_8_both"],count==8)
if __name__=="__main__":unittest.main()
