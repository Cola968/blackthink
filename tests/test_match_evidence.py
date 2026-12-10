import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import chess,chess.pgn
from audit_match_evidence import audit_pair
class Evidence(unittest.TestCase):
    def record(self):
        b=chess.Board()
        for m in "f2f3 e7e5 g2g4 d8h4".split():b.push_uci(m)
        pg=[]
        for i in range(2):
            g=chess.pgn.Game.from_board(b)
            g.headers.update(Round=f"1.{i+1}",White="candidate" if i==0 else "baseline",
                Black="baseline" if i==0 else "candidate",Result="0-1",Termination="checkmate",
                NodeLimit="100",TimeControl="-")
            pg.append(str(g))
        return dict(idx=0,game_points=[0,1],penta=2,forfeits=[],nodes=100,pgn=pg)
    def test_proven_pair_and_tampering(self):
        r=self.record()
        self.assertEqual(audit_pair(r,["f2f3","e7e5"],100),[0,1])
        for key,value in dict(nodes=200,penta=4,game_points=[1,1],forfeits=["baseline"]).items():
            bad={**r,key:value}
            with self.assertRaises(ValueError):audit_pair(bad,["f2f3","e7e5"],100)
        bad=copy.deepcopy(r);bad["pgn"][0]=bad["pgn"][0].replace('0-1','1/2-1/2')
        with self.assertRaises(ValueError):audit_pair(bad,["f2f3","e7e5"],100)
        with self.assertRaises(ValueError):audit_pair(r,["e2e4"],100)
if __name__=="__main__":unittest.main()
