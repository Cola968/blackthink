import pathlib,tempfile,unittest,datetime as dt
import verify_hash_b9 as q
class Tests(unittest.TestCase):
 def test_tiny_hash(self):
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);(root/'x').write_bytes(b'tiny')
   ref=dict(path='x',bytes=4,sha256=q.sha(b'tiny'));seen={}
   q.v.read_hash(root,ref,q.v.now()+dt.timedelta(seconds=5),seen);self.assertEqual(len(seen),1)
   with self.assertRaises(ValueError):q.v.read_hash(root,dict(ref,sha256='0'*64),q.v.now()+dt.timedelta(seconds=5),{})
 def test_metadata_only(self):
  d=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory');early=d.parent/'agent04-early-prefix-proof'
  load=lambda p:q.v.decode(p.read_bytes())
  plan=load(d/'HASH-B9-EXPLICIT-EXCLUSIONS-PLAN.json');docs=[load(pathlib.Path(x['path']))for x in plan['source_filter_metadata_refs']]
  args=[*docs,load(early/'E115-EARLY-PREFIX-ACTUAL.json'),load(early/'E115-AG07-ACTUAL.json'),load(d/'E122-B8-ACTUAL.json'),load(d/'E122-AG07-ACTUAL.json'),load(d/'OUTER-B1-B5-INTEGRATED-LEDGER.json'),load(d/'OUTER-ADDITIVE-MANDATORY-LEDGER.json')]
  self.assertEqual(q.validate(plan,*args)['bytes'],14132)
  with self.assertRaises(ValueError):q.validate(dict(plan,file_count=2),*args)
  args[1]=dict(args[1],known_local_missing_categories=0)
  with self.assertRaises(ValueError):q.validate(plan,*args)
if __name__=='__main__':unittest.main()
