"""Metadata-only tests and in-memory fake prior receipt schema; no actual source."""
import copy,pathlib,unittest
import gen17_class8_chunk as c
P=pathlib.Path
class ScopeTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.plan=c.parse(P(c.PLAN_REL).read_bytes());cls.classes=c.parse(P(c.g.CLASS_REL).read_bytes());cls.previous=c.parse(P(c.PREVIOUS_REL).read_bytes())
 def test_all_future_chunks(self):
  r=[]
  for j in range(1,20):
   q,x,d=c.select(self.plan,self.classes,self.previous,j);self.assertEqual(q['index'],j);r.extend(x)
  self.assertEqual(r,self.plan['ordered_shards'][2:]);self.assertEqual(len(r),38)
  for j in (0,-1,20,True):
   with self.assertRaises(ValueError):c.select(self.plan,self.classes,self.previous,j)
 def test_future_metadata_only(self):
  q,r,d=c.select(self.plan,self.classes,self.previous,1)
  class MetaOnly(c.h.Files):
   def read(self,name,*args):
    if name.startswith('gen17-night/shard-')and not name.endswith(('REPORT.json','.stderr')):raise AssertionError('raw history opened')
    return super().read(name,*args)
  f=MetaOnly(P.cwd(),lambda:None)
  x=c.v.preflight(f,self.plan,r,d,q);f.close();self.assertEqual(len(x),2)
 def test_future_actual_first2_required(self):
  class Missing:
   def read(self,*args):raise FileNotFoundError('no genuine first2 receipt yet')
  with self.assertRaises(FileNotFoundError):c.verify_first2(Missing(),'a'*64,self.plan)
 def fake(self,alter=None):
  # Pure fictional receipt objects, never persisted or authorized.
  q=self.plan['chunks'][0];ch=c.sha(c.canon(q));scope=dict(scope=c.SCOPE,source_run=c.g.RUN,plan_sha256=c.PLAN_SHA,chunk_index=0,chunk_sha256=ch,class9_comparison_plan_sha256=c.PREVIOUS_SHA,class_plan_sha256=c.g.CLASS_SHA,old_static_reserve_6023_absent=True,archived_disposition_only=True)
  roles={};raw={}
  def put(role,obj):
   b=obj if type(obj)is bytes else c.canon(obj)
   # avoid path arithmetic ambiguity: fixed scope and distinct filenames.
   name=str(P(c.FIRST_PAIR_REL).parent/('SYNTHETIC-ONLY-'+role));raw[name]=b;roles[role]=dict(path=name,bytes=len(b),sha256=c.sha(b));return c.sha(b)
  pl=put('producer_lease',dict(**scope,schema='RAM_AG04_GEN17_REALIZED_CLASS8_FIRST2_PROOF_LEASE_V1',verifier_sha256=c.FIRST_HELPER_SHA,exclusive=True,no_other_heavy_jobs=True))
  ex=put('producer_exit',b'0\n');put('independent_exit',b'0\n'if alter!='exit'else b'1\n')
  met={k:0 for k in c.METRICS};met.update({v:q['totals'][k]for k,v in c.RELATE.items()})
  flags={k:False for k in ('scout_search_recomputed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized')};flags.update({k:True for k in ('scout_bestmove_not_archived','opening_only_rejects_not_full_gameplay','separate_teacher_source_semantics_retained','no_alias_dedupe_authorized')})
  shards=[{k:x[k]for k in ('directory','container_sha256','container_paths','file_refs_sha256')}for x in self.plan['ordered_shards'][:2]];sd=c.sha(c.canon(shards));common=dict(**scope,**met,**flags,actual_shards_replayed=2,actual_worker_paths_replayed=q['totals']['workers'],shards_sha256=sd)
  p=put('producer_receipt',dict(**common,schema='AG04_GEN17_REALIZED_CLASS8_FIRST2_PREFIX_RECEIPT_V1',verifier_sha256=c.FIRST_HELPER_SHA,status='SCOPED_REALIZED_PREFIX_PROOF_REVIEW_PENDING',all_scoped_full_histories_legal=True,source_pins=c.SRC,root_lease_sha256=pl,shards=shards))
  il=put('independent_lease',dict(**scope,schema='RAM_AG07_GEN17_REALIZED_CLASS8_FIRST2_TERMINAL_VERIFICATION_LEASE_V1',verifier_sha256=c.FIRST_INDEPENDENT_SHA,producer_receipt_sha256=p,producer_lease_sha256=pl,exclusive=True,no_other_heavy_jobs=True,producer_exit=0,no_active_gen17_realized_process=True))
  i=dict(**common,schema='AG07_GEN17_REALIZED_CLASS8_FIRST2_TERMINAL_INDEPENDENT_V1',verifier_sha256=c.FIRST_INDEPENDENT_SHA,status='SCOPED_REALIZED_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING',agent='AG07',producer_lease_sha256=pl,producer_receipt_sha256=p,verification_lease_sha256=il,producer_exit_sha256=ex,exact_independent_per_worker_and_shard_ledger_equality=True)
  if alter=='count':i['actual_worker_attempts_replayed']+=1
  if alter=='scope':i['training_authorized']=True
  if alter=='reserve':i['old_static_reserve_6023_absent']=False
  if alter=='producer':i['producer_receipt_sha256']='a'*64
  put('independent_receipt',i)
  d=dict(schema='RAM_GEN17_CLASS8_FIRST2_TERMINAL_PAIR_V1',scope=c.SCOPE,source_run=c.g.RUN,plan_sha256=c.PLAN_SHA,chunk_index=0,chunk_sha256=ch,shards_sha256=sd,refs=roles,old_static_reserve_6023_absent=True,archived_disposition_only=True,producer_exit=0,independent_exit=0,actual_shards=2,actual_worker_paths=q['totals']['workers'],actual_attempts=q['totals']['attempts'],actual_complete_paths=q['totals']['complete'],actual_retained_rows=q['totals']['retained'],actual_excluded_rows=q['totals']['expected_excluded'],all_scoped_full_histories_legal=True,exact_independent_per_worker_and_shard_ledger_equality=True,all_prior_coverage_complete=False,candidate_wholepath_intersection_completed=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
  raw[c.FIRST_PAIR_REL]=c.canon(d)
  class Reader:
   def read(self,n,h,sz=None):
    b=raw[n];assert c.sha(b)==h and (sz is None or len(b)==sz);return b
  return Reader(),c.sha(raw[c.FIRST_PAIR_REL])
 def test_fake_schema_only(self):
  f,h=self.fake();self.assertEqual(c.verify_first2(f,h,self.plan)['actual_shards'],2)
  for bad in ('exit','count','scope','producer','reserve'):
   f,h=self.fake(bad)
   with self.assertRaises(ValueError):c.verify_first2(f,h,self.plan)
if __name__=='__main__':unittest.main()
