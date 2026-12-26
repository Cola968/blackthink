"""Only tiny synthetic fixture, no real member reads."""
import pathlib,tempfile,unittest,zipfile
import zip_other_first_member as m
class Test(unittest.TestCase):
 def make(self,invalid=False):
  data={'adaptive.py':b'a'*8092,'nnue_probe.cpp':b'b'*1225,'README.md':b'c'*4648};sums=''.join(m.sha(b)+'  '+n+'\n'for n,b in data.items()).encode()
  if invalid:sums=b'0'*64+sums[64:]
  data['SHA256SUMS']=sums
  self.assertEqual(len(sums),235)
  return data
 def test_checksum(self):
  d=self.make();self.assertEqual(m.parse_sums(d['SHA256SUMS']),{n:m.sha(b)for n,b in d.items()if n!='SHA256SUMS'})
 def test_duplicate_checksum(self):
  d=self.make()
  with self.assertRaises(ValueError):m.parse_sums(d['SHA256SUMS']+d['SHA256SUMS'])
 def run_fixture(self,bad=False,refbad=False):
  data=self.make(bad)
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy.zip'
   with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED)as z:
    for n,b in data.items():z.writestr(n,b)
   c=m.helper();meta=c.read_meta(p,c.stamp(p.stat()),lambda:None,[0]);refs=[dict(name=n,bytes=len(b),sha256=m.sha(b),proposed_role='TEST')for n,b in data.items()]
   if refbad:refs[0]['sha256']='0'*64
   with zipfile.ZipFile(p)as z:return m.stream(z,meta['rows'],refs,lambda:None)
 def test_exact(self):self.assertEqual(self.run_fixture()[1],14200)
 def test_bad_manifest(self):
  with self.assertRaises(ValueError):self.run_fixture(bad=True)
 def test_bad_alias(self):
  with self.assertRaises(ValueError):self.run_fixture(refbad=True)
if __name__=='__main__':unittest.main(verbosity=2)
