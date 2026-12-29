import copy, random, struct, unittest
import chess
from verify_night_selfplay import game_rows, packed, orbit, board_from_key, REC, phase
from produce_night_selfplay import prefix_moves, telemetry

def synthetic():
    for seed in range(50):
        rng=random.Random(seed); prefix=prefix_moves(seed); b=chess.Board()
        for m in prefix:b.push_uci(m)
        s=[]
        for _ in range(400):
            if b.is_game_over(claim_draw=False):break
            legal=sorted(b.legal_moves,key=lambda m:m.uci()); move=rng.choice(legal)
            select=phase(b) in ("mid","end") and not b.is_check() and not b.is_capture(move) and move.promotion is None and b.halfmove_clock<80
            s.append(dict(uci=move.uci(),cp=37,nodes=10000,sel=bool(select),aligned=True,completed_depth=4));b.push(move)
        if b.is_game_over(claim_draw=False) and any(x['sel'] for x in s):
            return dict(budget=10000,seed=seed,game_id=42,prefix=prefix,search=s,result=b.outcome(claim_draw=False).result())
    raise RuntimeError("no synthetic terminal fixture")
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.g=synthetic()
    def test_feature_key(self):
        b=chess.Board(); k=packed(b); self.assertEqual(len(k),25)
        self.assertEqual(packed(board_from_key(k)),k)
        self.assertEqual(orbit(b),orbit(b.mirror()))
        self.assertEqual(orbit(b),orbit(b.transform(chess.flip_horizontal)))
    def test_seed_deterministic(self):
        self.assertEqual(prefix_moves(12),prefix_moves(12))
        self.assertNotEqual(prefix_moves(12),prefix_moves(13))
    def test_full_replay(self):
        budget,gid,seed,split,rows,n,ph=game_rows(self.g)
        self.assertEqual(budget,10000);self.assertEqual(gid,42)
        self.assertEqual(n,len(self.g["search"])*10000)
        self.assertTrue(rows);self.assertTrue(all(REC.unpack(r)[2]==37 for _,_,r,_ in rows))
        self.assertTrue(all(len(r)==32 for _,_,r,_ in rows)); self.assertTrue(all(p in ("mid","end") for _,_,_,p in rows))
    def test_illegal(self):
        g=copy.deepcopy(self.g);g["search"][0]["uci"]="a1a1"
        with self.assertRaises(ValueError):game_rows(g)
    def test_unfinished(self):
        g=copy.deepcopy(self.g);g["search"]=g["search"][:-1]
        with self.assertRaises(ValueError):game_rows(g)
    def test_result_mismatch(self):
        g=copy.deepcopy(self.g);g["result"]="0-1" if g["result"]!="0-1" else "1-0"
        with self.assertRaises(ValueError):game_rows(g)
    def test_underbudget_selected(self):
        g=copy.deepcopy(self.g);next(x for x in g["search"] if x["sel"])["nodes"]=9999
        with self.assertRaises(ValueError):game_rows(g)
    def test_mate_label(self):
        g=copy.deepcopy(self.g);next(x for x in g["search"] if x["sel"])["cp"]=None
        with self.assertRaises(ValueError):game_rows(g)
    def test_telemetry(self):
        best=chess.Move.from_uci("e2e4")
        info={"string":"ram72 nodes 10000 score 37 depth 7 completed e2e4 played e2e4 hidden 768"}
        self.assertEqual(telemetry(info,best,10000),(10000,37,7,True))
        self.assertEqual(telemetry({"string":info["string"].replace("completed e2e4","completed d2d4")},best,10000),(10000,37,7,False))
        with self.assertRaises(ValueError):telemetry({"string":info["string"].replace("hidden 768","hidden 0")},best,10000)
    def test_misaligned(self):
        g=copy.deepcopy(self.g);next(x for x in g["search"] if x["sel"])["aligned"]=False
        with self.assertRaises(ValueError):game_rows(g)
    def test_budget(self):
        g=copy.deepcopy(self.g);g["budget"]=5000
        with self.assertRaises(ValueError):game_rows(g)
if __name__=="__main__":unittest.main()
