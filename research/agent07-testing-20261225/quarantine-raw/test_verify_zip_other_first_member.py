import io,unittest,zipfile
import verify_zip_other_first_member as q
class Tests(unittest.TestCase):
 def fixture(self):
  data={'adaptive.py':b'#synthetic','nnue_probe.cpp':b'//synthetic','README.md':b'not real data'}
  data['SHA256SUMS']=''.join(f'{q.sha(b)}  {n}\n'for n,b in data.items()).encode()
  f=io.BytesIO()
  with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED)as z:
   for n,b in data.items():z.writestr(n,b)
  f.seek(0)
  with zipfile.ZipFile(f)as z:
   rows=[dict(name=x.filename,decoded=x.file_size,compressed=x.compress_size,crc=x.CRC,method=x.compress_type,flags=x.flag_bits,external_attr=x.external_attr,local_header_offset=x.header_offset,issues=[])for x in z.infolist()]
  refs=[dict(name=n,path=n,bytes=len(b),sha256=q.sha(b),proposed_role='synthetic')for n,b in data.items()]
  return f,rows,refs,sum(map(len,data.values()))
 def test_actual_synthetic_stream(self):
  f,m,r,n=self.fixture()
  with zipfile.ZipFile(f)as z:
   out,total=q.stream(z,m,r,lambda:None,n);self.assertEqual(total,n);self.assertEqual(len(out),4)
   r[0]['sha256']='0'*64
   with self.assertRaises(ValueError):q.stream(z,m,r,lambda:None,n)
 def test_checksum(self):
  with self.assertRaises(ValueError):q.sums(b'0'*64+b'  other\n')
  with self.assertRaises(ValueError):q.sums(b'0'*64+b'  adaptive.py\n')
 def test_central_tuple(self):
  f,m,r,n=self.fixture();m[0]['local_header_offset']+=1
  with zipfile.ZipFile(f)as z:
   with self.assertRaises(ValueError):q.stream(z,m,r,lambda:None,n)
if __name__=='__main__':unittest.main()
