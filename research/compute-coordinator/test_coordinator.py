import copy,datetime as dt,unittest
from coordinator import validate,check_start,audit_transition,stale
def job(id,status='reserved',machine='dot'):
 return dict(id=id,task='technical',owner='Ram',machine=machine,priority='P1',status=status,config={'base':'abc'},budget='10s',budget_eur=0,data_gate='read only',run_id='r1' if status=='running' else None,last_progress_utc='2026-12-25T10:00:00Z',checkpoints=[],result_evidence=[],stop_evidence=None,private_only=True)
def reg(*jobs):return dict(schema=1,revision=1,dispatcher='Ram Dotman',jobs=list(jobs))
class Tests(unittest.TestCase):
 def test_duplicate_id(self):
  with self.assertRaises(ValueError):validate(reg(job('a'),job('a')))
 def test_collision(self):
  with self.assertRaises(ValueError):validate(reg(job('a','running'),job('b','running')))
 def test_stale_stays_reserved(self):
  d=reg(job('a','running'),job('b'));self.assertEqual(len(stale(d,45,dt.datetime(2026,12,25,11,tzinfo=dt.timezone.utc))),1)
  with self.assertRaises(ValueError):check_start(d,'b','idle claim not sufficient')
 def test_missing_receipt(self):
  with self.assertRaises(ValueError):check_start(reg(job('a')),'a','')
 def test_training_gate(self):
  j=job('a');j.update(requires_training_release=True,training_release=False)
  with self.assertRaises(ValueError):check_start(reg(j),'a','free GPU')
 def test_transfer_gate(self):
  j=job('a');j.update(requires_transfer_approval=True,transfer_approved=False)
  with self.assertRaises(ValueError):check_start(reg(j),'a','free GPU')
 def test_cost(self):
  j=job('a');j['budget_eur']=.01
  with self.assertRaises(ValueError):validate(reg(j))
 def test_no_reassign_running(self):
  a=reg(job('a','running'));b=copy.deepcopy(a);b['revision']=2;b['jobs'][0]['machine']='other'
  with self.assertRaises(ValueError):audit_transition(a,b)
 def test_no_lost_reservation(self):
  a=reg(job('a','running'));b=copy.deepcopy(a);b['revision']=2;b['jobs'][0]['status']='blocked'
  with self.assertRaises(ValueError):audit_transition(a,b)
 def test_stop_required(self):
  j=job('a','complete')
  with self.assertRaises(ValueError):validate(reg(j))
 def test_valid_completion(self):
  a=reg(job('a','running'));b=copy.deepcopy(a);b['revision']=2;b['jobs'][0].update(status='complete',stop_evidence='exit 0')
  self.assertTrue(audit_transition(a,b));self.assertEqual(check_start(reg(job('next')),'next','fresh inventory')['status'],'eligible_to_record_starting_lease_ONLY')
 def test_no_inplace_restart(self):
  j=job('a','complete');j['stop_evidence']='exit 0';a=reg(j);b=copy.deepcopy(a);b['revision']=2;b['jobs'][0].update(status='reserved')
  with self.assertRaises(ValueError):audit_transition(a,b)
 def test_duplicate_run_identity_different_machines(self):
  with self.assertRaises(ValueError):validate(reg(job('a','running','dot'),job('b','running','claude')))
 def test_no_reuse_of_terminal_run_id(self):
  j=job('a','complete');j.update(run_id='r1',stop_evidence='exit 0')
  with self.assertRaises(ValueError):validate(reg(j,job('b','running','claude')))
 def test_blank_run_id(self):
  j=job('a','running');j['run_id']='  '
  with self.assertRaises(ValueError):validate(reg(j))
 def test_blank_stop_evidence(self):
  j=job('a','complete');j['stop_evidence']='  '
  with self.assertRaises(ValueError):validate(reg(j))
 def test_active_config_immutable(self):
  a=reg(job('a','running'));b=copy.deepcopy(a);b['revision']=2;b['jobs'][0]['config']['base']='new'
  with self.assertRaises(ValueError):audit_transition(a,b)
 def test_active_budget_immutable(self):
  a=reg(job('a','running'));b=copy.deepcopy(a);b['revision']=2;b['jobs'][0]['budget']='1000s'
  with self.assertRaises(ValueError):audit_transition(a,b)
 def test_active_gate_immutable(self):
  a=reg(job('a','running'));b=copy.deepcopy(a);b['revision']=2;b['jobs'][0]['data_gate']='new'
  with self.assertRaises(ValueError):audit_transition(a,b)
 def test_completion_cannot_rewrite_planned_config(self):
  a=reg(job('a','running'));b=copy.deepcopy(a);b['revision']=2;b['jobs'][0].update(status='complete',stop_evidence='exit 0',config={'base':'different'})
  with self.assertRaises(ValueError):audit_transition(a,b)
 def test_active_heartbeat_allowed(self):
  a=reg(job('a','running'));b=copy.deepcopy(a);b['revision']=2;b['jobs'][0]['checkpoints']=['actual log sha']; b['jobs'][0]['last_progress_utc']='2026-12-25T10:01:00Z';self.assertTrue(audit_transition(a,b))
if __name__=='__main__':unittest.main()
