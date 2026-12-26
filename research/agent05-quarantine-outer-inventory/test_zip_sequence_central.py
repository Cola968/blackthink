"""Synthetic ZIP central directory parser only; no existing archive file access or member decoding."""
import unittest,tempfile,pathlib,zipfile,stat,struct
import zip_sequence_central_preflight as p
class Test(unittest.TestCase):
 def make(self,tmp,items,comment=b''):
  f=pathlib.Path(tmp)/'synthetic.zip'
  with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED)as z:
   for n,b in items:z.writestr(n,b)
   z.comment=comment
  a=f.stat();x=dict(dev=a.st_dev,inode=a.st_ino,mode=a.st_mode,bytes=a.st_size,mtime_ns=a.st_mtime_ns,ctime_ns=a.st_ctime_ns);m=dict(bytes=0,attempted=[],parsed=[],entries=0)
  return f,x,m
 def test_exact_central_only_bytes(self):
  with tempfile.TemporaryDirectory()as tmp:
   f,x,m=self.make(tmp,[('raw/jobs.json',b'x'*100000),('README.txt',b'y')]);r,n,s=p.central_only(f,x,lambda:None,m)
   self.assertEqual(len(r),2);self.assertEqual(m['bytes'],n);self.assertLess(n,f.stat().st_size);self.assertEqual(m['entries'],2);self.assertEqual(m['parsed'],[str(f)])
 def test_comment_block(self):
  with tempfile.TemporaryDirectory()as tmp:
   f,x,m=self.make(tmp,[('raw/jobs.json',b'[]')],b'comment')
   with self.assertRaises(ValueError):p.central_only(f,x,lambda:None,m)
   self.assertEqual(m['bytes'],22);self.assertEqual(m['parsed'],[])
 def test_nested_or_traversal_block(self):
  for name in ('raw/nested.zip','../evil','raw/../evil'):
   with tempfile.TemporaryDirectory()as tmp:
    f,x,m=self.make(tmp,[(name,b'x')])
    with self.assertRaises(ValueError):p.central_only(f,x,lambda:None,m)
 def test_duplicate_block(self):
  with tempfile.TemporaryDirectory()as tmp:
   f,x,m=self.make(tmp,[('raw/jobs.json',b'a'),('RAW/JOBS.JSON',b'b')])
   with self.assertRaises(ValueError):p.central_only(f,x,lambda:None,m)
 def test_control_name_block(self):
  with tempfile.TemporaryDirectory()as tmp:
   f,x,m=self.make(tmp,[('raw/invalid'+chr(1)+'.txt',b'x')])
   with self.assertRaises(ValueError):p.central_only(f,x,lambda:None,m)
 def test_duplicate_local_offsets(self):
  with tempfile.TemporaryDirectory()as tmp:
   f,x,m=self.make(tmp,[('raw/a',b'x'),('raw/b',b'y')]);data=bytearray(f.read_bytes());off=p.EOCD.unpack(data[-22:])[-2]
   first=p.CD.unpack_from(data,off);second=off+p.CD.size+first[10]+first[11]+first[12]
   struct.pack_into('<I',data,second+42,first[-1]);f.write_bytes(data);a=f.stat();x=dict(dev=a.st_dev,inode=a.st_ino,mode=a.st_mode,bytes=a.st_size,mtime_ns=a.st_mtime_ns,ctime_ns=a.st_ctime_ns)
   with self.assertRaises(ValueError):p.central_only(f,x,lambda:None,m)
 def test_full_stat_drift(self):
  with tempfile.TemporaryDirectory()as tmp:
   f,x,m=self.make(tmp,[('raw/jobs.json',b'a')]);x['mtime_ns']-=1
   with self.assertRaises(ValueError):p.central_only(f,x,lambda:None,m)
   self.assertEqual(m['bytes'],0)
 def test_receipt_estimate(self):
  g=dict(status='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING',container_group={'paths':['x']},members=[dict(name='raw/a',size=1)])
  prod,ind=p.estimate([g]);self.assertGreater(prod,0);self.assertEqual(ind,16384)
if __name__=='__main__':unittest.main(verbosity=2)

