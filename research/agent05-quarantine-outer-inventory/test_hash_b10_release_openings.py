"""Actual immutable source metadata and harmless synthetic file only."""
import hashlib,json,pathlib,tempfile,unittest
import hash_b10_release_openings as m
class T(unittest.TestCase):
 def test_source_metadata(self):
  D=pathlib.Path('.');root=D.resolve().parents[1];p=json.loads((D/'HASH-B10-RELEASE-CHECK-OPENINGS-PLAN.json').read_bytes());r=json.loads((root/p['source_report_ref']['path']).read_bytes());s=(root/p['source_filter_code_ref']['path']).read_bytes();m.validate_source(p,r,s)
  r['remaining']=385
  with self.assertRaises(ValueError):m.validate_source(p,r,s)
 def test_sha256_and_git_blob(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy';p.write_bytes(b'abc');r=dict(zip(('dev','inode','mode','bytes','mtime_ns','ctime_ns'),m.h.identity(p.stat())));r.update(path='toy',expected_sha256=m.sha(b'abc'),expected_git_blob_sha1=hashlib.sha1(b'blob 3\0abc').hexdigest(),proposed_role='TEST')
   q,_=m.hash_file(p,r,lambda:None);self.assertEqual(q['sha256'],m.sha(b'abc'));self.assertTrue(q['expected_git_blob_matched'])
   r['expected_git_blob_sha1']='0'*40
   with self.assertRaises(ValueError):m.hash_file(p,r,lambda:None)
 def test_wrong_sha256(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy';p.write_bytes(b'a');r=dict(zip(('dev','inode','mode','bytes','mtime_ns','ctime_ns'),m.h.identity(p.stat())));r.update(path='toy',expected_sha256='0'*64,expected_git_blob_sha1=None,proposed_role='TEST')
   with self.assertRaises(ValueError):m.hash_file(p,r,lambda:None)
if __name__=='__main__':unittest.main(verbosity=2)
