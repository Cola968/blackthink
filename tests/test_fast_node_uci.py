import os,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import chess,chess.engine
from fast_node_uci import FastNodeEngine

@unittest.skipUnless(os.environ.get("BT_TEST_ENGINE") and os.environ.get("BT_TEST_NET"),"own built engine/net required")
class Transport(unittest.TestCase):
    def setUp(self):
        self.engine=os.environ["BT_TEST_ENGINE"];self.net=os.environ["BT_TEST_NET"]
    def test_move_parity_and_guards(self):
        a=chess.engine.SimpleEngine.popen_uci(self.engine)
        b=FastNodeEngine(self.engine)
        try:
            opts={"EvalFile":self.net,"Threads":1,"Hash":1}
            a.configure(opts);b.configure(opts)
            board=chess.Board()
            game=object()
            for _ in range(24):
                if board.is_game_over():break
                limit=chess.engine.Limit(nodes=1000)
                x=a.play(board,limit,game=game).move
                y=b.play(board,limit,game=game).move
                self.assertEqual(x,y)
                board.push(x)
            with self.assertRaises(ValueError):b.play(board,chess.engine.Limit(time=.1),game)
            with self.assertRaises(ValueError):b.configure({**opts,"Threads":2})
            with self.assertRaises(ValueError):b.configure({**opts,"SyzygyPath":"unsafe"})
            with self.assertRaises(ValueError):b.configure({**opts,"EvalFile":"/no-such-blackthink-network"})
        finally:a.quit();b.quit()
if __name__=="__main__":unittest.main()
