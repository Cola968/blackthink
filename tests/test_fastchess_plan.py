from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import chess
import chess.pgn
from fastchess_plan import make_book, audit


class TestBookAudit(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def test_book_unique_and_reproducible(self):
        src=self.root/"source.txt"
        src.write_text("e2e4 e7e5\nd2d4 d7d5\ne2e4 e7e5\nc2c4 e7e5\n")
        a,b=self.root/"a.pgn",self.root/"b.pgn"
        make_book(src,a,3,7);make_book(src,b,3,7)
        self.assertEqual(a.read_bytes(),b.read_bytes())
        with self.assertRaises(ValueError):
            make_book(src,self.root/"too-many.pgn",4,7)

    def test_audit_actual_mate_and_pair(self):
        book=self.root/"book.pgn";games=self.root/"games.pgn"
        src=self.root/"source.txt";src.write_text("f2f3 e7e5\n")
        make_book(src,book,1,7)
        with games.open("w") as f:
            for i,white in enumerate(("candidate","baseline")):
                b=chess.Board()
                for uci in "f2f3 e7e5 g2g4 d8h4".split():b.push_uci(uci)
                g=chess.pgn.Game.from_board(b)
                g.headers.update(Round=f"1.{i+1}",White=white,
                                 Black="baseline" if white=="candidate" else "candidate",Result="0-1")
                print(g,file=f,end="\n\n")
        self.assertEqual(audit(games,book,0,10)["penta"],[0,0,1,0,0])
        games.write_text(games.read_text().replace('0-1','1/2-1/2'))
        with self.assertRaises(ValueError):audit(games,book,0,10)


if __name__=="__main__":unittest.main()
