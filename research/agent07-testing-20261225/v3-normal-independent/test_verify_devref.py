import unittest,chess
import verify_devref as v
class T(unittest.TestCase):
 def data(self):
  b=chess.Board();b.push_uci('e2e4');return {'id':'x','game_sha256':'g','true_fen':b.fen(en_passant='fen'),'history_moves':['e2e4']}
 def raw(self,n=200000,d=5,m='e7e5',s=12,i=0):return ('position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n'+f'{i}\t{n}\t{d}\t{m}\t{s}\t123\n').encode()
 def test_valid(self):
  out,reject,n=v.parse(self.raw(s=2045),[(0,self.data())]);self.assertEqual(out[0]['cp'],2045);self.assertEqual(n,200000);self.assertFalse(reject)
 def test_rejected(self):
  for args in [{'n':199999},{'d':1},{'s':31900}]:self.assertEqual(v.parse(self.raw(**args),[(0,self.data())])[0],[])
 def test_negative(self):
  for args in [{'n':200001},{'i':1},{'m':'e2e4'}]:
   with self.assertRaises((ValueError,chess.IllegalMoveError)):v.parse(self.raw(**args),[(0,self.data())])
if __name__=='__main__':unittest.main()
