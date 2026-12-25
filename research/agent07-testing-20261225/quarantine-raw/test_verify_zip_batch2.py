import copy,datetime as dt,io,zipfile,unittest
import verify_zip_batch2 as b
import verify_zip1 as v
class Test(unittest.TestCase):
 def fixture(self,i=0,bad=False):
  data={'raw/game':bytes([i])*100,'raw/stderr':b'','produce.py':b'# synthetic'}
  manifest=v.canon({n:v.digest(x)for n,x in data.items()})
  data['MANIFEST-SHA256.json']=manifest if not bad else manifest.replace(b'raw/game',b'raw/fake')
  f=io.BytesIO()
  with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as z:
   for n,x in data.items():z.writestr(n,x)
  f.seek(0)
  with zipfile.ZipFile(f)as z:
   mm=[dict(name=x.filename,size=x.file_size,compressed=x.compress_size,crc=x.CRC,method=x.compress_type,flag_bits=x.flag_bits,external_attr=x.external_attr,create_system=x.create_system,is_dir=x.is_dir())for x in z.infolist()]
  g=dict(member_count=4,central_metadata_sha256=v.digest(v.canon(mm)),declared_uncompressed_bytes=sum(x['size']for x in mm),members=[])
  for x in mm:
   r=dict(x);n=x['name'];r['proposed_role']={'raw/game':'EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH','raw/stderr':'EMPTY_TELEMETRY_SUPPORT','produce.py':'STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW','MANIFEST-SHA256.json':'TYPED_MEMBER_MANIFEST_PENDING_PARSE'}[n];r['expected_sha256']=v.digest(data[n]);g['members'].append(r)
  return f,g
 def test_eight_groups(self):
  budget=[0];s=0
  for i in range(8):
   f,g=self.fixture(i)
   with zipfile.ZipFile(f)as z:r,n=b.stream(z,g,v.now()+dt.timedelta(seconds=10),budget);self.assertEqual(len(r),4);s+=n
  self.assertEqual(budget[0],s)
 def test_mismatch_and_caps(self):
  f,g=self.fixture()
  with zipfile.ZipFile(f)as z:
   with self.assertRaises(ValueError):b.stream(z,g,v.now()+dt.timedelta(seconds=10),[128*2**20])
   with self.assertRaises(ValueError):b.stream(z,g,v.now()-dt.timedelta(seconds=1),[0])
   g['members'][0]['expected_sha256']='0'*64
   with self.assertRaises(ValueError):b.stream(z,g,v.now()+dt.timedelta(seconds=10),[0])
 def test_manifest(self):
  f,g=self.fixture(bad=True)
  with zipfile.ZipFile(f)as z:
   with self.assertRaises(ValueError):b.stream(z,g,v.now()+dt.timedelta(seconds=10),[0])
 def test_central(self):
  f,g=self.fixture();g['central_metadata_sha256']='0'*64
  with zipfile.ZipFile(f)as z:
   with self.assertRaises(ValueError):b.stream(z,g,v.now()+dt.timedelta(seconds=10),[0])
if __name__=='__main__':unittest.main()
