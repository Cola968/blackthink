import os,pathlib,tempfile,unittest,zipfile
from unittest.mock import patch
import verify_zip_other_central as v
class Test(unittest.TestCase):
 def make(self,p,names):
  with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED)as z:
   for n in names:z.writestr(n,b'tiny synthetic')
  return v.c.stamp(p.stat())
 def test_two_reads_and_unknown(self):
  with tempfile.TemporaryDirectory()as d:
   f=pathlib.Path(d)/'toy.zip';s=self.make(f,['raw/a','nested.zip'])
   calls=[];orig=os.pread
   def hook(fd,n,o):calls.append((n,o));return orig(fd,n,o)
   meter=[0]
   with patch.object(v.os,'pread',side_effect=hook):r=v.read_meta(f,s,lambda:None,meter)
   self.assertEqual(len(calls),2);self.assertEqual(meter[0],sum(x[0]for x in calls));self.assertEqual(r['rows'][0]['issues'],[]);self.assertEqual(r['rows'][1]['issues'],['NESTED_CONTAINER_UNRESOLVED']);self.assertTrue(all(x['role']=='UNRESOLVED_MEMBER_PAYLOAD_AND_SEMANTIC_PROOF_REQUIRED'for x in r['rows']))
 def test_directory_and_traversal(self):
  with tempfile.TemporaryDirectory()as d:
   f=pathlib.Path(d)/'toy.zip';s=self.make(f,['../unsafe','dir/'])
   r=v.read_meta(f,s,lambda:None,[0]);self.assertIn('UNSAFE_NAME',r['rows'][0]['issues']);self.assertIn('DIRECTORY_ENTRY_UNRESOLVED',r['rows'][1]['issues'])
 def test_unsupported_and_cap(self):
  with tempfile.TemporaryDirectory()as d:
   f=pathlib.Path(d)/'toy.zip';s=self.make(f,['x'])
   with self.assertRaises(ValueError):v.read_meta(f,s,lambda:None,[16*2**20])
   with f.open('ab')as z:z.write(b'bad')
   with self.assertRaises(ValueError):v.read_meta(f,v.c.stamp(f.stat()),lambda:None,[0])
 def test_casefold_duplicate(self):
  with tempfile.TemporaryDirectory()as d:
   f=pathlib.Path(d)/'toy.zip';s=self.make(f,['A','a'])
   r=v.read_meta(f,s,lambda:None,[0]);self.assertIn('DUPLICATE_CASEFOLD_NAME',r['rows'][1]['issues'])
if __name__=='__main__':unittest.main()
