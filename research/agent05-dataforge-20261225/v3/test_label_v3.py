import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import label_v3 as l
class T(unittest.TestCase):
 def raw(self,n=20000,d=5,m='e7e5',s=12,i=0):return ('position\tactual_nodes\tdepth\tbestmove\tscore\tsearch_ns\n'+f'{i}\t{n}\t{d}\t{m}\t{s}\t123\n').encode()
 def runrow(self,raw):return l.parse_labels(raw,[(0,{'id':'x'})],{'x':['e2e4']})[0]
 def test_valid(self):self.assertEqual(self.runrow(self.raw())['status'],'accepted')
 def test_nonexact(self):self.assertEqual(self.runrow(self.raw(n=19999))['status'],'nonexact_or_depth')
 def test_mate(self):self.assertEqual(self.runrow(self.raw(s=31900))['status'],'mate')
 def test_overrun(self):
  with self.assertRaises(ValueError):self.runrow(self.raw(n=20001))
 def test_wrong_id(self):
  with self.assertRaises(ValueError):self.runrow(self.raw(i=1))
 def test_illegal(self):
  with self.assertRaises(ValueError):self.runrow(self.raw(m='e2e4'))
if __name__=='__main__':unittest.main()
