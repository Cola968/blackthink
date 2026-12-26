"""Actual immutable class10 plan/static schemas, missing first4 fail and tiny synthetic file only."""
import ast,datetime as dt,json,pathlib,tempfile,unittest
import class10_root_controller as c
D=pathlib.Path(__file__).resolve().parent;ROOT=D.parents[1]
def keyword_set(path,target):
 t=ast.parse(path.read_text())
 for n in ast.walk(t):
  if isinstance(n,ast.Assign)and any(isinstance(v,ast.Name)and v.id==target for v in n.targets)and isinstance(n.value,ast.Call)and isinstance(n.value.func,ast.Name)and n.value.func.id=='dict':
   schema=next((k.value.value for k in n.value.keywords if k.arg=='schema'and isinstance(k.value,ast.Constant)),None)
   if schema and (schema.endswith('CHUNK_LEASE_V1')or schema.endswith('CHUNK_TERMINAL_VERIFICATION_LEASE_V1')):return {k.arg for k in n.value.keywords if k.arg is not None}
 raise ValueError('missing static schema')
class T(unittest.TestCase):
 def test_plan_and_partition_distinct(self):
  p=(D/'GEN17-REALIZED-CLASS10-PLAN.json').read_bytes();q=json.loads(p);old=(D/'GEN17-REALIZED-CLASS9-PLAN.json').read_bytes();prev=json.loads(old)
  self.assertEqual(c.sha(p),c.PLAN);self.assertEqual(c.sha(old),c.PREVIOUS);self.assertEqual(len(q['ordered_shards']),164);self.assertEqual(len(q['chunks']),41);self.assertTrue(all(v['end_ordinal_exclusive']-v['start_ordinal']==4 for v in q['chunks']));self.assertFalse({r['directory']for r in q['ordered_shards']}&{r['directory']for r in prev['ordered_shards']})
  self.assertTrue(all(245100000<=r['seed_start']<=r['seed_end_inclusive']<245400000 for r in q['ordered_shards']))
  self.assertLessEqual(40*(c.PROD_CAP+c.IND_CAP)+c.ANC_CAP,c.TOTAL_CAP)
 def test_first4_missing_fail_closed(self):
  q=json.loads((D/'GEN17-REALIZED-CLASS10-PLAN.json').read_bytes());h=c.helper().h
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)
   with self.assertRaisesRegex(ValueError,'first4 actual descriptor absent'):c.verify_first4(p,p,h,'0'*64,q)
 def test_exact_static_lease_keys(self):
  q=json.loads((D/'GEN17-REALIZED-CLASS10-PLAN.json').read_bytes());n=1;chunk=q['chunks'][n];lo=c.utc();hi=lo+dt.timedelta(seconds=30)
  with tempfile.TemporaryDirectory()as d:
   r=pathlib.Path(d);out=r/'out';l=c.producer_lease(n,chunk,'0'*64,'1'*64,'3'*64,{},0,lo,hi,out)
   self.assertEqual(set(l),keyword_set(D/'gen17_class10_chunk.py','expected'))
   pe=r/'exit';pe.write_bytes(b'0\n');pw=r/'witness';pw.write_bytes(b'toy');p=r/'producer';p.write_bytes(b'toy');pl=r/'lease';pl.write_bytes(b'toy')
   s=dict(prod=(pl,p,None,pe,pw),pb=b'toy',plsha='2'*64,cpu=0)
   i=c.independent_lease(n,chunk,'0'*64,'1'*64,'3'*64,{},s,lo,hi,out)
   bindkeys={'chunk_index','chunk_sha256','first4_pair_sha256','sequence_grant_sha256','previous_receipt_chain_sha256','class9_comparison_plan_sha256'}
   self.assertEqual(set(i),keyword_set(ROOT/c.INDEPENDENT_REL,'expected')|bindkeys)
   self.assertEqual(i['producer_exit_sha256'],c.sha(b'0\n'));self.assertEqual(i['producer_witness_sha256'],c.sha(b'toy'));self.assertEqual(i['cpu'],l['cpu'])
   self.assertEqual(i['first4_pair_sha256'],l['first4_pair_sha256'])
 def test_bounded_file(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy';p.write_bytes(b'abc')
   self.assertEqual(c.bounded_read(p,3),b'abc')
   with self.assertRaises(ValueError):c.bounded_read(p,2)
if __name__=='__main__':unittest.main(verbosity=2)
