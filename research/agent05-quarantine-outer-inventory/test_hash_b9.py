"""Actual immutable metadata validation and harmless synthetic file only."""
import json,pathlib,tempfile,datetime as dt,unittest
import hash_b9 as b
class Test(unittest.TestCase):
 def test_metadata(self):
  D=pathlib.Path('.');root=D.resolve().parents[1];p=json.loads((D/'HASH-B9-EXPLICIT-EXCLUSIONS-PLAN.json').read_bytes());m=[json.loads((root/x['path']).read_bytes())for x in p['source_filter_metadata_refs']];a=[json.loads((D/x).read_bytes())for x in ('../agent04-early-prefix-proof/E115-EARLY-PREFIX-ACTUAL.json','../agent04-early-prefix-proof/E115-AG07-ACTUAL.json','E122-B8-ACTUAL.json','E122-AG07-ACTUAL.json')];b.validate(p,*m,*a)
  m[1]['known_local_missing_categories']=0
  with self.assertRaises(ValueError):b.validate(p,*m,*a)
 def test_tiny_hash(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy';p.write_bytes(b'abc');r=dict(zip(('dev','inode','mode','bytes','mtime_ns','ctime_ns'),b.h.identity(p.stat())));r.update(path='toy',expected_sha256=b.sha(b'abc'))
   self.assertEqual(b.h.hash_file(p,r,b.utc()+dt.timedelta(seconds=5))[0]['bytes'],3)
   r['expected_sha256']='0'*64
   with self.assertRaises(ValueError):b.h.hash_file(p,r,b.utc()+dt.timedelta(seconds=5))
if __name__=='__main__':unittest.main(verbosity=2)
