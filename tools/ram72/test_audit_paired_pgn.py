"""Synthetic fixture tests, no engine/data/teacher."""
import unittest, copy
import chess
from audit_paired_pgn import audit,sha

def game(round_,white,black,termination="normal"):
    transcript="1. f3 e5 2. g4 Qh4# 0-1" if round_.startswith("1.") else "1. f4 e5 2. g4 Qh4# 0-1"
    return ('[Event "Synthetic"]\n[Site "?"]\n[Date "????.??.??"]\n'+
            f'[Round "{round_}"]\n[White "{white}"]\n[Black "{black}"]\n[Result "0-1"]\n[Termination "{termination}"]\n\n{transcript}\n\n')
def fixture():
    raw=(game("1.1","Candidate","Ref")+game("1.2","Ref","Candidate")+
         game("2.1","Candidate","Ref")+game("2.2","Ref","Candidate")).encode()
    m={"pgn_sha256":sha(raw),"candidate":"Candidate","anchors":{"Ref":3500},"pairs_per_opponent":{"Ref":2},
       "pairs":[{"opponent":"Ref","pair_id":str(i),"cluster_id":str(i),"round_white":f"{i}.1","round_black":f"{i}.2",
                 "start_fen":chess.Board().fen(en_passant="fen"),"opening_uci":["f2f3" if i==1 else "f2f4","e7e5"]} for i in [1,2]]}
    return raw,m
class Test(unittest.TestCase):
    def test_round_suffix_and_colors(self):
        raw,m=fixture();r=audit(raw,m);self.assertEqual(r["games"],4);self.assertEqual(r["pairs"],2)
        self.assertEqual(r["per_opponent"]["Ref"]["wdl"],[2,0,2]);self.assertEqual(r["per_opponent"]["Ref"]["penta"],[0,0,2,0,0]);self.assertAlmostEqual(r["rating_score_model"],3500)
    def test_checksum(self):
        raw,m=fixture();m["pgn_sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"SHA mismatch"):audit(raw,m)
    def test_missing(self):
        raw,m=fixture();raw=raw[:raw.rfind(b'[Event')];m["pgn_sha256"]=sha(raw)
        with self.assertRaisesRegex(ValueError,"missing expected games"):audit(raw,m)
    def test_wrong_color(self):
        raw,m=fixture();raw=raw.replace(b'[Round "1.2"]\n[White "Ref"]\n[Black "Candidate"]',b'[Round "1.2"]\n[White "Candidate"]\n[Black "Ref"]');m["pgn_sha256"]=sha(raw)
        with self.assertRaisesRegex(ValueError,"unexpected or repeated"):audit(raw,m)
    def test_fault(self):
        raw,m=fixture();raw=raw.replace(b'Termination "normal"',b'Termination "time forfeit"',1);m["pgn_sha256"]=sha(raw)
        with self.assertRaisesRegex(ValueError,"fault"):audit(raw,m)
    def test_full_prefix(self):
        raw,m=fixture();m["pairs"][1]["opening_uci"]=["f2f3","d7d5"]
        with self.assertRaisesRegex(ValueError,"prefix mismatch"):audit(raw,m)
    def test_duplicate_round(self):
        raw,m=fixture();raw+=game("1.2","Ref","Candidate").encode();m["pgn_sha256"]=sha(raw)
        with self.assertRaisesRegex(ValueError,"unexpected or repeated"):audit(raw,m)
    def test_shared_clusters(self):
        raw,m=fixture();extra=raw.replace(b'"Ref"',b'"Other"')
        raw+=extra;m["pgn_sha256"]=sha(raw);m["anchors"]["Other"]=3600;m["pairs_per_opponent"]["Other"]=2
        m["pairs"] += [dict(p,opponent="Other") for p in list(m["pairs"])]
        r=audit(raw,m);self.assertEqual(r["shared_clusters"],2);self.assertEqual(r["games"],8);self.assertAlmostEqual(r["rating_score_model"],3550)
    def test_conflicting_cluster_ids(self):
        raw,m=fixture();m["pairs"][1]["cluster_id"]="1"
        with self.assertRaisesRegex(ValueError,"inconsistent shared opening"):audit(raw,m)
if __name__=="__main__":unittest.main()
