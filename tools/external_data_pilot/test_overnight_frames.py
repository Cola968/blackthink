"""Offline synthetic tests; never fetch or touch Blackthink data."""
import io
import json
import random
import struct
import unittest
from unittest import mock

import zstandard as zstd
import dispersed_frames as d
import overnight_frames as o

ROW={"fen":"4k3/8/8/8/8/8/8/4K3 w - -",
     "evals":[{"depth":24,"knodes":1000,"pvs":[{"cp":1,"line":"e1d1"}]}]}
LINE=json.dumps(ROW).encode()

def compressed(raw,checksum=True):
    return zstd.ZstdCompressor(write_checksum=checksum).compress(raw)

def head(comp):
    return d.SKIP_HEADER+struct.pack("<I",len(comp))+comp

def next_header(size=123):
    return d.SKIP_HEADER+struct.pack("<I",size)+d.ZSTD_MAGIC

class OvernightFramesTest(unittest.TestCase):
    def test_plans(self):
        plan=o.plans(2026122901,12)
        self.assertEqual(plan,o.plans(2026122901,12))
        self.assertNotEqual(plan,o.plans(2026122902,12))
        self.assertEqual(len(plan),12)
        self.assertGreaterEqual(plan[0][0],o.PREFIX_EXCLUDED)
        self.assertLess(plan[-1][1],d.TOTAL)
        self.assertTrue(all(b-a+1==o.WINDOW_BYTES for a,b in plan))
        self.assertTrue(all(plan[i][1]<plan[i+1][0] for i in range(11)))
        self.assertEqual(sum(b-a+1 for a,b in plan),o.MAX_TOTAL_RANGE)
        for bad in [0,13,-1,True]:
            with self.assertRaises(d.VerificationError):
                o.plans(1,bad)

    def test_phase_targets(self):
        for phase in ("opening_like","middle","end"):
            self.assertEqual(o.phase_selected(phase,"mid"),phase=="middle")
            self.assertEqual(o.phase_selected(phase,"end"),phase=="end")
            self.assertEqual(o.phase_selected(phase,"mid-end"),phase!="opening_like")
        with self.assertRaises(d.VerificationError):
            o.phase_selected("middle","opening")

    def test_label_prefilter_boundaries(self):
        def e(depth,knodes,cp=600,mate=None):
            pv={"line":"e1d1"}
            if mate is None: pv["cp"]=cp
            else: pv["mate"]=mate
            return {"depth":depth,"knodes":knodes,"pvs":[pv]}
        def reason(*ev):
            row={"fen":ROW["fen"],"evals":list(ev)}
            before=json.dumps(row)
            self.assertIsNone(o.label_prefilter_reason(row,"none"))
            result=o.label_prefilter_reason(row,"necessary")
            self.assertEqual(json.dumps(row),before)
            return result
        self.assertIsNone(reason(e(22,100),e(18,1)))
        self.assertIsNone(reason(e(22,100,-600),e(18,1)))
        self.assertEqual(reason(e(21,100),e(18,1)),"shallow")
        self.assertEqual(reason(e(22,99),e(18,1)),"shallow")
        self.assertEqual(reason(e(22,100,601),e(18,1)),"extreme")
        self.assertEqual(reason(e(22,100,-601),e(18,1)),"extreme")
        self.assertEqual(reason(e(22,100,mate=3),e(18,1)),"mate_or_missing_cp")
        self.assertIsNone(reason(e(35,5000),e(17,100)))
        self.assertEqual(reason(e(34,5000),e(17,100)),"single_not_deep_enough")
        self.assertEqual(reason(e(35,4999),e(17,100)),"single_not_deep_enough")
        self.assertEqual(reason(e(22,100),e(22,5000),e(17,1)),"single_not_deep_enough")
        self.assertEqual(reason(e(22,100,601),e(22,10000,1),e(18,1)),"extreme")
        self.assertIsNone(reason(e(18,1),e(22,100,1),e(22,10000,601)))
        # A lower PV's metadata or legality is not an acquisition test.
        self.assertIsNone(reason(e(22,100,1),e(18,0,mate=1)))
        with self.assertRaises(d.VerificationError):
            o.label_prefilter_reason(ROW,"other")

    def test_resume_plans_no_overlap(self):
        first=o.plans(2026122901,12)
        second=o.plans(2026122902,12,first)
        self.assertEqual(len(second),12)
        self.assertEqual(second,o.plans(2026122902,12,first))
        self.assertTrue(all(b<c or d<a for a,b in first for c,d in second))
        # Identical unconstrained seed must move its selected windows too.
        self.assertTrue(all(b<c or d<a for a,b in first for c,d in o.plans(2026122901,12,first)))

    def test_exhausted_stratum(self):
        with mock.patch.object(o,"PREFIX_EXCLUDED",100), mock.patch.object(o,"WINDOW_BYTES",10), mock.patch.object(d,"TOTAL",120):
            self.assertEqual(o.plans(1,2,[(100,109)]),[(110,119)])

    def test_http_strict(self):
        a,b=o.plans(4,1)[0]
        h={"ETag":d.ETAG,"Last-Modified":d.LAST_MODIFIED,
           "Content-Range":f"bytes {a}-{b}/{d.TOTAL}","Content-Length":str(b-a+1)}
        o.validate_range_response(206,h,d.URL,a,b)
        for k in h:
            with self.assertRaises(d.VerificationError):
                o.validate_range_response(206,{**h,k:"bad"},d.URL,a,b)
        with self.assertRaises(d.VerificationError):
            o.validate_range_response(200,h,d.URL,a,b)
        with self.assertRaises(d.VerificationError):
            o.validate_range_response(206,h,"https://different.invalid",a,b)

    def test_complete_frame_find(self):
        c=compressed(b"first\n"+LINE+b"\nlast")
        data=b"junk"+head(c)+next_header()
        frames,n=o.complete_frames(data)
        self.assertEqual(frames,[(4,c,123)])
        self.assertEqual(n,1)

    def test_multiple_adjacent_frames(self):
        c1=compressed(b"first\n"+LINE+b"\nlast")
        c2=compressed(b"first\n"+LINE+b"\nlast2")
        data=b"junk"+head(c1)+head(c2)+next_header()
        f,n=o.complete_frames(data)
        self.assertEqual(f,[(4,c1,len(c2)),(4+12+len(c1),c2,123)])
        self.assertEqual(n,1)

    def test_incomplete_frame_skipped(self):
        c=compressed(b"first\n"+LINE+b"\nlast")
        f,n=o.complete_frames(b"xxx"+head(c)[:-3])
        self.assertEqual(f,[])
        self.assertEqual(n,1)

    def test_complete_candidate_bad_next_fails(self):
        c=compressed(b"first\n"+LINE+b"\nlast")
        with self.assertRaises(d.VerificationError):
            o.complete_frames(head(c)+b"x"*16)

    def test_frame_consumption(self):
        c=compressed(b"first\n"+LINE+b"\nlast")
        extended=c+b"garbage"
        with self.assertRaises(d.VerificationError):
            o.complete_frames(head(extended)+next_header())

    def test_checksum_decode_and_cap(self):
        raw=b"first\n"+LINE+b"\nlast"
        c=compressed(raw)
        self.assertEqual(o.decode(c,o.d.MAX_DECODED),raw)
        with self.assertRaises(d.VerificationError):
            o.decode(c,len(raw)-1)
        with self.assertRaises(d.VerificationError):
            o.decode(compressed(raw,False),o.d.MAX_DECODED)
        with self.assertRaises(d.VerificationError):
            o.decode(c[:-1]+bytes([c[-1]^1]),o.d.MAX_DECODED)

    def test_interior_provenance(self):
        raw=b"first\n"+LINE+b"\n"+LINE+b"\nlast"
        rows=list(o.interior_rows(raw))
        self.assertEqual([x[0] for x in rows],[0,1])
        self.assertEqual([x[1] for x in rows],[6,7+len(LINE)])
        i,b,p,j,r=rows[0]
        obj=o.envelope(i,b,p,j,r,123,"raw","comp","window")
        self.assertEqual(obj["raw_json"].encode(),LINE)
        self.assertEqual(obj["row_sha256"],d.sha(LINE))
        self.assertEqual(json.loads(obj["raw_json"]),obj["record"])
        self.assertEqual(obj["phase"],"end")
        self.assertEqual(obj["decoded_row_offset"],6)
        self.assertEqual(obj["source_offset"],123)
        self.assertEqual(len(list(o.interior_rows(b"first\n"+LINE+b"\n"))),1)

    def test_isolated_extended_castling(self):
        unsupported={**ROW,"fen":"r4rk1/pb1qb1pp/4p3/1pp5/2BPPp2/1PB2P2/P1Q3PP/2KR3R w Dq -"}
        line=json.dumps(unsupported).encode()
        raw=b"first\n"+line+b"\n"+LINE+b"\nlast"
        before=json.dumps(unsupported)
        log=[]
        rows=list(o.interior_rows(raw,lambda *args: log.append(args)))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][0],1)
        self.assertEqual(log,[(0,6,line,"unsupported_castling_rights")])
        self.assertEqual(json.dumps(unsupported),before)
        # Without explicit rejected-row sink, fail closed, never silently skip.
        with self.assertRaises(d.VerificationError):
            list(o.interior_rows(raw))
        # Unsupported castling is not permission to hide unrelated corruption.
        bad={**unsupported,"evals":[]}
        with self.assertRaises(d.VerificationError):
            list(o.interior_rows(b"first\n"+json.dumps(bad).encode()+b"\nlast",lambda *a:None))
        bad={**unsupported,"fen":"broken w Dq -"}
        with self.assertRaises(d.VerificationError):
            list(o.interior_rows(b"first\n"+json.dumps(bad).encode()+b"\nlast",lambda *a:None))
        bad={**unsupported,"fen":unsupported["fen"].replace("Dq","?")}
        with self.assertRaises(d.VerificationError):
            list(o.interior_rows(b"first\n"+json.dumps(bad).encode()+b"\nlast",lambda *a:None))

    def test_bad_interior(self):
        with self.assertRaises(d.VerificationError):
            list(o.interior_rows(b"first\nbad\nlast"))

    def test_candidate_cap_and_output_hash(self):
        file=io.BytesIO()
        w=o.CandidateWriter(file,1)
        self.assertTrue(w.append({"a":1}))
        self.assertFalse(w.append({"a":2}))
        self.assertTrue(w.truncated)
        self.assertEqual(w.count,1)
        self.assertEqual(w.size,len(file.getvalue()))
        self.assertEqual(w.digest.hexdigest(),d.sha(file.getvalue()))
        with mock.patch.object(o,"MAX_OUTPUT",1):
            self.assertFalse(o.CandidateWriter(io.BytesIO(),1).append({"a":1}))

    def test_resume_metadata(self):
        prior={"status":o.STATUS,"source":d.URL,"etag":d.ETAG,
               "last_modified":d.LAST_MODIFIED,"archive_size":d.TOTAL,
               "prefix_excluded":o.PREFIX_EXCLUDED,"seed":1,
               "used_seeds":[1],"used_frame_offsets":[o.PREFIX_EXCLUDED+1]}
        raw=json.dumps(prior).encode()
        with mock.patch.object(o,"Path") as path:
            p=path.return_value;p.stat.return_value.st_size=len(raw)
            p.open.return_value=io.BytesIO(raw)
            self.assertEqual(o.load_prior("receipt",2),
                             ({o.PREFIX_EXCLUDED+1},[1],d.sha(raw),[],[],[]))
            p.open.return_value=io.BytesIO(raw)
            with self.assertRaises(d.VerificationError):
                o.load_prior("receipt",1)

    def test_failed_ledger(self):
        a,b=o.plans(3,1)[0]
        ledger={"schema":"BT_EXT_FAILED_ATTEMPTS_V1","source":d.URL,"etag":d.ETAG,
                "last_modified":d.LAST_MODIFIED,"archive_size":d.TOTAL,
                "prefix_excluded":o.PREFIX_EXCLUDED,
                "failed":[{"seed":3,"reason":"invalid row","admitted":0,
                           "attempted_plan":[{"start":a,"end":b}]}]}
        raw=json.dumps(ledger).encode()
        with mock.patch.object(o,"Path") as path:
            p=path.return_value;p.stat.return_value.st_size=len(raw)
            p.open.return_value=io.BytesIO(raw)
            self.assertEqual(o.load_failed_ledger("failed",d.sha(raw),4),([3],[(a,b)],d.sha(raw)))
            self.assertTrue(all(y<a or x>b for x,y in o.plans(4,12,[(a,b)])))
            p.open.return_value=io.BytesIO(raw)
            with self.assertRaises(d.VerificationError):
                o.load_failed_ledger("failed","0"*64,4)
            p.open.return_value=io.BytesIO(raw)
            with self.assertRaises(d.VerificationError):
                o.load_failed_ledger("failed",d.sha(raw),3)

    def test_resume_legacy_and_cumulative_ranges(self):
        a,b=o.plans(123,1)[0]
        prior={"status":o.STATUS,"source":d.URL,"etag":d.ETAG,
               "last_modified":d.LAST_MODIFIED,"archive_size":d.TOTAL,
               "prefix_excluded":o.PREFIX_EXCLUDED,"seed":1,
               "used_seeds":[1],"used_frame_offsets":[a+1],
               "windows":[{"start":a,"end":b}]}
        with mock.patch.object(o,"Path") as path:
            p=path.return_value
            def setup(obj):
                data=json.dumps(obj).encode()
                p.stat.return_value.st_size=len(data)
                p.open.return_value=io.BytesIO(data)
                return data
            raw=setup(prior)
            self.assertEqual(o.load_prior("receipt",2)[3],[(a,b)])
            x,y=o.plans(456,1,[(a,b)])[0]
            raw=setup({**prior,"used_range_spans":[[a,b],[x,y]]})
            self.assertEqual(o.load_prior("receipt",2)[3],sorted([(a,b),(x,y)]))
            setup({**prior,"used_range_spans":[[a,b],[a+1,b+1]]})
            with self.assertRaises(d.VerificationError):
                o.load_prior("receipt",2)
            setup({**prior,"used_range_spans":[[x,y]]})
            with self.assertRaises(d.VerificationError):
                o.load_prior("receipt",2)

if __name__=="__main__":
    unittest.main()
