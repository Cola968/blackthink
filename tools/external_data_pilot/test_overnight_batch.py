import hashlib,json,pathlib,tempfile,time,unittest
from types import SimpleNamespace
from overnight_batch import (IDs,choose_phase,stage_plan,disjoint,date,frame_receipt,accepted_receipt,check_safe_dir,run,
                             FRAME_PINS,ACCEPTED_PINS)
from overnight_candidates import BASE_PHASE,TARGET,MILLION_VERSION,PREMIUM_CANDIDATE_SHA
from test_overnight_candidates import manifest,OFFSET
P=pathlib.Path
def put(path,obj):
    data=(json.dumps(obj)+"\n").encode();path.write_bytes(data);return hashlib.sha256(data).hexdigest()
class TestOvernightBatch(unittest.TestCase):
    def test_planner_gap_and_pending(self):
        self.assertEqual(choose_phase(BASE_PHASE),"mid")
        self.assertEqual(choose_phase({"opening_like":108824,"mid":149000,"end":25000}),"end")
        self.assertIsNone(choose_phase(TARGET))
        self.assertEqual(stage_plan({"last_frame_id":2,"last_accepted_id":1,"phase":BASE_PHASE}),("select",2))
        self.assertEqual(stage_plan({"last_frame_id":2,"last_accepted_id":2,"phase":BASE_PHASE}),("frame",3))
    def test_sequence_gaps(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d);(p/"frame_tranche01").mkdir();self.assertEqual(IDs(p),({1},set()))
            (p/"accepted_tranche01").mkdir();(p/"frame_tranche03").mkdir()
            with self.assertRaisesRegex(ValueError,"nonsequential"):IDs(p)
    def test_partial_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d);(p/"candidates.jsonl.partial").write_text("")
            with self.assertRaisesRegex(ValueError,"partial"):check_safe_dir(p,("receipt.json",))
    def test_range_overlap_and_deadline(self):
        self.assertTrue(disjoint([(10,15),(16,20)]));self.assertFalse(disjoint([(10,15),(15,20)]))
        with self.assertRaisesRegex(ValueError,"explicit"):date("2026-12-29T09:20:00")
        self.assertEqual(date("2026-12-29T09:20:00+01:00").hour,8)
    def test_idle_lease_before_io(self):
        with self.assertRaisesRegex(ValueError,"terminal"):
            run(SimpleNamespace(deadline="2026-12-29T09:20:00+01:00",wall_seconds=5000,confirmed_idle=False))
    def test_frame_and_accepted_chain(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d);fp=p/"frame";fp.mkdir();data=b"dummy\n";(fp/"candidates.jsonl").write_bytes(data)
            f=manifest(1);f.update(candidate_bytes=len(data),candidate_sha256=hashlib.sha256(data).hexdigest(),
                                   prior_receipt_sha256=None,seed=1,used_seeds=[1],prior_offset_count=0,prior_range_count=0,
                                   used_range_spans=[[f["windows"][0]["start"],f["windows"][0]["end"]]])
            fh=put(fp/"receipt.json",f)
            ff,h,offsets,ranges,seeds=frame_receipt(fp,time.monotonic()+3,None,set(),[],[])
            self.assertEqual((h,offsets,seeds),(fh,{OFFSET},[1]))
            with self.assertRaisesRegex(ValueError,"prior hash"):frame_receipt(fp,time.monotonic()+3,"bad",set(),[],[])
            ap=p/"accepted";ap.mkdir();(ap/"quarantine.jsonl").write_bytes(data)
            combined=dict(BASE_PHASE);combined["mid"]+=1
            r={"schema":"BT_EXT_OVERNIGHT_CANDIDATES_V1","status":"QUARANTINE_NO_TRAINING","trainable_rows":0,
                "global_holdout_verified":False,"normalization_verified":False,"source_version":MILLION_VERSION,
                "base_pool_sha256":PREMIUM_CANDIDATE_SHA,"prior_tranche_reports":[],"prior_phase":BASE_PHASE,
                "source_manifest_sha256":fh,"source_candidate_sha256":f["candidate_sha256"],"source_available_rows":1,
                "stop":"input_complete","cluster_cap_combined":8,"processed_rows":1,"unprocessed_rows":0,"new_candidates":1,
                "reject":{},"source_frame_offsets":[OFFSET],"accepted_phase":{"mid":1},"accepted_kind":{"conservative":1},
                "combined_phase":combined,"candidate_sha256":hashlib.sha256(data).hexdigest(),
                "remaining_by_phase":{k:max(0,TARGET[k]-combined[k]) for k in TARGET}}
            ah=put(ap/"report.json",r)
            a,h,ph=accepted_receipt(ap,f,fh,BASE_PHASE,[],time.monotonic()+3)
            self.assertEqual((h,ph),(ah,combined))
            r["trainable_rows"]=1;put(ap/"report.json",r)
            with self.assertRaisesRegex(ValueError,"receipt manifest"):accepted_receipt(ap,f,fh,BASE_PHASE,[],time.monotonic()+3)
if __name__=="__main__":unittest.main()
