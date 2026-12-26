import unittest
import verify_filtered_order_diagnostic as q
def row(i,split,shard):
 return dict(ply=i,fen='x x x x x x',position_id=f'{shard:016x}'+q.sha(f'p{i}'.encode())[16:],score_cp=0,mate=None,bestmove='a2a3',game_index=i,split=split,result_stm=.5,phase='opening',network_symmetry_sha256=q.sha(f'k{i}'.encode()),source_score_cp=0,source_bestmove='a2a3',teacher_actual_nodes=40000,teacher_depth=2,teacher_requested_nodes=40000)
class Tests(unittest.TestCase):
 def setUp(self):
  self.o=[row(0,'validation',0),row(1,'train',1),row(2,'train',0),row(3,'train',1)];self.f=[self.o[2],self.o[3],self.o[0]];x=self.o[1];self.e=[{**{k:x[k]for k in q.KEYS-{'reason','tier_A','tier_B'}},'reason':'partial_holdout_A_or_B','tier_A':True,'tier_B':False}]
  self.m=[dict(file='train-000.btd',split='train',rows=1),dict(file='train-001.btd',split='train',rows=2),dict(file='validation-000.btd',split='validation',rows=1)]
  self.c=dict(original=4,filtered=3,exclusions=1,original_split={'train':3,'validation':1},filtered_split={'train':2,'validation':1},complement_split={'train':1})
 def check(self,f=None,e=None):return q.diagnose(iter(self.o),iter(self.f if f is None else f),iter(self.e if e is None else e),self.m,self.c,lambda:None)
 def test_source_transform(self):
  r=self.check();self.assertTrue(r['exact_source_transform_all_checks']);self.assertFalse(r['original_global_order_subsequence']);self.assertTrue(r['source_manifest_group_order_exact'])
 def test_changed_rows(self):
  r=self.check(f=[dict(self.f[0],score_cp=7),*self.f[1:]]);self.assertFalse(r['exact_source_transform_all_checks']);self.assertEqual(r['filtered_differing_field_name_counts'],{'score_cp':1})
 def test_order_and_exclusion(self):
  self.assertFalse(self.check(f=self.f[::-1])['exact_source_transform_all_checks'])
  self.assertFalse(self.check(e=[dict(self.e[0],tier_A=False,tier_B=False)])['exact_source_transform_all_checks'])
if __name__=='__main__':unittest.main()
