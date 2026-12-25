"""Tiny synthetic only; no actual B7 files or hashes."""
import datetime as dt,os,pathlib,tempfile,unittest
import verify_hash_b7 as b
class Tests(unittest.TestCase):
 def test_hash_and_replacement(self):
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);f=root/'fixture';f.write_bytes(b'xyz');s=f.stat();x=dict(path='fixture',bytes=3,mtime_ns=s.st_mtime_ns,expected_sha256=b.sha(b'xyz'));initial=b.stamp(s);hi=b.now()+dt.timedelta(seconds=5)
   self.assertEqual(b.hash_one(root,x,hi,initial)['sha256'],x['expected_sha256'])
   g=root/'new';g.write_bytes(b'abc');os.utime(g,ns=(s.st_atime_ns,s.st_mtime_ns));os.replace(g,f)
   with self.assertRaises(ValueError):b.hash_one(root,x,hi,initial)
   with self.assertRaises(ValueError):b.hash_one(root,x,hi,b.stamp(f.stat()))
 def test_root_lease_typed(self):
  now=b.now();bind={'x':'a'*64};r='a'*64;l='b'*64
  v=dict(schema='AG07_QUARANTINE_HASH_BATCH_TERMINAL_VERIFICATION_LEASE_V1',source_run=b.RUN,batch_id=b.BATCH,coordinator='Ram Dotman',exclusive_verify_lease='DOT-synth',issued_utc=(now-dt.timedelta(seconds=1)).isoformat(),expires_utc=(now+dt.timedelta(seconds=5)).isoformat(),producer_exit=0,no_active_hash_process=True,producer_receipt_sha256=r,producer_root_lease_sha256=l,bindings=bind,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
  b.lease_gate(v,bind,l,r)
  for x in (dict(v,producer_exit=False),dict(v,source_generation_authorized=0),dict(v,no_active_hash_process=False),dict(v,producer_receipt_sha256='0'*64),dict(v,expires_utc=(now-dt.timedelta(seconds=2)).isoformat())):
   with self.assertRaises(ValueError):b.lease_gate(x,bind,l,r)
 def test_duplicates_and_path_escape(self):
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);f=root/'dup';f.write_text('{"a":1,"a":2}')
   with self.assertRaises(ValueError):b.read(f)
   with self.assertRaises(ValueError):b.rel(root,'../dup')
   s=root/'ln';s.symlink_to(f)
   with self.assertRaises(ValueError):b.rel(root,'ln')
 def test_strict_cohort_parser(self):
  x={'raw':[{'file':'worker0.jsonl','sha256':'a'*64}],'games':{'file':'games.jsonl','sha256':'b'*64},'producer_report':{'file':'REPORT.json','sha256':'c'*64},'rows':{'file':'retained.jsonl','sha256':'d'*64}};self.assertEqual(b.parse(b.canon(x)),x)
  for invalid in (b'{"raw":[],"raw":[]}',b'{"raw":',b'{"raw":NaN}'):
   with self.assertRaises(ValueError):b.parse(invalid)
if __name__=='__main__':unittest.main(verbosity=2)
