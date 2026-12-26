"""Only synthetic exact source transform, no historical row read."""
import unittest,copy
import filtered_order_diagnostic as d
import filtered_prefix_linkage as m
def row(i,split,shard):
 z={k:None for k in m.KEYS};z.update(game_index=i,ply=10,fen='8/8/8/8/8/8/8/8 w - - 0 1',position_id=f'{4*i+shard:016x}'+d.sha(str(i).encode())[16:],network_symmetry_sha256=d.sha(('net'+str(i)).encode()),split=split,score_cp=i)
 return z
def archive(r):return {**{k:r[k]for k in d.KEYS-{'reason','tier_A','tier_B'}},'reason':'partial_holdout_A_or_B','tier_A':True,'tier_B':False}
class Test(unittest.TestCase):
 def setUp(self):
  self.o=[row(0,'validation',0),row(1,'train',1),row(2,'train',0),row(3,'validation',0),row(4,'train',1),row(5,'train',0)]
  self.f=[self.o[2],self.o[1],self.o[0],self.o[3]]
  self.e=[archive(self.o[5]),archive(self.o[4])]
  self.m=[dict(file='train-000.btd',split='train',rows=2),dict(file='train-001.btd',split='train',rows=2),dict(file='validation-000.btd',split='validation',rows=2)]
  self.c=dict(original=6,filtered=4,exclusions=2,original_split={'train':4,'validation':2},filtered_split={'train':2,'validation':2},complement_split={'train':2})
 def result(self):return d.diagnose(iter(self.o),iter(self.f),iter(self.e),self.m,self.c,lambda:None,m.source_row)
 def test_source_transform_exact(self):
  r=self.result();self.assertTrue(r['exact_source_transform_all_checks']);self.assertFalse(r['original_global_order_subsequence'])
 def test_changed_field(self):
  self.f=copy.deepcopy(self.f);self.f[0]['score_cp']=999;r=self.result();self.assertFalse(r['exact_source_transform_all_checks']);self.assertEqual(r['filtered_differing_field_name_counts'],{'score_cp':1})
 def test_wrong_order(self):
  self.f.reverse();r=self.result();self.assertFalse(r['source_manifest_group_order_exact']);self.assertFalse(r['exact_source_transform_all_checks'])
 def test_wrong_exclusion_order(self):
  self.e.reverse();r=self.result();self.assertFalse(r['archived_complement_group_order_exact']);self.assertFalse(r['exact_source_transform_all_checks'])
 def test_bad_tier(self):
  self.e[0]['tier_A']=False;r=self.result();self.assertFalse(r['exact_source_transform_all_checks']);self.assertEqual(r['archived_field_reason_or_tier_mismatch'],1)
 def test_bad_reason(self):
  self.e[0]['reason']='unexpected';self.assertFalse(self.result()['exact_source_transform_all_checks'])
 def test_novel(self):
  self.f[0]=row(99,'train',0);r=self.result();self.assertEqual(r['filtered_novel_identity_rows'],1);self.assertFalse(r['exact_source_transform_all_checks'])
if __name__=='__main__':unittest.main(verbosity=2)
