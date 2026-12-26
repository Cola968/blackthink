"""Synthetic fixture only; no actual parity data/archive read."""
import json,pathlib,tempfile,unittest,zipfile
import zip_other_parity_member as m
class Test(unittest.TestCase):
 def run_toy(self,bad_manifest=False,bad_ref=False,bad_report=False):
  c=m.helper().helper();data={'raw.jsonl':b'toy\n','source.py':b'# harmless toy\n','REPORT.json':b'{"count":3}'}
  man={n:m.sha(b)for n,b in data.items()}
  if bad_manifest:man['raw.jsonl']='0'*64
  data['MANIFEST-SHA256.json']=json.dumps(man).encode()
  refs=[]
  for n,b in data.items():
   r={'raw.jsonl':'EXACT_PRIOR_BYTE_ALIAS_PENDING_MEMBER_HASH','source.py':'LOCAL_SOURCE_CODE_BYTE_ALIAS_ONLY_PENDING','REPORT.json':'LOCAL_TYPED_REPORT_BYTE_ALIAS_PENDING','MANIFEST-SHA256.json':'TYPED_EXACT_MEMBER_DIGEST_MANIFEST_PENDING'}[n]
   refs.append(dict(name=n,bytes=len(b),proposed_role=r,expected_ref=None if n=='MANIFEST-SHA256.json'else dict(path=n,sha256=m.sha(b),bytes=len(b),prior_role=None)))
  if bad_ref:refs[0]['expected_ref']['sha256']='0'*64
  with tempfile.TemporaryDirectory()as d:
   p=pathlib.Path(d)/'toy.zip'
   with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED)as z:
    for n,b in data.items():z.writestr(n,b)
   central=c.read_meta(p,c.stamp(p.stat()),lambda:None,[0])
   with zipfile.ZipFile(p)as z:return m.stream(z,central['rows'],refs,'REPORT.json',{'count':4 if bad_report else 3},sum(len(b)for b in data.values()),c,lambda:None)
 def test_exact(self):self.assertEqual(len(self.run_toy()[0]),4)
 def test_manifest(self):
  with self.assertRaises(ValueError):self.run_toy(bad_manifest=True)
 def test_alias(self):
  with self.assertRaises(ValueError):self.run_toy(bad_ref=True)
 def test_report(self):
  with self.assertRaises(ValueError):self.run_toy(bad_report=True)
if __name__=='__main__':unittest.main(verbosity=2)
