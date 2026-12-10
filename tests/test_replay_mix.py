import json
import sys
import tempfile
import unittest
from pathlib import Path
import chess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from nnue_replay_mix import mix
from nnue_pack import pack_board, file_digest, audit_pack
from n4_rapid_cycle import replay_gate

def rec(move, game, score=0):
    b=chess.Board();b.push_uci(move)
    return pack_board(b,score,1,game)

def fixture(root,tr,va):
    root.mkdir()
    files=[]
    for split,rows in (("train",tr),("validation",va)):
        p=root/(split+"-000.btd");p.write_bytes(b"".join(rows))
        files.append(dict(file=p.name,split=split,rows=len(rows),sha256=file_digest(p)))
    m=root/"manifest.json";m.write_text(json.dumps(dict(schema=1,format="BTDATA1",record_bytes=32,
        dedup="network",label_source="own",teacher_manifest_sha256=None,
        rows=dict(train=len(tr),validation=len(va)),files=files)))
    q=root/"qc.json";q.write_text(json.dumps(dict(all_gates_pass=True,pack_manifest_sha256=file_digest(m),
        gates={f"D{i}":True for i in range(1,7)})))
    return q

class Replay(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.r=Path(self.t.name);self.old=self.r/"old";self.new=self.r/"new"
        self.ot=[rec(m,0,100) for m in ("e2e4","d2d4","g1f3","b1c3")]
        self.nt=[rec(m,0,200) for m in ("e2e4","a2a3","a2a4","b2b3","b2b4","c2c3")]
        self.oq=fixture(self.old,self.ot,[rec("h2h3",1)])
        self.nq=fixture(self.new,self.nt,[rec("d2d4",1),rec("h2h4",1)])
    def go(self,out):
        return mix(self.old,self.new,self.oq,self.nq,out)
    def test_exact_ratio_fresh_validation_and_provenance(self):
        a=self.r/"a";b=self.r/"b"
        m=self.go(a);self.go(b)
        self.assertEqual(m["replay"]["actual_old_fraction"],.25)
        self.assertEqual(m["rows"],dict(train=8,validation=1))
        self.assertEqual((a/"train-000.btd").read_bytes(),b"".join(self.nt))
        self.assertEqual((a/"validation-000.btd").read_bytes(),rec("h2h4",1))
        self.assertEqual((a/"train-001.btd").read_bytes(),(b/"train-001.btd").read_bytes())
        self.assertEqual(audit_pack(a)[0]["rows"],m["rows"])
        self.assertEqual(m["replay"]["old_game_id_offset"],2)
    def test_parent_binding(self):
        out=self.r/"mixed";self.go(out)
        parent={"pack_manifest_sha256":file_digest(self.old/"manifest.json")}
        replay_gate(out,parent,"final")
        with self.assertRaises(ValueError):replay_gate(out,{"pack_manifest_sha256":"wrong"},"rapid")
        with self.assertRaises(ValueError):replay_gate(self.new,parent,"final")
        replay_gate(self.new,parent,"pilot")
    def test_failed_gate_no_output(self):
        self.oq.write_text("{}")
        with self.assertRaises(ValueError):self.go(self.r/"bad")
        self.assertFalse((self.r/"bad").exists())
    def test_no_overwrite(self):
        with self.assertRaises(ValueError):self.go(self.new)
if __name__=="__main__":unittest.main()
