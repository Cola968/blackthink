import os,pathlib,tempfile,unittest,zipfile
import verify_zip_sequence_central as v
class Test(unittest.TestCase):
 def make(self,p,name='raw/a'):
  with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED)as z:z.writestr(name,b'tiny synthetic payload')
  st=p.stat();return dict(zip(('dev','inode','mode','bytes','mtime_ns','ctime_ns'),v.stamp(st)))
 def test_exact_pread(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'x.zip';x=self.make(p)
   calls=[];orig=os.pread
   from unittest.mock import patch
   def read(fd,n,o):calls.append((n,o));return orig(fd,n,o)
   with patch.object(v.os,'pread',side_effect=read):r,n,_=v.central(p,x,lambda:None)
   self.assertEqual(len(r),1);self.assertEqual(r[0]['name'],'raw/a');self.assertEqual(len(calls),2);self.assertEqual(calls[0],(22,p.stat().st_size-22));self.assertEqual(sum(z[0]for z in calls),n)
 def test_unsafe_and_drift(self):
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'x.zip';x=self.make(p,'../escape')
   with self.assertRaises(ValueError):v.central(p,x,lambda:None)
   x=dict(x,bytes=x['bytes']+1)
   with self.assertRaises(ValueError):v.central(p,x,lambda:None)
 def test_control(self):
  self.assertFalse(v.safe('raw/a\x00b'));self.assertFalse(v.safe('raw/a\nb'));self.assertFalse(v.safe('raw/file.zip'))
 def test_duplicate(self):
  with self.assertRaises(ValueError):v.parse(b'{"x":1,"x":2}')
if __name__=='__main__':unittest.main()
