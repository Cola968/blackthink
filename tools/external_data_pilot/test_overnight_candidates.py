import collections,hashlib,io,json,time,unittest
from types import SimpleNamespace
import chess
from overnight_candidates import (validate_manifest,verify_envelope,scan_rows,load_premium,ETAG,LM,ARCHIVE,
                                  MILLION_SOURCE,init_db,add_candidate,RECOVERY_REPORT_SHA,choose)
from pilot import strata
MID="r3k2r/ppp2ppp/8/8/8/8/PPP2PPP/R3K2R w KQkq -"
END="4k3/8/8/8/8/8/PP6/4K3 w - -"
def obj(fen,kind="conservative"):
    e={"depth":36,"knodes":5000,"pvs":[{"cp":20,"line":"e1f1 e8f8"}]}
    low={"depth":24,"knodes":150,"pvs":[{"cp":17,"line":"e1f1 e8f8"}]}
    return {"fen":fen,"evals":[e,low] if kind=="conservative" else [e]}
OFFSET=400000100
START=400000000
def env(fen,idx,offset,phase,kind="conservative"):
    record=obj(fen,kind);raw=json.dumps(record)
    return {"source_offset":OFFSET,"interior_row_index":idx,"decoded_row_offset":offset,
            "row_sha256":hashlib.sha256(raw.encode()).hexdigest(),"raw_json":raw,"record":record,
            "frame_raw_sha256":"a"*64,"frame_compressed_sha256":"b"*64,"window_sha256":"c"*64,"phase":phase}
def manifest(count):
    return {"status":"RESEARCH_ONLY_NOT_TRAINING_ADMISSION","source":MILLION_SOURCE,"etag":ETAG,
            "last_modified":LM,"archive_size":ARCHIVE,"protected_exclusions_clear":False,"legal_moves_verified":False,
            "candidate_sha256":"d"*64,"candidate_bytes":10000,"prefix_excluded":362414080,"candidate_rows":count,"decoded_bytes":10000,"range_bytes":5000,
            "used_frame_offsets":[OFFSET],"windows":[{"start":START,"end":START+4999,"range_bytes":5000,"sha256":"c"*64,
            "frames":[{"source_offset":OFFSET,"compressed_bytes":4000,"decoded_bytes":10000,
            "frame_compressed_sha256":"b"*64,"frame_raw_sha256":"a"*64,"interior_rows":10,"candidate_rows":count}]}]}
class TestOvernight(unittest.TestCase):
    def test_bad_manifest_no_provenance(self):
        for k,v in (("etag","wrong"),("decoded_bytes",999),("candidate_rows",2),("used_frame_offsets",[]),
                    ("protected_exclusions_clear",True)):
            m=manifest(1);m[k]=v
            with self.assertRaises(ValueError):validate_manifest(m)
    def test_two_frames_in_one_physical_window(self):
        m=manifest(2);w=m["windows"][0];f=w["frames"][0];f["candidate_rows"]=1
        g=dict(f,source_offset=OFFSET+4012,compressed_bytes=500,decoded_bytes=20000)
        w["frames"].append(g);m["used_frame_offsets"].append(g["source_offset"]);m["decoded_bytes"]=30000
        self.assertEqual(len(validate_manifest(m)),2)
        g["source_offset"]-=1
        m["used_frame_offsets"][-1]-=1
        with self.assertRaisesRegex(ValueError,"source_frame_identity"):validate_manifest(m)
    def test_raw_hash_and_record_binding(self):
        fs=validate_manifest(manifest(1));e=env(MID,0,0,"middle")
        self.assertEqual(verify_envelope(e,fs,set(),collections.Counter()),e["record"])
        e["record"]["evals"][0]["depth"]=40
        with self.assertRaisesRegex(ValueError,"raw_record_mismatch"):verify_envelope(e,fs,set(),collections.Counter())
        e["raw_json"]+=" "
        with self.assertRaisesRegex(ValueError,"raw_line_sha"):verify_envelope(e,fs,set(),collections.Counter())
    def test_duplicate_source_tuple(self):
        fs=validate_manifest(manifest(2));seen=set();counts=collections.Counter();e=env(MID,0,0,"middle")
        verify_envelope(e,fs,seen,counts)
        with self.assertRaisesRegex(ValueError,"duplicate_source_position"):verify_envelope(e,fs,seen,counts)
    def test_cross_frame_full_position_dedup_and_kind(self):
        fs=validate_manifest(manifest(3));db=init_db(":memory:");q=io.StringIO()
        rs=[env(MID,0,0,"middle"),env(MID,1,1000,"middle"),env(END,2,2000,"end","deep")]
        phase,kinds,rejs,byphase,n,stop=scan_rows(rs,fs,db,{},q,time.monotonic()+5,10,{"mid":2,"end":2})
        self.assertEqual(phase,{"mid":1,"end":1});self.assertEqual(kinds,{"conservative":1,"deep_without_comparable_second":1})
        self.assertEqual(rejs,{"exact_fen4_duplicate":1});self.assertEqual(n,3);self.assertEqual(stop,"input_complete")
        self.assertEqual(len(q.getvalue().splitlines()),2)
    def test_prior_identity_fails_before_files(self):
        db=init_db(":memory:")
        with self.assertRaisesRegex(ValueError,"pinned_recovery_required"):
            load_premium(SimpleNamespace(recovery_report_sha="bad"),db,time.monotonic()+1)
    def test_prior_network_duplicate_and_candidate_limit(self):
        fs=validate_manifest(manifest(2));db=init_db(":memory:");q=io.StringIO()
        b=chess.Board(MID+" 0 1");add_candidate(db,b,strata(b))
        alt=MID.replace("KQkq","-")
        rs=[env(alt,0,0,"middle"),env(END,1,1000,"end")]
        phase,kinds,rejs,byphase,n,stop=scan_rows(rs,fs,db,{"mid":1},q,time.monotonic()+5,1,{"mid":2,"end":2})
        self.assertEqual(rejs,{"network_duplicate":1});self.assertEqual(phase,{"end":1});self.assertEqual(stop,"candidate_cap")
    def test_incomplete_frame_fails(self):
        fs=validate_manifest(manifest(2));db=init_db(":memory:")
        with self.assertRaisesRegex(ValueError,"frame_row_count_mismatch"):
            scan_rows([env(MID,0,0,"middle")],fs,db,{},io.StringIO(),time.monotonic()+5,10,{"mid":2,"end":2})
if __name__=="__main__":unittest.main()
