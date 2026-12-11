import os
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import chess
import chess.pgn
import n4_strong_calibrate as c

class Strong(unittest.TestCase):
    def test_paired_estimate(self):
        rows=[{"elo":2700,"pairs":[1]*40},{"elo":2900,"pairs":[1]*40}]
        self.assertAlmostEqual(c.estimate(rows),2800,places=7)
        self.assertIsNone(c.estimate([{"elo":2700,"pairs":[2]*40}]))
    def test_clustered_bootstrap_keeps_unbounded_samples(self):
        rows=[{"elo":2700,"error95":0,"pairs":[0,2],"pair_rounds":[0,1]},
              {"elo":2900,"error95":0,"pairs":[0,2],"pair_rounds":[0,1]}]
        out=c.clustered_ci(rows,2,42,2000)
        self.assertEqual(out["ci95"],[None,None])
        self.assertFalse(out["ci95_finite"])
        self.assertGreater(out["bootstrap_unbounded_low"],400)
        self.assertGreater(out["bootstrap_unbounded_high"],400)
        self.assertEqual(out["bootstrap_samples"],2000)
    def test_clustered_missing_pairs_and_finite_interval(self):
        rows=[{"elo":2700,"error95":0,"pairs":[1]*3,"pair_rounds":[0,1,3]},
              {"elo":2900,"error95":0,"pairs":[1]*3,"pair_rounds":[0,2,3]}]
        out=c.clustered_ci(rows,4,42,100)
        self.assertTrue(out["ci95_finite"])
        self.assertEqual(out["bootstrap_samples"],100)
        self.assertLessEqual(out["ci95"][0],2800)
        self.assertGreaterEqual(out["ci95"][1],2800)
    def test_invalid_pair_indices(self):
        with self.assertRaises(ValueError):
            c.clustered_ci([{"elo":2700,"error95":0,"pairs":[1,1],"pair_rounds":[0,0]}],2,42)
    def test_technical_pair_removed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"r.pgn"
            def game(round_,white,black,technical=False):
                b=chess.Board()
                g=chess.pgn.Game();g.headers.update({"Round":str(round_), "White":white,"Black":black,"Result":"0-1"})
                node=g
                for m in "f2f3 e7e5 g2g4 d8h4".split()[:1 if technical else 4]:
                    move=b.parse_uci(m); node=node.add_variation(move); b.push(move)
                return str(g)
            p.write_text("\n\n".join([game(1,"Blackthink","Opp"),game(1,"Opp","Blackthink"),
                                        game(2,"Blackthink","Opp",True),game(2,"Opp","Blackthink"),
                                        game(3,"Opp","Blackthink")])+"\n\n")
            a,valid=c.audit_anchor(p,[(),(),()],"Opp")
            self.assertEqual(a["pairs"],[1])
            self.assertEqual(a["pair_rounds"],[0])
            self.assertEqual(a["excluded_pair_games"],3)
            self.assertEqual(a["candidate_technical_losses"],1)
            self.assertEqual(len(valid),2)
    @unittest.skipUnless(os.environ.get("BT_ENGINE") and os.environ.get("BT_NET"),"N4 binary not provided")
    def test_actual_network(self):
        p=Path(os.environ["BT_ENGINE"]);n=Path(os.environ["BT_NET"])
        with chess.engine.SimpleEngine.popen_uci(str(p)) as e: name=e.id["name"]
        self.assertEqual(c.options(p,n,32,name)["EvalFile"],str(n))
if __name__=="__main__":unittest.main()
