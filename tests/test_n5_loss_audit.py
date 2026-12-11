import os,sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import chess,chess.engine,chess.pgn
import n5_loss_audit as a
def candidate():
    b=chess.Board()
    moves="g1f3 g8f6 f3g1 f6g8".split()
    for m in moves:b.push_uci(m)
    return dict(initial_fen=chess.STARTING_FEN,history_uci=moves,fen_before=b.fen(en_passant="fen"),uci="e2e4",time_trouble=False)
class Fake:
    def __init__(self, move="d2d4", mating=False):
        self.calls=[];self.move=move;self.mating=mating
    def analyse(self,b,limit,game,root_moves=None):
        self.calls.append((b.copy(),limit,game,root_moves))
        return {"pv":[root_moves[0] if root_moves else chess.Move.from_uci(self.move)],
                "score":chess.engine.PovScore(chess.engine.Mate(3) if self.mating else chess.engine.Cp(0 if root_moves else 200),b.turn),"nodes":100,"depth":3}
class Replay(unittest.TestCase):
    def test_repetition_history_preserved(self):
        c=candidate();b,m=a.replay_board(c)
        self.assertTrue(b.is_repetition(2));self.assertFalse(chess.Board(c["fen_before"]).is_repetition(2))
    def test_fresh_game_and_same_history(self):
        e=Fake();o=a.replay_candidate(e,candidate(),100)
        self.assertTrue(o["reproducible"])
        self.assertIsNot(e.calls[0][2],e.calls[1][2])
        self.assertTrue(all(x[0].is_repetition(2) for x in e.calls))
        self.assertEqual(e.calls[1][3],[chess.Move.from_uci("e2e4")])
    def test_same_move_not_flagged(self):
        self.assertFalse(a.replay_candidate(Fake("e2e4"),candidate(),100)["reproducible"])
    def test_mate_not_centipawn_gap(self):
        o=a.replay_candidate(Fake(mating=True),candidate(),100)
        self.assertTrue(o["mate_review"]);self.assertIsNone(o["gap"]);self.assertFalse(o["reproducible"])
    def test_mismatch_refused(self):
        c=candidate();c["history_uci"]=[]
        with self.assertRaises(ValueError):a.replay_board(c)
    def test_audit_history_and_missing_annotation_gap(self):
        def make(with_middle):
            g=chess.pgn.Game();g.headers.update({"White":"Blackthink","Black":"Other","Result":"0-1"})
            n=g
            for ply,uci in enumerate("g1f3 g8f6 f3g1 f6g8 e2e4 e7e5".split()):
                parent=n;n=parent.add_variation(chess.Move.from_uci(uci))
                if ply in (0,4) or (ply==2 and with_middle):
                    altmove=next(m for m in parent.board().legal_moves if m!=n.move)
                    alt=parent.add_variation(altmove)
                    alt.comment="[%eval -1.0,12]" if ply==4 else "[%eval 1.0,12]"
            return g
        with tempfile.TemporaryDirectory() as d:
            p=Path(d,"x.pgn")
            p.write_text(str(make(False))+"\n");self.assertEqual(a.audit(d)[0]["candidates"],[])
            p.write_text(str(make(True))+"\n")
            c=a.audit(d)[0]["candidates"][0]
            self.assertEqual(c["history_uci"],["g1f3","g8f6"])
            self.assertEqual(a.replay_board(c)[1].uci(),"f3g1")
    def test_game_not_blackthink_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,"x.pgn").write_text('[White "Other"]\n[Black "Nope"]\n[Result "0-1"]\n\n1. e4 0-1\n')
            self.assertEqual(a.audit(d),[])
    @unittest.skipUnless(os.getenv("BT_ENGINE") and os.getenv("BT_NET"),"own engine/net required")
    def test_actual_own_network(self):
        c=candidate();self.assertEqual(a.replay([{"candidates":[c]}],os.environ["BT_ENGINE"],os.environ["BT_NET"],50000),1)
        self.assertEqual(c["replay"]["status"],"screening_only")
        self.assertTrue(c["replay"]["exe_sha256"]);self.assertTrue(c["replay"]["net_sha256"])
if __name__=="__main__":unittest.main()
