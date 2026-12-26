import pathlib,tempfile,unittest,datetime as dt
import verify_hash_b8 as q
class Tests(unittest.TestCase):
 def test_readme(self):
  f={'path':'synthetic.jsonl','expected_sha256':'a'*64};b=('synthetic.jsonl SHA '+'a'*64).encode();r={'bytes':len(b),'sha256':q.sha(b)}
  q.check_readme(b,f,r)
  for x in (dict(f,expected_sha256='0'*64),dict(f,path='other')):
   with self.assertRaises(ValueError):q.check_readme(b,x,r)
 def test_tiny_hash(self):
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);(root/'x').write_bytes(b'tiny')
   ref=dict(path='x',bytes=4,sha256=q.sha(b'tiny'));seen={}
   q.v.read_hash(root,ref,q.v.now()+dt.timedelta(seconds=5),seen);self.assertEqual(len(seen),1)
   with self.assertRaises(ValueError):q.v.read_hash(root,dict(ref,sha256='0'*64),q.v.now()+dt.timedelta(seconds=5),{})
 def test_prior_metadata_scope(self):
  # Exact already independently verified control metadata only, never opens new B8 input.
  d=pathlib.Path('day25-expansion/agent05-quarantine-outer-inventory')
  names=('HASH-B8-EXPLICIT-README-PLAN.json','ZIP-OTHER-FIRST-TYPED-MEMBER-PLAN.json','E121-FIRST-MEMBER-ACTUAL.json','E121-AG07-ACTUAL.json','OUTER-B1-B5-INTEGRATED-LEDGER.json','OUTER-ADDITIVE-MANDATORY-LEDGER.json')
  docs=[q.v.decode((d/n).read_bytes())for n in names];f,r=q.ref_check(*docs);self.assertEqual(f['bytes'],6930416)
  docs[0]=dict(docs[0],file_count=2)
  with self.assertRaises(ValueError):q.ref_check(*docs)
if __name__=='__main__':unittest.main()
