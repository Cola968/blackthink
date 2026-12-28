import hashlib,json,pathlib,random,tempfile,unittest
from types import SimpleNamespace
import chess
from balanced_quarantine import quota_plan,compensation,run,MIXES
from pilot import strata,position,pack,key,SOURCE
class TestBalanced(unittest.TestCase):
    def test_quota_balanced(self):
        count={(p,c):100 for p in ("opening_like","mid","end") for c in ("white","black")}
        q=quota_plan(count,100)
        self.assertEqual(q["phase"],{"opening_like":40,"mid":35,"end":25})
        self.assertEqual(q["stm"],{"black":50,"white":50})
        self.assertEqual(q["total"],100)
    def test_mid_priority_mix(self):
        counts={("opening_like","white"):54412,("opening_like","black"):54412,("mid","white"):6234,("mid","black"):6234,("end","white"):4175,("end","black"):4174}
        q=quota_plan(counts,100000,MIXES["15,60,25"])
        self.assertEqual(q["total"],20780)
        self.assertEqual(q["phase"],{"opening_like":3117,"mid":12468,"end":5195})
        self.assertEqual(q["stm"],{"white":10390,"black":10390})
    def test_shortage(self):
        q=quota_plan({("opening_like","black"):8,("mid","black"):7,("end","white"):5},100)
        self.assertEqual(q["phase"],{"opening_like":8,"mid":7,"end":5});self.assertEqual(q["stm"],{"black":15,"white":5})
        self.assertEqual(quota_plan({("opening_like","black"):100,("mid","black"):100},100)["total"],0)
    def test_compensation(self):
        b=chess.Board();self.assertEqual(compensation(strata(b),0),(0,0))
        b.remove_piece_at(chess.D8)
        self.assertEqual(compensation(strata(b),80),(1,9));self.assertEqual(compensation(strata(b),200),(0,9))
    def test_full_path(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);f=p/"candidates.jsonl";rp=p/"report.json"
            rng=random.Random(44);rows=[]
            for remove in ((),(chess.D1,chess.D8),(chess.D1,chess.D8,chess.A1,chess.A8,chess.H1,chess.H8,chess.B1,chess.B8,chess.G1,chess.G8)):
                b=chess.Board();b.castling_rights=0
                for sq in remove:b.remove_piece_at(sq)
                for _ in range(12):
                    self.assertTrue(b.is_valid());s=strata(b);cp=rng.randrange(-400,401)
                    rows.append({"source_prefix_sha256":"a"*64,"fen4":position(b),"network_key":key(pack(b,0,0)).hex(),"line":len(rows)+1,"strata":s,"original_cp_white":cp,"projected_cp_stm":cp if b.turn else -cp,"selection":{"depth":30,"knodes":500}})
                    b.push(rng.choice(list(b.legal_moves)))
            f.write_text("\n".join(map(json.dumps,rows))+"\n")
            h=hashlib.sha256(f.read_bytes()).hexdigest()
            rp.write_text(json.dumps({"schema":"BT_EXT_SCALE_PREFIX_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_version":"SYNTHETIC","source_locator":"SYNTHETIC","candidate_sha256":h,"source_prefix_sha256":"a"*64,"candidate_rows":len(rows),"raw_complete_rows":len(rows),"trainable_rows":0}))
            rh=hashlib.sha256(rp.read_bytes()).hexdigest()
            a=SimpleNamespace(input=str(f),input_sha=h,report=str(rp),report_sha=rh,output=str(p/"out"),cap=20,seconds=60,synthetic_test=True)
            m=run(a)
            self.assertEqual(m["selected"],20);self.assertEqual(m["quota_plan"]["phase"],{"opening_like":8,"mid":7,"end":5})
            self.assertEqual(m["quota_plan"]["stm"],{"white":10,"black":10})
            self.assertFalse(list((p/"out").glob("*.btd")));self.assertEqual(m["trainable_rows"],0)
            a.output=str(p/"out2");m2=run(a)
            self.assertEqual(m["output_sha256"],m2["output_sha256"])
            a.mix="15,60,25";a.output=str(p/"mid1");mid=run(a)
            self.assertEqual(mid["phase_mix_percent"],[15,60,25])
            self.assertEqual(mid["quota_plan"]["phase"],{"opening_like":3,"mid":12,"end":5});self.assertEqual(mid["selected"],20)
            a.output=str(p/"mid2");self.assertEqual(mid["output_sha256"],run(a)["output_sha256"])
            a.output=str(p/"badsha");a.report_sha="0"*64
            with self.assertRaises(ValueError):run(a)
            self.assertFalse((p/"badsha").exists())
            a.report=str(p/"missing")
            with self.assertRaises((ValueError,FileNotFoundError)):run(a)

            # Same immutable synthetic raw cohort, partitioned into two disjoint
            # candidate input files. Receipt pins the exact base and common raw source.
            base_rows=rows[::2];rec_rows=rows[1::2]
            for x in rec_rows:x["recovery_kind"]="deep_without_comparable_second"
            f.write_text("\n".join(map(json.dumps,base_rows))+"\n")
            h=hashlib.sha256(f.read_bytes()).hexdigest()
            base_report={"schema":"BT_EXT_SCALE_PREFIX_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_version":"SYNTHETIC","source_locator":"SYNTHETIC","candidate_sha256":h,"source_prefix_sha256":"a"*64,"candidate_rows":len(base_rows),"raw_complete_rows":len(rows),"trainable_rows":0}
            rp.write_text(json.dumps(base_report));rh=hashlib.sha256(rp.read_bytes()).hexdigest()
            rf=p/"recovered.jsonl";rr=p/"recovery-report.json"
            rf.write_text("\n".join(map(json.dumps,rec_rows))+"\n")
            ch=hashlib.sha256(rf.read_bytes()).hexdigest()
            mr={"schema":"BT_EXT_RECOVERY_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_version":"SYNTHETIC","source_prefix_sha256":"a"*64,"base_candidate_sha256":h,"base_report_sha256":rh,"candidate_sha256":ch,"stage_complete":True,"raw_rows":len(rows),"candidate_rows_by_kind":{"deep_without_comparable_second":len(rec_rows)},"trainable_rows":0}
            rr.write_text(json.dumps(mr));rrh=hashlib.sha256(rr.read_bytes()).hexdigest()
            a.input_sha=h;a.report=str(rp);a.report_sha=rh
            a.recovery=str(rf);a.recovery_sha=ch;a.recovery_report=str(rr);a.recovery_report_sha=rrh
            a.output=str(p/"combined");m=run(a)
            self.assertEqual(m["selected"],20)
            self.assertEqual(m["input_source_kind_counts"],{"conservative":18,"deep_without_comparable_second":18})
            self.assertGreater(m["output_source_kind_counts"]["deep_without_comparable_second"],0)
            self.assertEqual(m["quota_plan"]["phase"],{"opening_like":3,"mid":12,"end":5})
            a.output=str(p/"combined2");self.assertEqual(m["output_sha256"],run(a)["output_sha256"])
            # A bounded, verified continuation may stop before target.
            pf=p/"premium.jsonl";pr=p/"premium-report.json"
            b=chess.Board("4k3/8/8/8/8/8/7P/4K3 w - - 0 1")
            ps=strata(b);px={"line":len(rows)+1,"decoded_byte_offset":123456,"raw_line_sha256":"a"*64,"verified_first_million_sha256":"a"*64,"source_snapshot_etag":"6b0fc34a-54046f32a","selection_kind":"conservative_continuation","fen4":position(b),"network_key":key(pack(b,0,0)).hex(),"strata":ps,"original_cp_white":10,"projected_cp_stm":10,"selection":{"depth":35,"knodes":5000}}
            pf.write_text(json.dumps(px)+"\n")
            from collections import Counter
            prev=dict(Counter(x["strata"]["phase"] for x in rows))
            combined=dict(Counter(prev)+Counter({"end":1}))
            pm={"schema":"BT_EXT_PREMIUM_STREAM_V1","status":"QUARANTINE_NO_TRAINING","source_url":SOURCE,"source_license":"CC0-1.0","source_version":"SYNTHETIC","trainable_rows":0,"normalization_verified":False,"global_holdout_verified":False,
                "http":{"etag":'"6b0fc34a-54046f32a"'},"state":{"rows":len(rows)+2,"prefix_verified":True,"prefix_sha256_observed":"a"*64,"stop":"time_cap","accepted_phase":{"end":1},"reject":{"shallow":1}},"target_reached":False,
                "prior_gate":{"base_report_sha256":rh,"base_candidate_sha256":h,"base_rows":len(base_rows),"recovery_included":True,"recovery_report_sha256":rrh,"recovery_candidate_sha256":ch,"recovery_rows":len(rec_rows)},
                "prior_phase":prev,"combined_phase":combined,"new_candidates":1,"candidate_sha256":hashlib.sha256(pf.read_bytes()).hexdigest()}
            pr.write_text(json.dumps(pm))
            a.premium_stream=str(pf);a.premium_report=str(pr);a.premium_report_sha=hashlib.sha256(pr.read_bytes()).hexdigest();a.output=str(p/"triple")
            triple=run(a)
            self.assertEqual(triple["input_candidates"],37)
            self.assertEqual(triple["input_source_kind_counts"]["conservative_continuation"],1)
            self.assertFalse(triple["premium_continuation"]["target_reached"])
            self.assertEqual(triple["selected"],20)
            a.output=str(p/"triple2");self.assertEqual(triple["output_sha256"],run(a)["output_sha256"])
            pm["prior_gate"]["recovery_report_sha256"]="0"*64;pr.write_text(json.dumps(pm));a.premium_report_sha=hashlib.sha256(pr.read_bytes()).hexdigest();a.output=str(p/"wrongpremium")
            with self.assertRaisesRegex(ValueError,"prior receipt mismatch"):run(a)
            self.assertFalse((p/"wrongpremium").exists())
            pm["prior_gate"]["recovery_report_sha256"]=rrh
            dup=dict(px);dup.update(fen4=base_rows[0]["fen4"],network_key=base_rows[0]["network_key"],strata=base_rows[0]["strata"])
            pf.write_text(json.dumps(dup)+"\n");pm["candidate_sha256"]=hashlib.sha256(pf.read_bytes()).hexdigest();pr.write_text(json.dumps(pm));a.premium_report_sha=hashlib.sha256(pr.read_bytes()).hexdigest();a.output=str(p/"premiumcollision")
            with self.assertRaisesRegex(ValueError,"duplicate exact FEN4, network key"):run(a)
            self.assertFalse((p/"premiumcollision"/"balanced.jsonl").exists())
            a.premium_stream=a.premium_report=a.premium_report_sha=None
            mr["base_report_sha256"]="0"*64;rr.write_text(json.dumps(mr));a.recovery_report_sha=hashlib.sha256(rr.read_bytes()).hexdigest()
            a.output=str(p/"wrongbinding")
            with self.assertRaisesRegex(ValueError,"base/source mismatch"):run(a)
            self.assertFalse((p/"wrongbinding").exists())
            mr["base_report_sha256"]=rh
            dupe=dict(base_rows[0]);dupe["line"]=rec_rows[0]["line"];dupe["recovery_kind"]="deep_without_comparable_second"
            rec_rows[0]=dupe
            rf.write_text("\n".join(map(json.dumps,rec_rows))+"\n")
            ch=hashlib.sha256(rf.read_bytes()).hexdigest();mr["candidate_sha256"]=ch;rr.write_text(json.dumps(mr))
            a.recovery_sha=ch;a.recovery_report_sha=hashlib.sha256(rr.read_bytes()).hexdigest();a.output=str(p/"collision")
            with self.assertRaisesRegex(ValueError,"duplicate exact FEN4, network key"):run(a)
            self.assertFalse((p/"collision"/"balanced.jsonl").exists())
    def test_bad_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);f=p/"data";rp=p/"report";f.write_text("x");rp.write_text("{}")
            a=SimpleNamespace(input=str(f),input_sha=hashlib.sha256(f.read_bytes()).hexdigest(),report=str(rp),report_sha=hashlib.sha256(rp.read_bytes()).hexdigest(),output=str(p/"out"),cap=20,seconds=30,synthetic_test=True)
            with self.assertRaises(ValueError):run(a)
            self.assertFalse((p/"out").exists())
if __name__=="__main__":unittest.main()
