import sys,unittest,pathlib
import verify_teacher40 as v
sys.path.insert(0,str(pathlib.Path.cwd()/'day25-expansion/agent05-v3'));import teacher_compare_v3 as p
class T(unittest.TestCase):
 def test_metric(self):
  a=[dict(id=str(i),game_id=str(i),cp20=i*30-1000,cp40=i*20-700,ref200=i*21-750,bestmove='a2a3',bestmove20='a2a4')for i in range(80)];self.assertEqual(v.metric(a),p.metric(a,'cp40'))
 def test_target(self):
  a=[dict(id=str(i),cp20=i,cp40=i+200 if i%2 else i+5,ref200=i*100)for i in range(100)];self.assertEqual(v.target(a),p.target_plan(a));b=[{**z,'ref200':-z['ref200']}for z in a];self.assertEqual(v.target(a),v.target(b))
 def test_duplicate_game(self):
  a=[dict(game_id='x',cp20=0,cp40=1,ref200=2,bestmove='a',bestmove20='a')]*2
  with self.assertRaises(ValueError):v.metric(a)
if __name__=='__main__':unittest.main()
