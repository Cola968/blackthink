"""Synthetic only: never invoke verify() or actual historical plan recomputation."""
import datetime as dt,unittest
import verify_quarantine_plan as p
import verify_quarantine_raw as q
class Tests(unittest.TestCase):
 def setUp(self):
  self.now=dt.datetime(2026,12,26,tzinfo=dt.timezone.utc);self.bind={'synthetic_sha256':'a'*64};self.plan='b'*64;self.lease='c'*64
  self.prod=dict(schema='AG05_DIFF_QUARANTINE_ROOT_LEASE_V1',run=q.RUN,stage='prior_plan',lease_id='DOT-synthetic-plan',issued_utc=self.now.isoformat(),expires_utc=(self.now+dt.timedelta(seconds=100)).isoformat(),coordinator='Ram Dotman',exclusive_heavy=True,no_other_heavy_jobs=True,bindings=self.bind,raw_quarantine_only=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
  self.coord=dict(schema='AG07_QUARANTINE_PRIOR_PLAN_TERMINAL_VERIFICATION_LEASE_V1',source_run=q.RUN,producer_plan_sha256=self.plan,producer_lease_sha256=self.lease,producer_exit=0,no_active_prior_plan_process=True,exclusive_verify_lease='DOT-synthetic-verify',issued_utc=self.now.isoformat(),expires_utc=(self.now+dt.timedelta(seconds=100)).isoformat(),bindings=self.bind,raw_quarantine_only=True,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False)
 def test_exact_lease(self):
  p.check_producer_lease(self.prod,self.bind);self.assertEqual(p.lease_gate(self.coord,self.plan,self.lease,self.bind,self.now),'DOT-synthetic-verify')
 def test_producer_stage_scope(self):
  for x in (dict(self.prod,stage='raw_generate'),dict(self.prod,training_authorized=True),dict(self.prod,bindings={})):
   with self.assertRaises(ValueError):p.check_producer_lease(x,self.bind)
 def test_root_terminal_binding(self):
  for x in (dict(self.coord,producer_exit=1),dict(self.coord,producer_exit=False),dict(self.coord,no_active_prior_plan_process=False),dict(self.coord,producer_plan_sha256='0'*64),dict(self.coord,source_generation_authorized=True),dict(self.coord,source_generation_authorized=0),dict(self.coord,bindings={})):
   with self.assertRaises(ValueError):p.lease_gate(x,self.plan,self.lease,self.bind,self.now)
 def test_root_lease_expiry_and_review_scope(self):
  with self.assertRaises(ValueError):p.lease_gate(self.coord,self.plan,self.lease,self.bind,self.now+dt.timedelta(seconds=101))
  r=p.review_doc('known_plan',{'x':'a'*64},dict(self.bind,known_plan_sha256=self.plan));self.assertFalse(r['training_authorized']);self.assertFalse(r['global_historical_clearance']);self.assertTrue(r['original_pre_generation_contract_remains_blocked']);self.assertEqual(p.PLAN_KEYS,q.EXPECTED_BINDINGS-{'known_plan','known_plan_review'})
if __name__=='__main__':unittest.main(verbosity=2)
