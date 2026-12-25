import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import teacher_compare_v3 as t
class T(unittest.TestCase):
 def row(self,i,cp20=0,cp40=100,ref=120):return dict(id=str(i),game_id='g'+str(i),cp20=cp20,cp40=cp40,ref200=ref,bestmove='e2e4',bestmove20='e2e4')
 def test_matched_better(self):
  q=t.metric([self.row(i)for i in range(5)],'cp40');self.assertEqual(q['delta_raw'],-100);self.assertEqual(q['game_bootstrap95'],[-100,-100]);self.assertLess(q['soft_mse_candidate'],q['soft_mse20'])
 def test_game_duplicate_rejected(self):
  with self.assertRaises(ValueError):t.metric([self.row(0),self.row(0)],'cp40')
 def test_target_ref_independent(self):
  a=[self.row(i,0,120)for i in range(50)]+[self.row(i,0,20)for i in range(50,100)];b=copy.deepcopy(a)
  for i,q in enumerate(b):q['ref200']=100000-i*100
  self.assertEqual(t.target_plan(a),t.target_plan(b));p=t.target_plan(a);self.assertEqual(len(p),100);self.assertEqual(sum(q['group']=='high_disagreement'for q in p),50)
 def test_insufficient_target_control(self):self.assertEqual(t.target_plan([self.row(i)for i in range(100)]),[])
if __name__=='__main__':unittest.main()
