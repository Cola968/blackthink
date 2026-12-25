import sys,random,unittest,chess,pathlib
import verify_labels as v
sys.path.insert(0,str(pathlib.Path.cwd()/'gen17-pipeline-audit-20261225/tools'));import nnue_pack as p
sys.path.insert(0,str(pathlib.Path.cwd()/'day25-expansion/agent05-v3'));import label_v3 as l
class Tests(unittest.TestCase):
 def test_record_independent(self):
  b=chess.Board();r=random.Random(3107)
  for i in range(500):
   cp=r.randrange(-1000,1001);idx=2600450000+i;z=v.record(b,cp,idx);self.assertEqual(z,p.pack_board(b,cp,255,idx));self.assertEqual(v.unpack(z),(b.piece_map(),cp,255,int(not b.turn),idx));b=chess.Board()if b.is_game_over()else b.copy();
   if not b.is_game_over():b.push(r.choice(list(b.legal_moves)))
 def raw(self,n=20000,d=5,m='e7e5',s=12,i=0):return ('position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n'+f'{i}\t{n}\t{d}\t{m}\t{s}\t123\n').encode()
 def test_accepted_rejected_parity(self):
  for n,d,score in [(20000,5,12),(19999,5,12),(20000,1,12),(20000,5,31900)]:
   r=self.raw(n=n,d=d,s=score);e=[(0,{'id':'x'})];h={'x':['e2e4']};self.assertEqual(v.label_rows(r,e,h),l.parse_labels(r,e,h))
 def test_negative(self):
  for r in [self.raw(n=20001),self.raw(i=1),self.raw(m='e2e4')]:
   with self.assertRaises((ValueError,chess.IllegalMoveError)):v.label_rows(r,[(0,{'id':'x'})],{'x':['e2e4']})
if __name__=='__main__':unittest.main()
