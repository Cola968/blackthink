"""Synthetic generic batch sequence receipt checks only, no archive data."""
import unittest,tempfile,pathlib
import zip_generic_batch_member_proof as g
class Test(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  gg=[];schedule=[];allgroups={};ix=0;keys=('name','size','compressed','crc','method','flag_bits','external_attr','create_system','is_dir')
  for bidx,n in enumerate([12]+[16]*25+[11],3):
   groups=[];planned=[]
   for _ in range(n):
    cnt=17 if ix<69 else 25;copies=3 if ix>=421 else 2
    rep=f'zip/GEN17-Independent-shard-{ix}.zip';grp=dict(representative=rep,paths=[rep]+[f'copy{j}/{ix}.zip'for j in range(1,copies)],sha256=g.sha(str(ix).encode()),bytes=1)
    allgroups[rep]=grp
    m=[dict(name=f'raw/worker{j}.stderr',size=0,compressed=2,crc=0,method=8,flag_bits=0,external_attr=0,create_system=3,is_dir=False,proposed_role='EMPTY_TELEMETRY_SUPPORT',expected_sha256=g.sha(b''))for j in range(cnt)]
    groups.append(dict(scope_id=f'shard-{ix}',status='CENTRAL_TYPED_MEMBER_PROPOSAL_REVIEW_PENDING',container_group=grp,member_count=cnt,members=m,central_metadata_sha256=g.sha(g.canon([{k:v for k,v in x.items()if k in keys}for x in m])),declared_uncompressed_bytes=0,decoded_group_cap=32*2**20,member_size_cap=16*2**20))
    planned.append(dict(representative=rep,container_path_refs=copies,all_entry_count_metadata=cnt));ix+=1
   gg.append(dict(batch_index=bidx,status='CENTRAL_BATCH_PLAN_REVIEW_PENDING',group_count=n,actual_declared_decoded_bytes=0,producer_receipt_upper_bytes=65536,independent_receipt_upper_bytes=16384,groups=groups));schedule.append(dict(batch_index=bidx,group_count=n,groups=planned))
  p=dict(schema='AG05_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_RECEIPT_V1',status='CENTRAL_PREFLIGHT_REVIEW_PENDING',group_count=423,container_path_count=848,actual_central_paths_parsed=848,actual_all_copy_central_entries_parsed=20096,member_payload_bytes_read=0,actual_member_decode=False,blocked_groups=[],max_independent_central_receipt_bytes=65536,batches=gg,batches_sha256=g.sha(g.canon(gg)),all_prior_coverage_complete=False,global_historical_clearance=False)
  i=dict(schema='AG07_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_INDEPENDENT_V1',agent='AG07',status='CENTRAL_PREFLIGHT_INDEPENDENT_VERIFIED_REVIEW_PENDING',preflight_receipt_sha256=g.sha(g.canon(p)),batches_sha256=p['batches_sha256'],all_group_central_rows_exact=True,actual_central_group_count=423,actual_central_path_count=848,actual_all_copy_central_entries=20096,member_payload_bytes_read=0,actual_member_decode=False,global_historical_clearance=False,all_prior_coverage_complete=False)
  cls.p=p;cls.i=i;cls.schedule={'batches':schedule};cls.groups=allgroups
 def verify(self,p=None,i=None):
  p=p or self.p;i=i or self.i
  return g.verify_preflight(p,i,g.sha(g.canon(p)),self.schedule,self.groups)
 def test_preflight_valid(self):self.assertEqual(len(self.verify()),27)
 def test_blocked_or_incomplete_preflight(self):
  for q in (dict(self.p,blocked_groups=[{}]),dict(self.p,actual_central_paths_parsed=847),dict(self.p,member_payload_bytes_read=1)):
   with self.assertRaises(ValueError):self.verify(q)
  with self.assertRaises(ValueError):self.verify(i=dict(self.i,all_group_central_rows_exact=False))
 def test_fake_header_missing_actual_groups(self):
  gg=[dict(z,group_count=1,groups=z['groups'][:1])for z in self.p['batches']];p=dict(self.p,batches=gg,batches_sha256=g.sha(g.canon(gg)));i=dict(self.i,preflight_receipt_sha256=g.sha(g.canon(p)),batches_sha256=p['batches_sha256'])
  with self.assertRaises(ValueError):self.verify(p,i)
 def test_no_batch_skip_and_exact_prior_terminal(self):
  b=self.verify();ps='1'*64;is_='2'*64;runner='3'*64;rev='4'*64
  with tempfile.TemporaryDirectory()as tmp:
   d=pathlib.Path(tmp);self.assertEqual(g.prior_chain(d,b,3,ps,is_,runner,rev),([],0))
   with self.assertRaises(ValueError):g.prior_chain(d,b,4,ps,is_,runner,rev)
   rows=[]
   for group in b[3]['groups']:
    m=[dict(name=z['name'],bytes=z['size'],sha256=z['expected_sha256'],role='EMPTY_TELEMETRY_SUPPORT')for z in group['members']]
    rows.append(dict(scope_id=group['scope_id'],container_sha256=group['container_group']['sha256'],all_container_path_refs_retained=group['container_group']['paths'],actual_member_count=len(m),actual_decoded_bytes=0,member_rows=m,member_rows_sha256=g.sha(g.canon(m)),all_members_exact_classified=True,unresolved=[]))
   bs=g.sha(g.canon(b[3]));cs=g.sha(g.canon([]))
   pr=dict(schema='AG05_ZIP_GENERIC_BATCH_MEMBER_PROOF_RECEIPT_V1',batch_index=3,status='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING',unresolved_count=0,all_members_exact_classified=True,groups=rows,groups_sha256=g.sha(g.canon(rows)),batch_sha256=bs,actual_raw_legal_history_replayed=False,no_global_dedupe_authorized=True,group_count=len(rows),actual_decoded_bytes=0,bindings=dict(runner_sha256=runner,static_review_sha256=rev,central_preflight_receipt_sha256=ps,independent_central_receipt_sha256=is_,batch_sha256=bs,previous_receipt_chain_sha256=cs))
   pb=g.canon(pr);ind=dict(schema='AG07_ZIP_GENERIC_BATCH_MEMBER_INDEPENDENT_V1',agent='AG07',batch_index=3,producer_receipt_sha256=g.sha(pb),groups_sha256=pr['groups_sha256'],exact_group_member_rows_equality=True,producer_exit=0,no_active_producer_process=True,all_members_exact_classified=True,actual_raw_legal_history_replayed=False,no_alias_dedupe_authorized=True,global_historical_clearance=False,batch_sha256=bs,central_preflight_receipt_sha256=ps,independent_central_receipt_sha256=is_,previous_receipt_chain_sha256=cs)
   (d/'ZIP-SEQUENCE-BATCH-003-PRODUCER.json').write_bytes(pb);f=d/'ZIP-SEQUENCE-BATCH-003-AG07.json';f.write_bytes(g.canon(ind));chain,n=g.prior_chain(d,b,4,ps,is_,runner,rev);self.assertEqual(len(chain),1);self.assertGreater(n,0)
   for bad in (dict(ind,producer_exit=1),dict(ind,central_preflight_receipt_sha256='0'*64),dict(ind,batch_sha256='0'*64)):
    f.write_bytes(g.canon(bad))
    with self.assertRaises(ValueError):g.prior_chain(d,b,4,ps,is_,runner,rev)
if __name__=='__main__':unittest.main(verbosity=2)

