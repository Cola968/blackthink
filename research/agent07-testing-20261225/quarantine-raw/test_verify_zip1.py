import copy,datetime as dt,io,zipfile,unittest,hashlib
import verify_zip1 as v
class Test(unittest.TestCase):
 def build(self,bad_manifest=False):
  # Non-sensitive fabricated payloads; compressed to memory only.
  names=['raw/x'+str(i) for i in range(12)]+['produce.py','driver.cpp','README.txt','raw/x12']
  contents={n:b'' for n in names}
  contents[names[0]]=b'a'*3000000
  # Manifest output exact total fixed 5,600,395; hex digest length constant.
  manifest=lambda: v.canon({n:v.digest(b) for n,b in contents.items()})
  contents[names[1]]=b'b'*(5600395-3000000-len(manifest()))
  m=manifest()
  if bad_manifest:m=m.replace(b'a',b'c',1)
  contents['MANIFEST-SHA256.json']=m
  out=io.BytesIO()
  with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
   for n,b in contents.items():z.writestr(n,b)
  out.seek(0)
  with zipfile.ZipFile(out) as z:
   rows=[dict(name=x.filename,size=x.file_size,compressed=x.compress_size,crc=x.CRC,method=x.compress_type,flag_bits=x.flag_bits,external_attr=x.external_attr,create_system=x.create_system,is_dir=x.is_dir())for x in z.infolist()]
  plan={'central_metadata_sha256':v.digest(v.canon(rows)),'members':[]}
  for x in rows:
   n=x['name'];r=dict(x)
   r['proposed_role']='TYPED_MEMBER_MANIFEST_PENDING_PARSE' if n=='MANIFEST-SHA256.json' else 'EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH'
   r['expected_sha256']=v.digest(contents[n]);plan['members'].append(r)
  return out,plan
 def test_positive_and_bad_alias(self):
  q,p=self.build()
  with zipfile.ZipFile(q) as z:
   rows=v.stream(z,p,v.now()+dt.timedelta(seconds=15));self.assertEqual(len(rows),17)
   p['members'][0]['expected_sha256']='0'*64
   with self.assertRaises(ValueError):v.stream(z,p,v.now()+dt.timedelta(seconds=15))
 def test_manifest(self):
  q,p=self.build(True)
  with zipfile.ZipFile(q) as z:
   with self.assertRaises(ValueError):v.stream(z,p,v.now()+dt.timedelta(seconds=15))
 def test_central_and_expiry(self):
  q,p=self.build()
  with zipfile.ZipFile(q) as z:
   with self.assertRaises(ValueError):v.stream(z,p,v.now()-dt.timedelta(seconds=1))
   p['central_metadata_sha256']='0'*64
   with self.assertRaises(ValueError):v.stream(z,p,v.now()+dt.timedelta(seconds=15))
 def test_duplicate_json(self):
  with self.assertRaises(ValueError):v.decode(b'{"x":1,"x":2}')
if __name__=='__main__':unittest.main()
