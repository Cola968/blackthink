import unittest,copy
import verify_filtered_prefix_linkage as q
def row(i,split):
 return dict(ply=i,fen='x x x x x x',position_id=q.sha(f'p{i}'.encode()),score_cp=0,mate=None,bestmove='a2a3',game_index=i,split=split,result_stm=.5,phase='opening',network_symmetry_sha256=q.sha(f'k{i}'.encode()),source_score_cp=0,source_bestmove='a2a3',teacher_actual_nodes=40000,teacher_depth=2,teacher_requested_nodes=40000)
class Tests(unittest.TestCase):
 def setUp(self):
  self.o=[row(0,'train'),row(1,'train'),row(2,'validation')];self.f=[self.o[0],self.o[2]];x=self.o[1];self.e=[dict(position_id=x['position_id'],split='train',reason='partial_holdout_A_or_B',unknown_archive_extra='opaque')]
  self.c=dict(original=3,filtered=2,missing=1,original_split={'train':2,'validation':1},filtered_split={'train':1,'validation':1},missing_split={'train':1})
 def check(self,o=None,f=None,e=None):return q.reconcile(iter(self.o if o is None else o),iter(self.f if f is None else f),iter(self.e if e is None else e),self.c,lambda:None)
 def test_exact(self):
  r=self.check();self.assertEqual(r['complement_rows'],1);self.assertEqual(r['archived_exclusion_links'][0]['source_ordinal'],1);self.assertEqual(r['archived_nonidentity_fields_uninterpreted'],['unknown_archive_extra'])
 def test_negative(self):
  for f in ([self.f[1],self.f[0]],[dict(self.f[0],score_cp=1),self.f[1]],[self.f[0],row(8,'validation')]):
   with self.assertRaises(ValueError):self.check(f=f)
  for e in ([],[dict(self.e[0],reason='other')],[dict(self.e[0],position_id=self.o[0]['position_id'])],[dict(self.e[0],game_index=6)]):
   with self.assertRaises(ValueError):self.check(e=e)
 def test_dupe_source(self):
  with self.assertRaises(ValueError):self.check(o=[self.o[0],self.o[0],self.o[2]])
if __name__=='__main__':unittest.main()
