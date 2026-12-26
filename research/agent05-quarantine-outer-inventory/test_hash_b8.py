"""Static actual prior metadata controls + harmless synthetic raw byte helper."""
import json,pathlib,tempfile,unittest,datetime as dt
import hash_b8 as b
class Test(unittest.TestCase):
 def test_actual_metadata_only(self):
  names=('HASH-B8-EXPLICIT-README-PLAN.json','ZIP-OTHER-FIRST-TYPED-MEMBER-PLAN.json','E121-FIRST-MEMBER-ACTUAL.json','E121-AG07-ACTUAL.json','OUTER-B1-B5-INTEGRATED-LEDGER.json','OUTER-ADDITIVE-MANDATORY-LEDGER.json')
  docs=[json.loads(pathlib.Path(n).read_bytes())for n in names];f,r=b.validate(*docs);p=pathlib.Path('.').resolve().parents[1]/r['path'];b.check_readme(p.read_bytes(),f,r)
  docs[3]['external_direct_reference_content_hashed']=True
  with self.assertRaises(ValueError):b.validate(*docs)
 def test_tiny_hash(self):
  h=b.helper()
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy';p.write_bytes(b'abc');r=dict(zip(('dev','inode','mode','bytes','mtime_ns','ctime_ns'),h.identity(p.stat())));r.update(path='toy',expected_sha256=b.sha(b'abc'))
   row,_=h.hash_file(p,r,b.utc()+dt.timedelta(seconds=5));self.assertEqual(row['bytes'],3)
   r['expected_sha256']='0'*64
   with self.assertRaises(ValueError):h.hash_file(p,r,b.utc()+dt.timedelta(seconds=5))
 def test_readme_bad(self):
  r=dict(bytes=3,sha256=b.sha(b'abc'))
  with self.assertRaises(ValueError):b.check_readme(b'abc',dict(path='a',expected_sha256='0'*64),r)
if __name__=='__main__':unittest.main(verbosity=2)
