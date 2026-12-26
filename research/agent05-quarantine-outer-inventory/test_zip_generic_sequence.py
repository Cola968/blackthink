"""Synthetic generic batch sequence receipt checks only, no archive data."""
import unittest,tempfile,pathlib,copy
import zip_generic_batch_member_proof as g
class Test(unittest.TestCase):
 def fixture(self):
  batches=[dict(batch_index=i,status='CENTRAL_BATCH_PLAN_REVIEW_PENDING',group_count=1,actual_declared_decoded_bytes=1,producer_receipt_upper_bytes=65536,independent_receipt_upper_bytes=16384,groups=[dict(scope_id=f'g{i}')])for i in range(3,30)]
  p=dict(schema='AG05_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_RECEIPT_V1',status='CENTRAL_PREFLIGHT_REVIEW_PENDING',group_count=423,container_path_count=848,actual_central_paths_parsed=848,actual_all_copy_central_entries_parsed=20096,member_payload_bytes_read=0,actual_member_decode=False,blocked_groups=[],batches=batches,batches_sha256=g.sha(g.canon(batches)),all_prior_coverage_complete=False,global_historical_clearance=False)
  i=dict(schema='AG07_ZIP_SEQUENCE_CENTRAL_PREFLIGHT_INDEPENDENT_V1',agent='AG07',status='CENTRAL_PREFLIGHT_INDEPENDENT_VERIFIED_REVIEW_PENDING',preflight_receipt_sha256=g.sha(g.canon(p)),batches_sha256=p['batches_sha256'],all_group_central_rows_exact=True,actual_central_group_count=423,actual_central_path_count=848,actual_all_copy_central_entries=20096,member_payload_bytes_read=0,actual_member_decode=False,global_historical_clearance=False,all_prior_coverage_complete=False)
  return p,i
 def test_preflight_valid(self):
  p,i=self.fixture();self.assertEqual(len(g.verify_preflight(p,i,g.sha(g.canon(p)))),27)
 def test_blocked_or_incomplete_preflight(self):
  p,i=self.fixture()
  for q in (dict(p,blocked_groups=[{}]),dict(p,actual_central_paths_parsed=847),dict(p,member_payload_bytes_read=1)):
   with self.assertRaises(ValueError):g.verify_preflight(q,i,g.sha(g.canon(p)))
  with self.assertRaises(ValueError):g.verify_preflight(p,dict(i,all_group_central_rows_exact=False),g.sha(g.canon(p)))
 def test_no_batch_skip_and_exact_prior_terminal(self):
  p,i=self.fixture();b=g.verify_preflight(p,i,g.sha(g.canon(p)))
  with tempfile.TemporaryDirectory()as tmp:
   d=pathlib.Path(tmp);self.assertEqual(g.prior_chain(d,b,3),([],0))
   with self.assertRaises(ValueError):g.prior_chain(d,b,4)
   rows=[dict(scope_id='g3',all_members_exact_classified=True,unresolved=[])]
   pr=dict(schema='AG05_ZIP_GENERIC_BATCH_MEMBER_PROOF_RECEIPT_V1',batch_index=3,status='SCOPED_BATCH_MEMBER_PROOF_REVIEW_PENDING',unresolved_count=0,all_members_exact_classified=True,groups=rows,groups_sha256=g.sha(g.canon(rows)),batch_sha256=g.sha(g.canon(b[3])),actual_raw_legal_history_replayed=False,no_global_dedupe_authorized=True,group_count=1,actual_decoded_bytes=1)
   pb=g.canon(pr);ind=dict(schema='AG07_ZIP_GENERIC_BATCH_MEMBER_INDEPENDENT_V1',agent='AG07',batch_index=3,producer_receipt_sha256=g.sha(pb),groups_sha256=pr['groups_sha256'],exact_group_member_rows_equality=True,producer_exit=0,no_active_producer_process=True,all_members_exact_classified=True,actual_raw_legal_history_replayed=False,no_alias_dedupe_authorized=True,global_historical_clearance=False)
   (d/'ZIP-SEQUENCE-BATCH-003-PRODUCER.json').write_bytes(pb);f=d/'ZIP-SEQUENCE-BATCH-003-AG07.json';f.write_bytes(g.canon(ind));chain,n=g.prior_chain(d,b,4);self.assertEqual(len(chain),1);self.assertGreater(n,0)
   f.write_bytes(g.canon(dict(ind,producer_exit=1)))
   with self.assertRaises(ValueError):g.prior_chain(d,b,4)
if __name__=='__main__':unittest.main(verbosity=2)

