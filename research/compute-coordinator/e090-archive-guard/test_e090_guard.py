import hashlib,json,os,tempfile,unittest
from pathlib import Path
from verify_e090_guard import verify_originals

class TestOriginals(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.root=Path(self.tmp.name).resolve(); self.a=self.root/'archive'; self.b=self.root/'download'
  self.a.write_bytes(b'archive'); self.b.write_bytes(b'archive'); self.f=self.root/'one'; self.f.write_bytes(b'abc'); self.g=self.root/'two';self.g.write_bytes(b'def')
  self.m={ 'one':{'source':'one','size':3,'sha256':hashlib.sha256(b'abc').hexdigest()},'two':{'source':'two','size':3,'sha256':hashlib.sha256(b'def').hexdigest()}}
 def check(self):return verify_originals(self.root,self.a,self.b,self.m)
 def test_valid(self):self.assertEqual(self.check(),2)
 def test_reject_modified(self):self.f.write_bytes(b'abx');self.assertRaises(ValueError,self.check)
 def test_reject_symlink(self):self.f.unlink();self.f.symlink_to(self.g);self.assertRaises(ValueError,self.check)
 def test_reject_duplicate_alias(self):self.g.unlink();os.link(self.f,self.g);self.m['two']['sha256']=self.m['one']['sha256'];self.assertRaises(ValueError,self.check)
 def test_reject_archive_alias(self):self.f.unlink();os.link(self.a,self.f);self.m['one'].update(size=7,sha256=hashlib.sha256(b'archive').hexdigest());self.assertRaises(ValueError,self.check)
 def test_reject_noncanonical_source(self):self.m['one']['source']='../one';self.assertRaises(ValueError,self.check)
 def test_reject_missing(self):self.g.unlink();self.assertRaises(ValueError,self.check)
 def test_reject_same_download(self):self.b.unlink();os.link(self.a,self.b);self.assertRaises(ValueError,self.check)
if __name__=='__main__':unittest.main()
