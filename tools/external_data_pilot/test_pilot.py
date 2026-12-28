import unittest, chess, tempfile, pathlib, hashlib, json
from pilot import select, pack, key, strata, Rejected, run, gate
from types import SimpleNamespace
def sample(fen="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -", line="g1f3 g8f6", cp=12):
    return {"fen":fen,"evals":[{"depth":21,"knodes":200,"pvs":[{"cp":cp+1,"line":line}]},{"depth":23,"knodes":500,"pvs":[{"cp":cp,"line":line},{"cp":80,"line":"e2e4"}]}]}
class TestPilot(unittest.TestCase):
    def test_select(self):
        b,cp,m=select(sample(),22,100,600,35)
        self.assertEqual(cp,12); self.assertEqual(m["eval_index"],1); self.assertEqual(m["pv_index"],0)
        self.assertEqual(strata(b)["phase"],"opening_like")
    def test_black(self):
        b,cp,_=select(sample("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq -","g8f6 g1f3"),22,100,600,35)
        self.assertEqual(pack(b,-cp,1)[27],1)
        self.assertEqual(int.from_bytes(pack(b,-cp,1)[24:26],"little",signed=True),-12)
    def test_illegal(self):
        with self.assertRaises(ValueError): select(sample(line="a1a8"),22,100,600,35)
    def test_mate(self):
        r=sample(); r["evals"][1]["pvs"][0]["mate"]=3
        with self.assertRaises(Rejected): select(r,22,100,600,35)
    def test_unstable(self):
        r=sample(); r["evals"][0]["pvs"][0]["cp"]=200
        with self.assertRaises(Rejected): select(r,22,100,600,35)
    def test_network_key(self):
        x=chess.Board(); y=chess.Board(x.fen().replace("KQkq","-"))
        self.assertEqual(len(pack(x,0,1)),32); self.assertEqual(key(pack(x,1,1)),key(pack(y,2,2)))
        self.assertEqual(pack(x,0,0).hex(),"ffff00000000ffff13422531000000006666666679a88b970000ff0000000000")
    def test_quarantine_cli_path(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d); f=p/"in.jsonl"
            r=sample(); r2=sample(r["fen"].replace("KQkq","-"))
            f.write_text("\n".join(map(json.dumps,[r,r,r2]))+"\n")
            a=SimpleNamespace(input=str(f),output=str(p/"out"),source_sha=hashlib.sha256(f.read_bytes()).hexdigest(),source_version="SYNTHETIC",gate=None,gate_sha=None,max_rows=1000,min_depth=22,min_knodes=100,max_cp=600,stability_cp=35,cluster_cap=8)
            m=run(a)
            self.assertEqual(m["status"],"QUARANTINE_NO_TRAINING"); self.assertEqual(m["accepted"],1)
            self.assertEqual(m["reject"],{"exact_fen4_duplicate":1,"network_duplicate_or_excluded":1})
            self.assertFalse(list((p/"out").glob("*.btd")))
    def test_bad_gate(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"gate"; p.write_text("{}")
            with self.assertRaises(ValueError): gate(p,"0"*64)
            with self.assertRaises(ValueError): gate(p,hashlib.sha256(p.read_bytes()).hexdigest())
if __name__=="__main__": unittest.main()
