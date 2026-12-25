"""Tiny synthetic only; no actual B7 files or hashes."""
import datetime as dt,os,pathlib,tempfile,unittest,contextlib,io
from unittest.mock import patch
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
 def fixture(self,root,scenario):
  # Full 37-file metadata, actual synthetic bytes and lease/producer/receipt closure.
  # Stub only accumulated prior receipt loading; return real dict with known identity refs.
  known={};refs=[];metadata_bytes=0;rows=[]
  def put(name,data):
   f=root/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data);return dict(path=name,sha256=b.sha(data),bytes=len(data))
  for i in range(37):
   d=f'synth/cohort-{i:02}';name=d+'/retained.jsonl';data=(f'fixture {i}\n').encode();target=put(name,data)
   original=put(f'synth/original-{i:02}',data);known[original['path']]=original
   docs=[]
   for n in ('worker0.jsonl','games.jsonl','REPORT.json'):
    z=put(d+'/'+n,(n+str(i)).encode());known[z['path']]=z;docs.append(dict(file=n,sha256=z['sha256']))
   m=dict(raw=[docs[0]],games=docs[1],producer_report=docs[2],rows=dict(file='retained.jsonl',sha256=target['sha256']))
   if scenario=='missing_direct'and i==0:m['rows']=dict(file='missing.jsonl',sha256=target['sha256'])
   md=put(d+'/cohort.json',b.canon(m));known[md['path']]=md;metadata_bytes+=md['bytes'];st=(root/name).stat()
   refs.append(dict(path=name,expected_sha256=target['sha256'],bytes=st.st_size,dev=st.st_dev,inode=st.st_ino,mode=st.st_mode,mtime_ns=st.st_mtime_ns,ctime_ns=st.st_ctime_ns,cohort_metadata_refs=[md],original_verified_expected_alias=dict(original,relation='PREFIX_SOURCE_ARTIFACT')if i<36 else None,proposed_role='PREFIX_PROOF_REQUIRED'if i<36 else'SUPPORT_METADATA'))
   rows.append(dict(path=name,sha256=target['sha256'],bytes=target['bytes'],matched_previous_pin=True))
  if scenario=='overlap':known[refs[0]['path']]={k:rows[0][k]for k in ('path','sha256','bytes')}
  if scenario=='bad_alias':refs[0]['original_verified_expected_alias']['sha256']='0'*64
  if scenario=='bad_hash':
   # Update planned stat after same-size replacement, retain expected content hash: actual digest gate must fail.
   f=root/refs[0]['path'];f.write_bytes(b'changed!!\n');st=f.stat();refs[0].update(bytes=st.st_size,mtime_ns=st.st_mtime_ns,ctime_ns=st.st_ctime_ns)
   known[refs[0]['original_verified_expected_alias']['path']]['bytes']=st.st_size;refs[0]['original_verified_expected_alias']['bytes']=st.st_size
  size=sum(x['bytes']for x in refs);names=[x['path']for x in refs];psha_paths=b.sha(b.canon(names));pl=dict(schema='AG05_QUARANTINE_HASH_BATCH_PLAN_V1',source_run=b.RUN,batch_id=b.BATCH,b1_b5_integrated_ledger_sha256=b.INTEGRATED_SHA,b1_b5_files_sha256=b.INTEGRATED_FILES_SHA,b4_role_97_draft_sha256=b.B4_ROLE_SHA,b6_plan_sha256=b.B6_PLAN_SHA,ordered_path_list_sha256=psha_paths,files=refs)
  plan=root/'plan.json';plan.write_bytes(b.canon(pl));runner=root/'runner.py';runner.write_bytes(b'# synthetic runner only\n');ps=b.sha(plan.read_bytes());rs=b.sha(runner.read_bytes());bind=dict(hash_batch_plan_sha256=ps,hash_runner_sha256=rs,b1_b5_integrated_ledger_sha256=b.INTEGRATED_SHA,b1_b5_files_sha256=b.INTEGRATED_FILES_SHA,b4_role_97_draft_sha256=b.B4_ROLE_SHA,b6_plan_sha256=b.B6_PLAN_SHA,b6_producer_receipt_sha256=b.B6_PROD_SHA,b6_independent_receipt_sha256=b.B6_IND_SHA)
  now=b.now();lo=(now-dt.timedelta(seconds=1)).isoformat();hi=(now+dt.timedelta(seconds=15)).isoformat();prod=dict(schema='AG05_QUARANTINE_ROOT_HASH_ONLY_LEASE_V1',source_run=b.RUN,batch_id=b.BATCH,coordinator='Ram Dotman',lease_id='DOT-synth-prod',issued_utc=lo,expires_utc=hi,bindings=bind,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,maximum_receipt_bytes=2**20,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0);plf=root/'producer-lease.json';plf.write_bytes(b.canon(prod));receipt=dict(schema='AG05_QUARANTINE_HASH_BATCH_RECEIPT_V1',source_run=b.RUN,batch_id=b.BATCH,status='HASH_ONLY_REVIEW_PENDING',bindings=bind,root_lease_sha256=b.sha(plf.read_bytes()),file_count=37,actual_bytes_hashed=size,actual_previous_pins_matched=37,new_actual_hashes=0,files=rows,files_sha256=b.sha(b.canon(rows)),started_utc=lo,ended_utc=now.isoformat(),wall_s=.001,cpu_s=.001,raw_workers_hashed=False,archive_members_decompressed=False,all_prior_coverage_complete=False,actual_retained_copy_digest_equality=True,no_alias_dedupe_authorized=True,actual_legal_paths_replayed=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)
  if scenario=='false_dedupe_flag':receipt['no_alias_dedupe_authorized']=False
  if scenario=='false_identity_flag':receipt['actual_retained_copy_digest_equality']=False
  if scenario=='wrong_producer_row':receipt['files'][0]['sha256']='1'*64;receipt['files_sha256']=b.sha(b.canon(receipt['files']))
  pf=root/'producer-receipt.json';pf.write_bytes(b.canon(receipt));co=dict(schema='AG07_QUARANTINE_HASH_BATCH_TERMINAL_VERIFICATION_LEASE_V1',source_run=b.RUN,batch_id=b.BATCH,coordinator='Ram Dotman',exclusive_verify_lease='DOT-synth-independent',issued_utc=lo,expires_utc=hi,producer_exit=0,no_active_hash_process=True,producer_receipt_sha256=b.sha(pf.read_bytes()),producer_root_lease_sha256=b.sha(plf.read_bytes()),bindings=bind,exclusive_hash_only=True,no_other_heavy_jobs=True,maximum_cpu_threads=1,actual_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0);vf=root/'verify-lease.json';vf.write_bytes(b.canon(co));out=root/'out.json'
  if scenario=='stat_drift':(root/refs[0]['path']).write_bytes(b'drift')
  with patch.multiple(b,PLAN_SHA=ps,RUNNER_SHA=rs,PATHS_SHA=psha_paths,EXPECTED_BYTES=size,EXPECTED_METADATA_BYTES=metadata_bytes,prior_scope=lambda _: (known,set(names))),contextlib.redirect_stdout(io.StringIO()):b.actual(root,plan,runner,plf,pf,vf,out)
  proof=b.parse(out.read_bytes());return proof['file_count'],proof['actual_bytes_hashed'],proof['independent_exact_file_digest_equality'],size
 def test_full_scope_end_to_end_and_negatives(self):
  with tempfile.TemporaryDirectory()as d:
   n,bts,equal,expected=self.fixture(pathlib.Path(d), 'ok');self.assertEqual((n,bts,equal),(37,expected,True))
  for s in ('overlap','missing_direct','bad_alias','stat_drift','bad_hash','false_dedupe_flag','false_identity_flag','wrong_producer_row'):
   with self.subTest(scenario=s),tempfile.TemporaryDirectory()as d:
    with self.assertRaises(ValueError):self.fixture(pathlib.Path(d),s)
    self.assertFalse((pathlib.Path(d)/'out.json').exists())
if __name__=='__main__':unittest.main(verbosity=2)
