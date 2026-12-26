"""Synthetic fixture only; no actual archive reads."""
import pathlib,tempfile,unittest,zipfile,os
import zip_other_central as c
class Test(unittest.TestCase):
 def check(self,entries,method=zipfile.ZIP_DEFLATED):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy.zip'
   with zipfile.ZipFile(p,'w',compression=method)as z:
    for n,b in entries:z.writestr(n,b)
   reads=[];old=os.pread
   def hook(fd,n,off):reads.append((n,off));return old(fd,n,off)
   os.pread=hook
   try:q=c.read_meta(p,c.stamp(p.stat()),lambda:None,[0])
   finally:os.pread=old
   self.assertEqual(len(reads),2);self.assertEqual(reads[0],(22,p.stat().st_size-22));self.assertEqual(reads[1][1]+reads[1][0],reads[0][1]);self.assertEqual(q['central_bytes'],sum(n for n,_ in reads));return q
 def test_stored(self):
  q=self.check([('foo.jsonl',b'abc')],zipfile.ZIP_STORED);self.assertEqual(q['rows'][0]['method'],0);self.assertFalse(q['rows'][0]['issues'])
 def test_nested_directory(self):
  q=self.check([('foo/',b''),('foo/nested.zip',b'xx')]);self.assertIn('DIRECTORY_ENTRY_UNRESOLVED',q['rows'][0]['issues']);self.assertIn('NESTED_CONTAINER_UNRESOLVED',q['rows'][1]['issues'])
 def test_case_duplicate(self):
  q=self.check([('A',b'a'),('a',b'b')]);self.assertIn('DUPLICATE_CASEFOLD_NAME',q['rows'][1]['issues'])
 def test_traversal(self):
  q=self.check([('../a',b'a')]);self.assertIn('UNSAFE_NAME',q['rows'][0]['issues'])
 def test_comment_block(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy.zip'
   with zipfile.ZipFile(p,'w')as z:z.writestr('abc','def');z.comment=b'abc'
   with self.assertRaises(ValueError):c.read_meta(p,c.stamp(p.stat()),lambda:None,[0])
 def test_stat_drift(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy.zip';p.write_bytes(b'a'*22)
   with self.assertRaises(ValueError):c.read_meta(p,(0,)*6,lambda:None,[0])
if __name__=='__main__':unittest.main(verbosity=2)
