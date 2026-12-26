"""Harmless synthetic row linkage tests, no historical input opened."""
import copy,unittest
import filtered_prefix_linkage as m
def row(i,split):
 d={k:None for k in m.KEYS};d.update(game_index=i,ply=10,fen='8/8/8/8/8/8/8/8 w - - 0 1',position_id=m.sha(('p'+str(i)).encode()),network_symmetry_sha256=m.sha(('n'+str(i)).encode()),split=split,score_cp=i)
 return d
class Test(unittest.TestCase):
 def setUp(self):
  self.o=[row(i,s)for i,s in enumerate(['train','train','validation','validation'])];self.f=[self.o[0],self.o[2]];self.e=[dict(position_id=self.o[1]['position_id'],split='train',reason='partial_holdout_A_or_B'),dict(network_symmetry_sha256=self.o[3]['network_symmetry_sha256'],split='validation',reason='partial_holdout_A_or_B')]
  self.c=dict(original=4,filtered=2,missing=2,original_split={'train':2,'validation':2},filtered_split={'train':1,'validation':1},missing_split={'train':1,'validation':1})
 def check(self):return m.reconcile(iter(self.o),iter(self.f),iter(self.e),self.c,lambda:None)
 def test_exact(self):self.assertEqual(self.check()['complement_rows'],2)
 def test_changed_score(self):
  self.f=copy.deepcopy(self.f);self.f[0]['score_cp']=999
  with self.assertRaises(ValueError):self.check()
 def test_bad_order(self):
  self.f.reverse()
  with self.assertRaises(ValueError):self.check()
 def test_wrong_reason(self):
  self.e[0]['reason']='different'
  with self.assertRaises(ValueError):self.check()
 def test_duplicate_exclusion(self):
  self.e[1]=self.e[0]
  with self.assertRaises(ValueError):self.check()
 def test_inconsistent_identity(self):
  self.e[0]['network_symmetry_sha256']=self.o[3]['network_symmetry_sha256']
  with self.assertRaises(ValueError):self.check()
 def test_archived_source_field_mismatch(self):
  self.e[0]['game_index']=999
  with self.assertRaises(ValueError):self.check()
if __name__=='__main__':unittest.main(verbosity=2)
