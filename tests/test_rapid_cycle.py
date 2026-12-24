import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import n4_rapid_cycle as c
from sprt import ADJUDICATION_VERSION

class RapidCycle(unittest.TestCase):
    def test_match_requires_hash_bound_valid_pairs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for name in ("engine","cand","base","openings","runner"):
                (root/name).write_text(name)
            state=root/"test.jsonl"
            cmd=[sys.executable,str(root/"runner"),"--candidate",str(root/"engine"),"--baseline",str(root/"engine"),
                "--cand-opt","EvalFile="+str(root/"cand"),"--base-opt","EvalFile="+str(root/"base"),
                "--openings",str(root/"openings"),"--state",str(state),"--max-pairs","400",
                "--elo0","0","--elo1","10","--alpha",".05","--beta",".05","--min-pairs","40"]
            c.bind_match(cmd)
            def write(points,forfeits=[],adjudication=ADJUDICATION_VERSION):
                r=[dict(idx=i,game_points=(p:=points if i%2 else [points[0],.5]),penta=int(sum(p)*2),forfeits=forfeits,adjudication=adjudication) for i in range(100)]
                state.write_text("".join(json.dumps(x)+"\n" for x in r))
            write([1,1]);self.assertEqual(c.frozen_match(cmd)["decision"],c.PASS)
            write([0,0]);self.assertEqual(c.frozen_match(cmd)["decision"],c.FAIL)
            write([.5,.5]);self.assertEqual(c.frozen_match(cmd)["decision"],"INCONCLUSIVE")
            write([1,1],["baseline"])
            with self.assertRaises(ValueError):c.frozen_match(cmd)
            write([1,1],adjudication="obsolete")
            with self.assertRaises(ValueError):c.frozen_match(cmd)
            write([1,1]);(root/"cand").write_text("different")
            with self.assertRaises(ValueError):c.frozen_match(cmd)
    def test_opening_leakage_detected(self):
        import chess
        import nnue_pack as npk
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);b=chess.Board();b.push_uci("e2e4")
            (root/"train-000.btd").write_bytes(npk.pack_board(b,0,1,0))
            (root/"manifest.json").write_text(json.dumps({"files":[{"file":"train-000.btd"}]}))
            opening=root/"opening.txt";opening.write_text("e2e4 e7e5\n")
            with self.assertRaises(ValueError):c.check_opening_overlap(root,[opening])
            opening.write_text("d2d4 d7d5\n")
            c.check_opening_overlap(root,[opening])
    def test_missing_d1_d6_rejected_before_audit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"manifest.json").write_text(json.dumps({"label_source":"own"}))
            q=p/"qc.json";q.write_text(json.dumps({"pack_manifest_sha256":c.sha(p/"manifest.json"),"all_gates_pass":True,"gates":{"D1":True}}))
            with patch.object(c,"audit",side_effect=AssertionError("must fail first")):
                with self.assertRaises(ValueError):c.pack_gate(p,q,10)
if __name__=="__main__":unittest.main()
