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
    def gate_fixture(self,p):
        f=p/"in.jsonl"; f.write_text(json.dumps(sample())+"\n")
        source_sha=hashlib.sha256(f.read_bytes()).hexdigest()
        b=chess.Board(); k=key(pack(b,12,123)).hex()
        files=[]
        for i,role in enumerate(("own_train","own_validation","protected","prior_external")):
            b2=chess.Board()
            for u in ("g1f3","g8f6","b1c3")[:i+1]: b2.push_uci(u)
            text=k if role=="protected" else key(pack(b2,0,500)).hex()
            q=p/(role+".hex"); q.write_text(text+"\n")
            files.append({"role":role,"path":q.name,"sha256":hashlib.sha256(q.read_bytes()).hexdigest(),"rows":1})
        e=p/"normalization.json"
        e.write_text(json.dumps({"schema":"BT_EXTERNAL_NORMALIZATION_RECEIPT_V1","source_sha256":source_sha,"score_perspective":"white","score_scale":"verified_blackthink_cp","outcome":"PASS","methodology":"SYNTHETIC TEST ONLY","reviewer":"SYNTHETIC TEST ONLY"}))
        g={"schema":"BT_EXTERNAL_INDEPENDENT_GATE_V1","source":"https://database.lichess.org/#evals","source_sha256":source_sha,"license":"CC0-1.0","complete_global_coverage":True,"protected_variants_complete":True,"score_perspective":"white","score_scale":"verified_blackthink_cp","normalization_evidence":{"path":e.name,"sha256":hashlib.sha256(e.read_bytes()).hexdigest()},"game_index_base":123,"exclusions":files}
        return g,f,source_sha
    def gate_run(self,p,g,f,source_sha,i=0):
        gp=p/"gate.json"; gp.write_text(json.dumps(g))
        a=SimpleNamespace(input=str(f),output=str(p/("output"+str(i))),source_sha=source_sha,source_version="SYNTHETIC",gate=str(gp),gate_sha=hashlib.sha256(gp.read_bytes()).hexdigest(),max_rows=1000,min_depth=22,min_knodes=100,max_cp=600,stability_cp=35,cluster_cap=8)
        return run(a)
    def test_nominal_gate_protected(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d); g,f,h=self.gate_fixture(p)
            m=self.gate_run(p,g,f,h)
            self.assertEqual(m["accepted"],0)
            self.assertEqual(m["reject"],{"network_duplicate_or_excluded":1})
            self.assertEqual(m["exclusion_roles_read"],dict.fromkeys(("own_train","own_validation","protected","prior_external"),1))
            self.assertTrue(m["normalization_receipt_bytes_verified"])
            self.assertFalse(m["blackthink_scale_verified_by_this_pipeline"])
            self.assertEqual(m["status"],"QUARANTINE_NO_TRAINING")
            self.assertFalse(list((p/"output0").glob("*.btd")))
    def test_gate_failures(self):
        for i,case in enumerate(("malformed","count","hash","missing_role","stm","missing_normalization","normalization_hash","normalization_fields")):
            with self.subTest(case=case),tempfile.TemporaryDirectory() as d:
                p=pathlib.Path(d); g,f,h=self.gate_fixture(p); x=g["exclusions"][0]; q=p/x["path"]
                if case=="malformed":
                    q.write_text("00\n"); x["sha256"]=hashlib.sha256(q.read_bytes()).hexdigest()
                elif case=="count": x["rows"]=2
                elif case=="hash": x["sha256"]="0"*64
                elif case=="missing_role": g["exclusions"].pop()
                elif case=="stm": g["score_perspective"]="stm"
                elif case=="missing_normalization": del g["normalization_evidence"]
                elif case=="normalization_hash": g["normalization_evidence"]["sha256"]="0"*64
                elif case=="normalization_fields":
                    e=p/g["normalization_evidence"]["path"]; e.write_text("{}")
                    g["normalization_evidence"]["sha256"]=hashlib.sha256(e.read_bytes()).hexdigest()
                with self.assertRaises(ValueError): self.gate_run(p,g,f,h,i)
                self.assertFalse(list(p.glob("**/*.btd")))
if __name__=="__main__": unittest.main()
