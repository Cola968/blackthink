"""Synthetic only. No raw/old data, join or label process."""
import unittest,hashlib,datetime as dt
import quarantine_common as q
import quarantine_freeze_guard as f
import quarantine_raw_source as s
p=q.p
h=lambda x:hashlib.sha256(str(x).encode()).hexdigest()
class Test(unittest.TestCase):
 def join(self,blocked):
  bind={k:h(k)for k in ('raw_terminal_manifest_sha256','raw_terminal_receipt_sha256','historical_scope_manifest_sha256','producer_join_receipt_sha256')}
  doc=dict(schema='AG07_QUARANTINE_FULLPATH_JOIN_TERMINAL_V1',agent='AG07',source_run=q.RUN,status='QUARANTINE_JOIN_REVIEW_PENDING',**bind,independent_replay=True,all_available_prior_raw_paths_covered=True,all_scoped_historical_paths_replayed=True,exact_collision_set_equality=True,whole_game_filter_before_first_freeze=True,source_gate_approved=False,training_authorized=False,global_historical_clearance=False,candidate_count=q.ATTEMPTS,seed_start=q.SEED,seed_end_exclusive=q.SEED+q.ATTEMPTS,independent_verifier_sha256=h('v'),exclusive_verification_lease='DOT-test',blocked_game_ordinals=blocked,collision_set_sha256=p.digest(p.canon(blocked)+b'\n'))
  return doc,bind
 def row(self,i,ply=16):return dict(id=h((i,ply)),index=q.SEED+i,ply=ply,phase='opening',stm='white',canonical_sha256=h(('canon',i,ply)),history_sha256=h(('hist',i,ply)),game_sha256=h(('raw',i)),game_moves_sha256=h(('moves',i)))
 def test_entire_collision_game_excluded_before_any_rank(self):
  j,b=self.join([0]);rows=[self.row(0,16),self.row(0,19),self.row(1)]
  self.assertEqual(f.freeze(rows,j,b,{('opening','white'):1})[0]['index'],q.SEED+1)
  with self.assertRaises(ValueError):f.freeze(rows,j,b,{('opening','white'):2})
 def test_scoped_partial_join_and_changed_ordinals_cannot_freeze(self):
  j,b=self.join([0]);r=[self.row(1)]
  for bad in (dict(j,all_available_prior_raw_paths_covered=False),dict(j,exact_collision_set_equality=False),dict(j,blocked_game_ordinals=[])):
   with self.assertRaises(ValueError):f.freeze(r,bad,b,{('opening','white'):1})
 def test_raw_only_legal_rejected_no_selection(self):
  moves='e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8c5 c2c3 d7d6 b1d2 c8g4'.split()
  g=dict(index=q.SEED,moves=moves,over='opening_rejected',samples=[],stats=dict(nodes_sampled=0,searches_sampled=0,nodes_are_real=True,nodes_fast=0,nodes_scout=20000,searches_fast=0,scout_accepted=False))
  self.assertEqual(s.raw_replay(g,dict(index=q.SEED,moves_uci=moves),lambda b:h(b.fen()),set()),('opening_rejected',12))
  g['samples']=[1]
  with self.assertRaises(ValueError):s.raw_replay(g,dict(index=q.SEED,moves_uci=moves),lambda b:h(b.fen()),set())
 def test_new_stage_lease_not_old_run(self):
  now=dt.datetime(2026,12,25,22,0,tzinfo=dt.timezone.utc);bind={'plan':h('x')}
  d=q.lease_doc('raw_generate',bind,'DOT-test',now,now+dt.timedelta(seconds=100));q.check_lease(d,'raw_generate',bind,now=now)
  with self.assertRaises(ValueError):q.check_lease(dict(d,run=p.c.RUN),'raw_generate',bind,now=now)
if __name__=='__main__':unittest.main(verbosity=2)
