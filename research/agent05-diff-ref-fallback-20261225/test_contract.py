"""Synthetic only: never opens a source or teacher artifact."""
import hashlib
import unittest
import contract_logic as c

def digest(x): return hashlib.sha256(str(x).encode()).hexdigest()
def row(i,p=16,phase='opening',stm='white',key=None,game=None):
 return dict(id=digest(('id',i,p)),index=c.SEED+i,ply=p,phase=phase,stm=stm,canonical_sha256=digest(('canonical',i,p) if key is None else key),history_sha256=digest(('history',i,p)),game_sha256=digest(('raw',i)),game_moves_sha256=digest(('moves',i) if game is None else game))
def result(r,n,i,**kw):
 x=dict(id=r['id'],ordinal=i,actual_nodes=n,depth=3,raw_cp=42,bestmove='a2a3',search_ns=1,legal_move=True);x.update(kw);return x

class ContractTests(unittest.TestCase):
 def test_floor_math(self):
  x=c.storage(20957446144,3029676032)
  self.assertEqual(x['source_required'],2925527040)
  self.assertEqual(x['label_preflight_required'],2902458368)
  self.assertEqual(x['before_source_to_preserve_train'],3068198912)
  self.assertTrue(x['source_ok'])
  self.assertFalse(x['full_path_to_training_ok'])
 def test_one_per_game_selected_and_stable(self):
  a,b,d=row(1),row(1,19),row(2)
  q={('opening','white'):2}
  x=c.freeze([a,b,d],q);y=c.freeze([d,b,a],q)
  self.assertEqual(x,y);self.assertEqual(len(x),2);self.assertEqual(len({r['index'] for r in x}),2)
 def test_same_full_moves_or_canonical_not_reused(self):
  a,b,d=row(1,game='dup'),row(2,game='dup'),row(3,key='same')
  e=row(4,key='same')
  with self.assertRaises(ValueError):c.freeze([a,b,d,e],{('opening','white'):3})
 def test_no_score_fields(self):
  a=row(1);a['scout_cp']=20
  with self.assertRaises(ValueError):c.freeze([a],{('opening','white'):1})
 def test_rank_invariant_under_raw_game_score_receipt_hash(self):
  a,b,d=row(1),row(2),row(3)
  p=[a,b,d];q={('opening','white'):2}
  before=[(r['index'],r['ply'])for r in c.freeze(p,q)]
  p2=[dict(r,id=digest(('changed',r['id'])),game_sha256=digest(('changed',r['game_sha256']))) for r in p]
  self.assertEqual([(r['index'],r['ply'])for r in c.freeze(p2,q)],before)
 def test_duplicate_row_and_conflicting_game_fail(self):
  a=row(1);b=row(1,19);b['game_sha256']=digest('wrong')
  for p in ([a,a],[a,b]):
   with self.assertRaises(ValueError): c.freeze(p,{('opening','white'):1})
 def test_raw_game_hash_collision_blocks(self):
  a,b=row(1),row(2);b['game_sha256']=a['game_sha256']
  with self.assertRaises(ValueError):c.freeze([a,b],{('opening','white'):1})
 def test_200k_bound_blocks_whole_retained_reference_not_filter(self):
  p=[row(1)]
  for adverse in (29999,-29999,30000,-30000,31871,-31871,31872,-31872):
   t={n:[result(p[0],n,0)]for n in c.BUDGETS};t[200000][0]['raw_cp']=adverse
   kept,_=c.common_partition(p,t)
   self.assertEqual(len(kept),int(abs(adverse)<31872))
   self.assertEqual(c.metric_compatibility(kept,t)['metric_compatibility_pass'],not(30000<=abs(adverse)<31872))
 def test_budget_intersection_no_replacement(self):
  p=[row(i) for i in range(3)]
  tables={n:[result(r,n,i)for i,r in enumerate(p)]for n in c.BUDGETS}
  tables[40000][1]['actual_nodes']=39999
  tables[200000][2]['raw_cp']=31872
  self.assertEqual(c.common(p,tables,minimum=1),[p[0]['id']])
  with self.assertRaises(ValueError): c.common(p,tables,minimum=2)
 def test_omitted_or_reordered_label_rejected(self):
  p=[row(1),row(2)]
  for wrong in ('omit','reorder','overrun','illegal'):
   t={n:[result(r,n,i)for i,r in enumerate(p)]for n in c.BUDGETS}
   if wrong=='omit':t[20000].pop()
   if wrong=='reorder':t[20000].reverse()
   if wrong=='overrun':t[20000][0]['actual_nodes']=20001
   if wrong=='illegal':t[20000][0]['legal_move']=False
   with self.assertRaises(ValueError):c.common(p,t,minimum=1)

if __name__=='__main__':unittest.main(verbosity=2)
