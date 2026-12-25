"""Synthetic in-memory ZIP fixtures only; no actual archive or game data."""
import unittest,zipfile,io,datetime as dt
import zip_batch2_member_proof as b
h=b.helper()
class Test(unittest.TestCase):
 def fixture(self, members=None,manifest=None):
  data=members or {'raw/jobs.json':b'[]','raw/worker0.stderr':b'','README.txt':b'fixture metadata'}
  man=manifest if manifest is not None else {k:b.sha(v)for k,v in data.items()}
  content={**data,'MANIFEST-SHA256.json':b.canon(man)}
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED)as z:
   for k,v in content.items():z.writestr(k,v)
  z=zipfile.ZipFile(io.BytesIO(buf.getvalue()))
  mm=[h.meta(x)for x in z.infolist()]
  rows=[]
  for x in mm:
   r=dict(x);n=x['name']
   if n=='MANIFEST-SHA256.json':r.update(proposed_role='TYPED_MEMBER_MANIFEST_PENDING_PARSE',expected_sha256=None)
   elif n.endswith('.stderr'):r.update(proposed_role='EMPTY_TELEMETRY_SUPPORT',expected_sha256=b.sha(b''))
   elif n=='README.txt':r.update(proposed_role='STATIC_NONPATH_METADATA_PENDING_INDEPENDENT_ROLE_REVIEW',expected_sha256=b.sha(data[n]))
   else:r.update(proposed_role='EXACT_LOCAL_BYTE_ALIAS_PENDING_MEMBER_HASH',expected_sha256=b.sha(data[n]))
   rows.append(r)
  group=dict(member_count=len(rows),central_metadata_sha256=b.sha(b.canon(mm)),declared_uncompressed_bytes=sum(x['size']for x in mm),member_size_cap=4096,decoded_group_cap=8192,members=rows)
  return z,group
 def run_fixture(self,z,g,budget=8192):
  with z:return b.stream_members(z,g,h,b.utc()+dt.timedelta(seconds=5),[0,budget])
 def test_exact_members(self):
  z,g=self.fixture();r,u,n=self.run_fixture(z,g);self.assertEqual(len(r),4);self.assertEqual(u,[]);self.assertEqual(n,g['declared_uncompressed_bytes'])
 def test_sha_mismatch_is_explicit_block(self):
  z,g=self.fixture();g['members'][0]['expected_sha256']='0'*64;r,u,n=self.run_fixture(z,g);self.assertEqual(len(u),1);self.assertEqual(r[0]['role'],'UNRESOLVED')
 def test_manifest_mismatch_is_block(self):
  z,g=self.fixture(manifest={});r,u,n=self.run_fixture(z,g);self.assertEqual(len(u),1);self.assertEqual(r[-1]['role'],'UNRESOLVED')
 def test_aggregate_cap(self):
  z,g=self.fixture()
  with self.assertRaises(ValueError):self.run_fixture(z,g,budget=1)
 def test_unsafe_nested(self):
  z,g=self.fixture(members={'raw/nested.zip':b'not executed'})
  with self.assertRaises(ValueError):self.run_fixture(z,g)
 def test_central_drift(self):
  z,g=self.fixture();g['central_metadata_sha256']='0'*64
  with self.assertRaises(ValueError):self.run_fixture(z,g)
if __name__=='__main__':unittest.main(verbosity=2)

