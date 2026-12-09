import collections,pathlib,random,tempfile,unittest
import chess,chess.polyglot
from build_neutral_book import build,LINES
class BookTests(unittest.TestCase):
 def test_book(self):
  with tempfile.TemporaryDirectory() as d:
   f=pathlib.Path(d)/'book.bin'; self.assertGreater(build(f),100)
   with chess.polyglot.open_reader(f) as reader:
    for line in LINES:
     b=chess.Board()
     for san in line.split():
      m=b.parse_san(san)
      self.assertIn(m,[e.move for e in reader.find_all(b)])
      b.push(m)
    rng=random.Random(42); counts=collections.Counter()
    for _ in range(100):
     b=chess.Board()
     for __ in range(12):
      m=reader.weighted_choice(b,random=rng).move
      self.assertIn(m,b.legal_moves)
      if not b.ply(): counts[m.uci()]+=1
      b.push(m)
     self.assertEqual(list(reader.find_all(b)),[])
    self.assertEqual(len(counts),4)
    print("first move distribution",counts)
if __name__=="__main__":unittest.main()
