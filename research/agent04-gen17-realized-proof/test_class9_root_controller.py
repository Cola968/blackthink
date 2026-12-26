"""Actual immutable metadata/static lease schema tests; no raw histories."""
import ast,datetime as dt,json,pathlib,tempfile,unittest
import class9_root_controller as c
D=pathlib.Path(__file__).resolve().parent;ROOT=D.parents[1]
def keyword_set(path,target):
 t=ast.parse(path.read_text())
 for n in ast.walk(t):
  if isinstance(n,ast.Assign)and any(isinstance(v,ast.Name)and v.id==target for v in n.targets)and isinstance(n.value,ast.Call)and isinstance(n.value.func,ast.Name)and n.value.func.id=='dict':
   return {k.arg for k in n.value.keywords if k.arg is not None}
 raise ValueError('missing static schema')
class T(unittest.TestCase):
 def test_first4_and_partition(self):
  h=c.helper().h;src,first,p=c.verify_first4(D,h);self.assertEqual(first['actual_shards'],4);self.assertEqual(c.sha(c.canon(src)),c.SOURCE_PINS_SHA)
  q=json.loads((D/'GEN17-REALIZED-CLASS9-PLAN.json').read_bytes());self.assertEqual(c.sha((D/'GEN17-REALIZED-CLASS9-PLAN.json').read_bytes()),c.PLAN);self.assertEqual(len(q['ordered_shards']),207);self.assertEqual(len(q['chunks']),52);self.assertEqual(q['chunks'][-1]['end_ordinal_exclusive']-q['chunks'][-1]['start_ordinal'],3)
  self.assertLessEqual(51*(c.PROD_CAP+c.IND_CAP)+c.ANC_CAP,c.TOTAL_CAP)
 def test_lease_exact_static_keys(self):
  q=json.loads((D/'GEN17-REALIZED-CLASS9-PLAN.json').read_bytes());src=json.loads((D/'E126-GEN17-REALIZED-ACTUAL.json').read_bytes())['source_pins'];n=1;chunk=q['chunks'][n];lo=c.utc();hi=lo+dt.timedelta(seconds=30)
  with tempfile.TemporaryDirectory()as d:
   r=pathlib.Path(d);out=r/'out';l=c.producer_lease(n,chunk,'0'*64,'1'*64,src,0,lo,hi,out)
   self.assertEqual(set(l),keyword_set(D/'gen17_class9_chunk.py','expected'))
   pe=r/'exit';pe.write_bytes(b'0\n');pw=r/'witness';pw.write_bytes(b'toy');p=r/'producer';p.write_bytes(b'toy');pl=r/'lease';pl.write_bytes(b'toy')
   s=dict(prod=(pl,p,None,pe,pw),pb=b'toy',plsha='2'*64,cpu=0)
   i=c.independent_lease(n,chunk,'0'*64,'1'*64,src,s,lo,hi,out)
   bindkeys={'chunk_index','chunk_sha256','first4_pair_sha256','sequence_grant_sha256','previous_receipt_chain_sha256'}
   self.assertEqual(set(i),keyword_set(ROOT/c.INDEPENDENT_REL,'expected')|bindkeys)
   self.assertEqual(i['producer_exit_sha256'],c.sha(b'0\n'));self.assertEqual(i['producer_witness_sha256'],c.sha(b'toy'));self.assertEqual(i['cpu'],l['cpu'])
 def test_bounded_regular_artifact(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy';p.write_bytes(b'abc')
   self.assertEqual(c.bounded_read(p,3),b'abc')
   with self.assertRaises(ValueError):c.bounded_read(p,2)
if __name__=='__main__':unittest.main(verbosity=2)
