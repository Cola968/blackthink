import sys
import random
from pathlib import Path
import unittest
import chess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from nnue_rescore_par import partition_pending
from nnue_data import random_opening_move
class Pipeline(unittest.TestCase):
    def test_partition(self):
        entries=[{"file":str(i),"rows":i+1} for i in range(10)]
        groups=[partition_pending(entries,set(),3,i,0) for i in range(3)]
        self.assertEqual(sorted(e["file"] for g in groups for e in g),sorted(e["file"] for e in entries))
        self.assertEqual(groups,[partition_pending(entries[::-1],set(),3,i,0) for i in range(3)])
        group=partition_pending(entries,set(),1,0,12)
        self.assertLessEqual(sum(e["rows"] for e in group),12)
        other=partition_pending(entries,{e["file"] for e in group},1,0,0)
        self.assertEqual(len(group)+len(other),len(entries))
    def test_budget(self):
        with self.assertRaises(ValueError):partition_pending([{"file":"a","rows":100}],set(),1,0,99)
    def test_replay(self):
        for seed in range(20):
            a,b=chess.Board(),chess.Board()
            r1,r2=random.Random(seed),random.Random(seed)
            for _ in range(10):
                m=random_opening_move(a,r1,{"diverse_openings":True})
                n=random_opening_move(b,r2,{"diverse_openings":True})
                self.assertEqual(m,n)
                self.assertIn(m,a.legal_moves)
                a.push(m);b.push(n)
                self.assertEqual(a.fen(),b.fen())
if __name__=="__main__":unittest.main()
