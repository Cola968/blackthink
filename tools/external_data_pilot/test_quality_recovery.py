import hashlib,json,pathlib,tempfile,unittest
from types import SimpleNamespace
import chess
from quality_recovery import recover,quiet_legal,balanced_quota,balanced_quota_15_60_25,phase_name,run
from pilot import Rejected,pack,key,position,strata
from test_pilot import sample
def deep(fen=None,line="g1f3 g8f6"):
    r=sample(line=line)
    if fen:r["fen"]=fen
    r["evals"]=r["evals"][1:];r["evals"][0]["depth"]=35;r["evals"][0]["knodes"]=5000
    return r
def different():
    r=sample();r["evals"][0]["pvs"][0]["line"]="b1c3 g8f6";return r
class TestRecovery(unittest.TestCase):
    def test_deep(self):
        k,b,cp,m=recover(deep());self.assertEqual(k,"deep_without_comparable_second");self.assertIsNone(m["comparison_pv"])
    def test_different(self):
        k,b,cp,m=recover(different());self.assertEqual(k,"stable_score_different_quiet_moves")
        self.assertEqual(m["comparison_pv"],"b1c3 g8f6")
    def test_reject(self):
        for r in (sample(),deep(line="a1a8"),deep(line="g1f3 a8a1")):
            with self.assertRaises(ValueError):recover(r)
        r=different();r["evals"][0]["pvs"][0]["cp"]=80
        with self.assertRaises(Rejected):recover(r)
        r=deep();r["evals"][0]["knodes"]=4999
        with self.assertRaises(Rejected):recover(r)
    def test_quota(self):
        self.assertEqual(balanced_quota({"opening_like":15459,"mid":1335,"end":960}),{"total":3800,"quotas":{"opening_like":1520,"mid":1330,"end":950}})
    def test_phase_and_new_quota(self):
        for fen in (chess.STARTING_FEN,"4k3/8/8/8/8/8/PP6/4K3 w - - 0 1",
                    "r3k2r/ppp2ppp/8/8/8/8/PPP2PPP/R3K2R w KQkq - 0 1"):
            b=chess.Board(fen)
            self.assertEqual(phase_name(b),strata(b)["phase"])
        self.assertEqual(balanced_quota_15_60_25({"opening_like":108824,"mid":12468,"end":8349}),
                         {"total":20780,"quotas":{"opening_like":3117,"mid":12468,"end":5195}})
    def test_million_caps_fail_before_write(self):
        a=SimpleNamespace(input="not-a-file",base="not-a-file",output="not-a-dir",stage="million",seconds=601,cluster_cap=8)
        with self.assertRaisesRegex(ValueError,"limits"):run(a)
    def test_full_path(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);s=p/"sample.jsonl";base=p/"base.jsonl"
            r1=deep();r2=deep("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq -","g8f6 g1f3")
            s.write_text("\n".join(map(json.dumps,[r1,r2,r2,different()]))+"\n")
            h=hashlib.sha256(s.read_bytes()).hexdigest();b=chess.Board()
            base.write_text(json.dumps({"source_prefix_sha256":h,"fen4":position(b),"network_key":key(pack(b,0,0)).hex(),"strata":strata(b)})+"\n")
            bh=hashlib.sha256(base.read_bytes()).hexdigest();br=p/"base-report.json"
            br.write_text(json.dumps({"schema":"BT_EXT_SCALE_PREFIX_V1","status":"QUARANTINE_NO_TRAINING","source_prefix_sha256":h,"source_version":"SYNTHETIC","source_locator":"SYNTHETIC","source_url":"https://database.lichess.org/#evals","candidate_sha256":bh,"candidate_rows":1,"trainable_rows":0}))
            a=SimpleNamespace(input=str(s),base=str(base),output=str(p/"out"),source_sha=h,source_version="SYNTHETIC",base_sha=bh,base_report=str(br),base_report_sha=hashlib.sha256(br.read_bytes()).hexdigest(),base_rows=1,synthetic_test=True,seconds=30,cluster_cap=8)
            a.source_version="WRONG"
            with self.assertRaises(ValueError):run(a)
            a.source_version="SYNTHETIC"
            m=run(a)
            self.assertEqual(m["candidate_rows_by_kind"],{"deep_without_comparable_second":1})
            self.assertEqual(m["raw_recovery_hypotheses"],{"deep_without_comparable_second":3,"stable_score_different_quiet_moves":1})
            self.assertEqual(m["candidate_disposition"]["deep_without_comparable_second"],{"exact_fen4_overlap":2,"candidate":1})
            self.assertEqual(m["candidate_disposition"]["stable_score_different_quiet_moves"],{"exact_fen4_overlap":1})
            self.assertFalse(m["stage_complete"]);self.assertEqual(m["trainable_rows"],0);self.assertFalse(list((p/"out").glob("*.btd")))
            a.stage="million";a.output=str(p/"targeted")
            m=run(a)
            self.assertEqual(m["phase_target"],"mid-end")
            self.assertEqual(m["raw_phase"],{"opening_like":4})
            self.assertEqual(m["raw_reject_by_phase"]["opening_like"],{"phase_priority_skip":4})
            self.assertEqual(m["candidate_rows_by_kind"],{})
            self.assertFalse(m["stage_complete"])
            a.phase_target="all";a.output=str(p/"all")
            m=run(a)
            self.assertEqual(m["candidate_rows_by_kind"],{"deep_without_comparable_second":1})
            self.assertEqual(m["candidate_disposition_by_phase"]["opening_like"],{"exact_fen4_overlap":3,"candidate":1})
            self.assertEqual(m["trainable_rows"],0)
if __name__=="__main__":unittest.main()
