import collections, hashlib, io, json, sqlite3, time, unittest
import chess
from premium_stream import scan,init_db,add_candidate,BoundedHTTP,open_http,ETAG
from unittest.mock import patch,MagicMock
from pilot import strata,Rejected
def row(fen,moves):
    return json.dumps({"fen":fen,"evals":[{"depth":26,"knodes":250,"pvs":[{"cp":20,"line":moves}]},
                      {"depth":24,"knodes":150,"pvs":[{"cp":17,"line":moves}]}]}).encode()+b"\n"
prefix=b'{"prefix":true}\n'
MID="r3k2r/ppp2ppp/8/8/8/8/PPP2PPP/R3K2R w KQkq -"
END="4k3/8/8/8/8/8/PP6/4K3 w - -"
OPEN=" ".join(chess.STARTING_FEN.split()[:4])
class TestPremium(unittest.TestCase):
    def go(self,parts,prior=None,db=None,psha=None,rows=10,decoded=100000,new=10,quota=None):
        d=db or init_db(":memory:");q=io.StringIO();state={}
        result=scan(io.BytesIO(b"".join(parts)),d,q,prior or {},state,time.monotonic()+10,
                    rows,decoded,new,1,len(prefix),psha or hashlib.sha256(prefix).hexdigest(),
                    quota or {"opening_like":0,"mid":1,"end":1})
        return state,result,q.getvalue()
    def test_exact_prefix_mismatch_fails_before_output(self):
        d=init_db(":memory:");q=io.StringIO();s={}
        with self.assertRaisesRegex(ValueError,"prefix_mismatch"):
            scan(io.BytesIO(prefix+row(END,"e1f1 e8f8")),d,q,{},s,time.monotonic()+5,
                 5,10000,10,1,len(prefix),"0"*64,{"opening_like":0,"mid":1,"end":1})
        self.assertEqual(q.getvalue(),"");self.assertFalse(s["prefix_verified"])
    def test_targeted_target_and_line_provenance(self):
        o=row(OPEN,"g1f3 g8f6");m=row(MID,"e1f1 e8f8");e=row(END,"e1f1 e8f8")
        s,c,q=self.go([prefix,o,m,m,e,e])
        self.assertTrue(s["prefix_verified"]);self.assertEqual(s["stop"],"target_reached")
        self.assertEqual(c,{"mid":1,"end":1})
        self.assertEqual(s["rows"],5);self.assertEqual(s["reject"]["phase_priority_skip"],1)
        self.assertEqual(s["reject"]["phase_quota_filled"],1)
        a,b=map(json.loads,q.splitlines())
        self.assertEqual(a["line"],3);self.assertEqual(a["decoded_byte_offset"],len(prefix)+len(o))
        self.assertEqual(a["raw_line_sha256"],hashlib.sha256(m).hexdigest())
        self.assertEqual(b["line"],5)
    def test_prior_exact_overlap_and_caps(self):
        d=init_db(":memory:");b=chess.Board(MID+" 0 1");add_candidate(d,b,strata(b))
        m=row(MID,"e1f1 e8f8");e=row(END,"e1f1 e8f8")
        s,c,q=self.go([prefix,m,e,e],prior={"mid":1},db=d,quota={"opening_like":0,"mid":2,"end":2},new=1)
        self.assertEqual(s["reject"]["exact_fen4_duplicate"],1);self.assertEqual(s["stop"],"candidate_cap")
        self.assertEqual(c,{"end":1})
    def test_network_identity_ignores_castling(self):
        d=init_db(":memory:");b=chess.Board(MID+" 0 1");add_candidate(d,b,strata(b))
        b2=chess.Board(MID.replace("KQkq","-")+" 0 1")
        with self.assertRaisesRegex(Rejected,"network_duplicate"):add_candidate(d,b2,strata(b2))
    def test_rows_and_decoded_caps(self):
        e=row(END,"e1f1 e8f8")
        s,c,q=self.go([prefix,e],rows=1)
        self.assertEqual(s["stop"],"row_cap");self.assertEqual(c,{})
        s,c,q=self.go([prefix,e],decoded=len(prefix)-1)
        self.assertFalse(s["prefix_verified"]);self.assertTrue(s["stop"].startswith("unverified_prefix_"));self.assertEqual(q,"")
    def test_compressed_reader_cap(self):
        class Resp:
            def read(self,n):return b"x"*n
        r=BoundedHTTP(Resp(),5,time.monotonic()+1)
        b=bytearray(20)
        self.assertEqual(r.readinto(b),5);self.assertEqual(r.readinto(b),0)
        self.assertEqual(r.received,5);self.assertEqual(r.sha.hexdigest(),hashlib.sha256(b"xxxxx").hexdigest())
    def test_http_header_validation_no_network(self):
        def fake(status=206,**header_overrides):
            r=MagicMock()
            r.status=status
            r.headers={"Content-Range":"bytes 0-4/100","ETag":'"'+ETAG+'"',
                       "Last-Modified":"Wed, 02 Dec 2026 12:00:00 GMT",**header_overrides}
            return r
        for headers in ({},{"Content-Length":"5"}):
            r=fake(**headers)
            with patch("urllib.request.build_opener") as build:
                build.return_value.open.return_value=r
                result,meta=open_http(5,time.monotonic()+1)
                self.assertIs(result,r)
                self.assertEqual(meta["application_read_cap"],5)
                self.assertEqual(meta["content_length"],5 if headers else None)
                req=build.return_value.open.call_args.args[0]
                self.assertEqual(req.get_header("Range"),"bytes=0-4")
                self.assertEqual(req.get_header("If-range"),'"'+ETAG+'"')
                self.assertIsNone(build.call_args.args[0].redirect_request(None,None,302,None,None,None))
        for r in (fake(200),fake(**{"Content-Length":"6"}),fake(**{"Content-Range":"bytes 1-5/100"}),
                  fake(**{"ETag":'"changed"'}),fake(**{"Content-Encoding":"gzip"})):
            with patch("urllib.request.build_opener") as build:
                build.return_value.open.return_value=r
                with self.assertRaises(ValueError):open_http(5,time.monotonic()+1)
                r.close.assert_called_once()
if __name__=="__main__":unittest.main()
