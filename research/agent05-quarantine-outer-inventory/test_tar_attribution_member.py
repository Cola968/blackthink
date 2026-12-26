"""Small synthetic gzip/ustar streams only; no actual archive listing."""
import gzip,io,tarfile,unittest
import tar_attribution_member as m
def fixture(entries,extra=None):
 out=io.BytesIO()
 with tarfile.open(fileobj=out,mode='w',format=tarfile.USTAR_FORMAT)as t:
  for name,data in entries:
   h=tarfile.TarInfo(name);h.size=len(data);t.addfile(h,io.BytesIO(data))
  if extra:
   h=tarfile.TarInfo(extra);h.type=tarfile.SYMTYPE;h.linkname='target';t.addfile(h)
 return gzip.compress(out.getvalue(),mtime=0)
class Test(unittest.TestCase):
 def run_toy(self,entries,expected,extra=None):
  raw=fixture(entries,extra);refs=[dict(name=n,bytes=len(b),expected_sha256=m.sha(b),role='TOY_ROLE')for n,b in expected]
  return m.stream_tar(io.BytesIO(raw),refs,lambda:None)
 def test_exact(self):
  r,missing,payload,decoded=self.run_toy([('a',b'abc'),('./b',b'def')],[('a',b'abc'),('b',b'def')]);self.assertEqual(missing,[]);self.assertEqual(payload,6);self.assertTrue(all(not x['issues']for x in r))
 def test_unknown_nested(self):
  r,missing,_,_=self.run_toy([('a',b'abc'),('other.zip',b'x')],[('a',b'abc')]);self.assertIn('NESTED_CONTAINER_UNRESOLVED',r[1]['issues'])
 def test_duplicate(self):
  r,_,_,_=self.run_toy([('a',b'abc'),('a',b'abc')],[('a',b'abc')]);self.assertIn('DUPLICATE_MEMBER_NAME',r[1]['issues'])
 def test_nonregular(self):
  r,_,_,_=self.run_toy([('a',b'abc')],[('a',b'abc')],extra='link');self.assertIn('NONREGULAR_OR_EXTENSION_ENTRY_UNRESOLVED',r[1]['issues'])
 def test_digest_mismatch(self):
  r,missing,_,_=self.run_toy([('a',b'abc')],[('a',b'xyz')]);self.assertEqual(missing,['a']);self.assertIn('EXPECTED_LOCAL_SHA_OR_SIZE_MISMATCH',r[0]['issues'])
 def test_concat_gzip(self):
  raw=fixture([('a',b'abc')])+gzip.compress(b'x')
  with self.assertRaises(ValueError):m.stream_tar(io.BytesIO(raw),[],lambda:None)
 def test_truncated(self):
  with self.assertRaises((ValueError,m.zlib.error)):m.stream_tar(io.BytesIO(fixture([('a',b'abc')])[:-5]),[],lambda:None)
 def test_decoded_cap(self):
  with self.assertRaises(ValueError):m.GzipBounded(io.BytesIO(gzip.compress(b'x'*1000)),100,lambda:None).read(512)
if __name__=='__main__':unittest.main(verbosity=2)
