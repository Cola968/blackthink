import pathlib,tempfile,unittest,copy,datetime as dt
import verify_zip_generic_batch as q
class Tests(unittest.TestCase):
 def setUp(self):
  self.b={'batch_index':3,'group_count':1,'actual_declared_decoded_bytes':3,'producer_receipt_upper_bytes':4096,'independent_receipt_upper_bytes':16384,'groups':[{'scope_id':'g','container_group':{'sha256':'a'*64,'paths':['synthetic.zip']},'member_count':1,'declared_uncompressed_bytes':3,'members':[{'name':'raw/a','size':3,'expected_sha256':'b'*64}]}]}
  rows=[dict(name='raw/a',bytes=3,sha256='b'*64,role='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF')]
  groups=[dict(scope_id='g',container_sha256='a'*64,all_container_path_refs_retained=['synthetic.zip'],actual_member_count=1,actual_decoded_bytes=3,member_rows=rows,member_rows_sha256=q.sha(q.canon(rows)),all_members_exact_classified=True,unresolved=[])]
  self.p=dict(schema='AG05_ZIP_GENERIC_BATCH_MEMBER_PROOF_RECEIPT_V1',source_run=q.RUN,scope_id=q.SCOPE,status='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING',batch_index=3,batch_sha256=q.sha(q.canon(self.b)),bindings=q.receipt_bind(self.b,[]),unresolved_count=0,all_members_exact_classified=True,all_members_classified_or_explicitly_unresolved=True,no_global_dedupe_authorized=True,no_extraction_to_disk=True,actual_raw_legal_history_replayed=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,groups=groups,group_count=1,container_path_count=1,actual_member_count=1,actual_decoded_bytes=3,groups_sha256=q.sha(q.canon(groups)))
 def test_producer_exact(self):
  q.check_producer(self.p,self.b,[])
  for x in (dict(self.p,global_historical_clearance=True),dict(self.p,actual_member_count=2),dict(self.p,batch_index=4),dict(self.p,bindings={}),dict(self.p,groups_sha256='0'*64)):
   with self.assertRaises(ValueError):q.check_producer(x,self.b,[])
 def test_chain_external_terminal(self):
  with tempfile.TemporaryDirectory()as d:
   f=pathlib.Path(d);pp=f/'ZIP-SEQUENCE-BATCH-003-PRODUCER.json';ip=f/'ZIP-SEQUENCE-BATCH-003-AG07.json';pb=q.canon(self.p);pp.write_bytes(pb)
   ind=dict(schema='AG07_ZIP_GENERIC_BATCH_MEMBER_INDEPENDENT_V1',agent='AG07',batch_index=3,batch_sha256=q.sha(q.canon(self.b)),central_preflight_receipt_sha256=q.PREFLIGHT,independent_central_receipt_sha256=q.INDEPENDENT,previous_receipt_chain_sha256=q.sha(q.canon([])),producer_receipt_sha256=q.sha(pb),groups_sha256=self.p['groups_sha256'],exact_group_member_rows_equality=True,producer_exit=0,no_active_producer_process=True,all_members_exact_classified=True,actual_raw_legal_history_replayed=False,no_alias_dedupe_authorized=True,global_historical_clearance=False)
   ip.write_bytes(q.canon(ind))
   with self.assertRaises(ValueError):q.chain_doc(f,{3:self.b},4)
   for x in ('PRODUCER','AG07'):(f/f'ZIP-SEQUENCE-BATCH-003-{x}-EXIT.txt').write_bytes(b'0\n')
   self.assertEqual(len(q.chain_doc(f,{3:self.b},4)[0]),1)
   ip.write_bytes(q.canon(dict(ind,previous_receipt_chain_sha256='0'*64)))
   with self.assertRaises(ValueError):q.chain_doc(f,{3:self.b},4)
   ip.write_bytes(q.canon(ind));(f/'ZIP-SEQUENCE-BATCH-003-AG07-EXIT.txt').write_bytes(b'1\n')
   with self.assertRaises(ValueError):q.chain_doc(f,{3:self.b},4)
 def test_lease(self):
  now=q.v.now();pins={'x':'a'*64};l=dict(schema='AG07_ZIP_GENERIC_BATCH_TERMINAL_VERIFICATION_LEASE_V1',coordinator='Ram Dotman',source_run=q.RUN,scope_id=q.SCOPE,batch_index=3,lease_id='DOT-synth',issued_utc=now.isoformat(),expires_utc=(now+dt.timedelta(seconds=5)).isoformat(),bindings=pins,producer_exit=0,no_active_producer_process=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=16384,decoded_batch_cap=128*2**20,exclusive_member_hash_only=True,actual_legal_replay_authorized=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
  q.lease_doc(l,self.b,pins)
  for x in (dict(l,producer_exit=False),dict(l,source_generation_authorized=True),dict(l,batch_index=4)):
   with self.assertRaises(ValueError):q.lease_doc(x,self.b,pins)
if __name__=='__main__':unittest.main()
