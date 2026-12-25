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
 def raw_fixture(self,moves,accepted=False,over='opening_rejected',cp=101,depth=8):
  n=len(moves)-12 if accepted else 0
  return dict(index=q.SEED,engine='synthetic own fixture',moves=moves,over=over,samples=[],stats=dict(nodes_sampled=0,searches_sampled=0,nodes_are_real=True,nodes_fast=2500*n,nodes_scout=20000,searches_fast=n,scout_accepted=accepted,scout_cp=cp,scout_depth=depth,seconds_sampled=0.0,seconds_fast=0.01*n,game_seconds=0.1+0.01*n))
 def opening(self):return 'e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8c5 c2c3 d7d6 b1d2 c8g4'.split()
 def test_raw_only_legal_rejected_no_selection(self):
  moves=self.opening();g=self.raw_fixture(moves);job=dict(index=q.SEED,moves_uci=moves)
  self.assertEqual(s.raw_replay(g,job,lambda b:h(b.fen()),set()),('opening_rejected',12))
  for bad in (dict(g,samples=[1]),dict(g,moves=moves+['h2h3']),dict(g,stats=dict(g['stats'],scout_accepted=0)),dict(g,stats=dict(g['stats'],scout_cp=1.5))):
   with self.assertRaises(ValueError):s.raw_replay(bad,job,lambda b:h(b.fen()),set())
 def test_native_terminal_kind_and_no_short_ply_limit(self):
  import chess
  b=chess.Board();self.assertIsNone(s.native_terminal_kind(b))
  for u in 'f2f3 e7e5 g2g4 d8h4'.split():b.push_uci(u)
  self.assertEqual(s.native_terminal_kind(b),'checkmate')
  b=chess.Board('7k/5Q2/6K1/8/8/8/8/8 b - - 0 1');self.assertEqual(s.native_terminal_kind(b),'stalemate')
  b=chess.Board('7k/8/6K1/8/8/8/8/8 w - - 101 1');self.assertEqual(s.native_terminal_kind(b),'insufficient')
  b=chess.Board('7k/8/6K1/8/8/8/R7/8 w - - 101 1');self.assertEqual(s.native_terminal_kind(b),'50')
  b.halfmove_clock=150;self.assertEqual(s.native_terminal_kind(b),'75')
  b=chess.Board()
  for u in 'g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1 f6g8'.split():b.push_uci(u)
  self.assertEqual(s.native_terminal_kind(b),'threefold')
  opening=self.opening();g=self.raw_fixture(opening+['h2h3'],True,'ply-limit',0,8)
  with self.assertRaises(ValueError):s.raw_replay(g,dict(index=q.SEED,moves_uci=opening),lambda b:h(b.fen()),set())
 def test_accepted_scout_depth_score_and_concrete_termination(self):
  # Independent legal checkmate fixture from a 12-ply standard opening.
  moves='a2a3 a7a6 a3a4 a6a5 b2b3 b7b6 c2c3 c7c6 b3b4 b6b5 c3c4 c6c5 f2f3 e7e5 g2g4 d8h4'.split()
  opening=moves[:12];g=self.raw_fixture(moves,True,'checkmate',0,8)
  self.assertEqual(s.raw_replay(g,dict(index=q.SEED,moves_uci=opening),lambda b:h(b.fen()),set()),('complete_quarantined',16))
  for bad in (dict(g,over='50'),dict(g,stats=dict(g['stats'],scout_depth=1)),dict(g,stats=dict(g['stats'],scout_cp=101)),dict(g,stats=dict(g['stats'],searches_fast=3))):
   with self.assertRaises(ValueError):s.raw_replay(bad,dict(index=q.SEED,moves_uci=opening),lambda b:h(b.fen()),set())
 def test_reached_threefold_exact_and_no_continue_after_terminal(self):
  opening=self.opening();moves=opening+('f3g1 f6g8 g1f3 g8f6 '.split()*2);g=self.raw_fixture(moves,True,'threefold',0,8);job=dict(index=q.SEED,moves_uci=opening)
  self.assertEqual(s.raw_replay(g,job,lambda b:h(b.fen()),set()),('complete_quarantined',20))
  for bad in (dict(g,over='stalemate'),self.raw_fixture(moves+['h2h3'],True,'threefold',0,8)):
   with self.assertRaises(ValueError):s.raw_replay(bad,job,lambda b:h(b.fen()),set())
 def test_seed_reservation_requires_real_registry_entry_and_no_typed_overlap(self):
  config=dict(seed_start=q.SEED,seed_end_exclusive=q.SEED+q.ATTEMPTS,seed_scope='DRAFT_ONLY_RAW_QUARANTINE',source_generation_authorized=False)
  registry=dict(schema=1,revision=140,dispatcher='Ram Dotman',jobs=[dict(id='BT-reserve',status='blocked',run_id=q.RUN,config=config)])
  doc=dict(schema='AG05_DIFF_QUARANTINE_ROOT_SEED_RESERVATION_V1',run=q.RUN,seed_start=q.SEED,seed_end_exclusive=q.SEED+q.ATTEMPTS,registry_revision=140,registry_commit_sha='a'*40,registry_artifact_path='registry.json',registry_artifact_sha256=h('r'),reservation_job_id='BT-reserve',reviewed_by='Ram Dotman',no_overlap_confirmed=True,scope='DRAFT_ONLY_RAW_QUARANTINE',source_generation_authorized=False,original_pre_generation_contract_remains_blocked=True)
  q.validate_seed_reservation(doc,registry,h('r'))
  with self.assertRaises(ValueError):q.validate_seed_reservation(doc,dict(registry,jobs=[]),h('r'))
  r=dict(registry,jobs=registry['jobs']+[dict(id='other',config={'seed_start':q.SEED-1,'seed_end_exclusive':q.SEED+1})]);
  with self.assertRaises(ValueError):q.validate_seed_reservation(doc,r,h('r'))
  with self.assertRaises(ValueError):q.validate_seed_reservation(dict(doc,registry_artifact_sha256=h('changed')),registry,h('r'))
 def test_exact_inventory_classification_rejects_missing_candidate(self):
  raw={'a.jsonl':(h('a'),1),'mandatory.jsonl':(h('m'),2)};scopes={'scope':set(raw)};required={'a.jsonl','mandatory.jsonl','unrelated.json'};mandatory={'mandatory.jsonl'}
  cls={'a.jsonl':dict(role='REPLAY_REQUIRED',scope='scope',sha256=h('a'),bytes=1),'mandatory.jsonl':dict(role='REPLAY_REQUIRED',scope='scope',sha256=h('m'),bytes=2),'unrelated.json':dict(role='NON_CHESS_METADATA',scope=None,sha256=h('u'),bytes=4,reason='not game data')}
  q.validate_inventory_classifications(cls,required,raw,scopes,mandatory)
  with self.assertRaises(ValueError):q.validate_inventory_classifications(dict((k,v)for k,v in cls.items()if k!='unrelated.json'),required,raw,scopes,mandatory)
  bad=dict(cls);bad['mandatory.jsonl']=dict(role='NON_CHESS_METADATA',scope=None,sha256=h('m'),bytes=2,reason='pretend')
  with self.assertRaises(ValueError):q.validate_inventory_classifications(bad,required,raw,scopes,mandatory)
 def test_partial_planned_prefix_all_jobs_no_worker_needed(self):
  ms=self.opening();jobs=[[40,ms[:11]],[41,ms]]
  keys,stats=q.replay_planned_prefixes(jobs,40,42,{11:1,12:1},lambda b:h(b.fen()))
  self.assertEqual(stats,dict(planned_jobs=2,planned_opening_plies=23,suffix_occurrences=5,length_counts={'11':1,'12':1}))
  self.assertEqual(len(keys),3)
  for bad in ([jobs[0],jobs[0]],[[40,ms[:11]],[41,ms[:11]+['a1a8']]]):
   with self.assertRaises((ValueError,TypeError)):q.replay_planned_prefixes(bad,40,42,{11:1,12:1},lambda b:h(b.fen()))
 def test_partial_policy_is_available_only_and_no_launch(self):
  b={'historical_inventory_sha256':h('outer'),'complete_gen17_manifest_sha256':h('complete'),'partial_gen17_manifest_sha256':h('partial'),'gen17_partition_metadata_sha256':h('partition')}
  d=q.partial_policy_document(b);q.validate_partial_policy(d,b)
  for bad in (dict(d,source_generation_authorized=True),dict(d,planned_attempts_terminal_complete=True),dict(d,missing_worker_suffixes_unknown=False)):
   with self.assertRaises(ValueError):q.validate_partial_policy(bad,b)
 def test_gen17_partition_never_claims_actual_replay(self):
  x=dict(complete_report_files=4470,partial_path_files=27,partial_nonpath_files=4,complete_report_counts=dict(shards=432,worker_files=3174,attempts=528440,complete=184819),partial_planned_jobs=7200,all_gen17_relative_path_partition_metadata_valid=True,full_complete_report_replay=False,alias_classification=dict(alias_dedupe_authorized=False,partial_path_aliases_no_dedupe=True))
  q.validate_partition_metadata(x)
  for bad in (dict(x,complete_report_files=4494),dict(x,complete_report_counts=dict(shards=432,worker_files=3198,attempts=528440,complete=184819)),dict(x,partial_planned_jobs=7199),dict(x,full_complete_report_replay=True),dict(x,partial_nonpath_files=0)):
   with self.assertRaises(ValueError):q.validate_partition_metadata(bad)
 def test_path_roles_cannot_hide_partial_worker_as_support(self):
  raw={'worker.jsonl':(h('w'),1),'worker.stderr':(h('s'),0)};scopes={'partial':set(raw)};required=set(raw);mandatory=set(raw)
  good={'worker.jsonl':dict(role='REPLAY_REQUIRED',scope='partial',sha256=h('w'),bytes=1),'worker.stderr':dict(role='SUPPORT_METADATA',scope='partial',sha256=h('s'),bytes=0)}
  q.validate_inventory_classifications(good,required,raw,scopes,mandatory,strict_replay={'worker.jsonl'},strict_support={'worker.stderr'})
  for path,role in [('worker.jsonl','SUPPORT_METADATA'),('worker.stderr','REPLAY_REQUIRED')]:
   bad={k:dict(v)for k,v in good.items()};bad[path]['role']=role
   with self.assertRaises(ValueError):q.validate_inventory_classifications(bad,required,raw,scopes,mandatory,strict_replay={'worker.jsonl'},strict_support={'worker.stderr'})
 def test_other_scope_path_not_arbitrary_support(self):
  raw={'other.pgn':(h('p'),7)};scopes={'other':set(raw)};required=set(raw);mandatory=set(raw)
  for role in ('REPLAY_REQUIRED','ALIAS_PROOF_REQUIRED','PREFIX_PROOF_REQUIRED'):
   q.validate_inventory_classifications({'other.pgn':dict(role=role,scope='other',sha256=h('p'),bytes=7)},required,raw,scopes,mandatory,path_required=mandatory)
  with self.assertRaises(ValueError):q.validate_inventory_classifications({'other.pgn':dict(role='SUPPORT_METADATA',scope='other',sha256=h('p'),bytes=7)},required,raw,scopes,mandatory,path_required=mandatory)
 def test_broad_replay_and_prefix_cannot_be_metadata(self):
  review=dict(broad_metadata_floor_sha256=q.BROAD_METADATA_SHA,role_delta_sha256=q.BROAD_ROLE_DELTA_SHA,broad_candidate_paths_sha256=q.BROAD_PATHS_SHA,broad_metadata_roles_reviewed=True,role_reclassification_proofs={})
  for previous,final in [('REPLAY_REQUIRED','SUPPORT_METADATA'),('PREFIX_PROOF_REQUIRED','NON_CHESS_METADATA'),('REVIEW_REQUIRED','SUPPORT_METADATA')]:
   with self.assertRaises(ValueError):q.validate_broad_role_proofs(None,review,{'x':{'role':final}},{'x':previous},set())
 def test_broad_role_proof_requires_typed_actual_evidence(self):
  import tempfile,pathlib,json
  with tempfile.TemporaryDirectory()as tmp:
   root=pathlib.Path(tmp).resolve();artifact=root/'source.json';artifact.write_bytes(b'{}')
   proof=root/'proof.json';c={'role':'NON_CHESS_METADATA','sha256':p.sha(artifact),'bytes':2}
   doc=dict(schema='AG07_QUARANTINE_ROLE_PROOF_V1',agent='AG07',source_run=q.RUN,path='source.json',actual_file_sha256=c['sha256'],actual_file_bytes=2,proposed_role='REVIEW_REQUIRED',final_role='NON_CHESS_METADATA',reason='synthetic metadata',substantive_schema_or_provenance_reviewed=True,underlying_path_references_or_unknowns_retained=True,global_historical_clearance=False,schema_summary='synthetic empty JSON',evidence=[dict(path='source.json',sha256=c['sha256'],bytes=2,relation='TYPED_SCHEMA_EVIDENCE')],unknown_path_gaps=[])
   def check(d):
    proof.write_bytes(p.canon(d));ref={'path':'proof.json','sha256':p.sha(proof),'bytes':proof.stat().st_size}
    rev=dict(broad_metadata_floor_sha256=q.BROAD_METADATA_SHA,role_delta_sha256=q.BROAD_ROLE_DELTA_SHA,broad_candidate_paths_sha256=q.BROAD_PATHS_SHA,broad_metadata_roles_reviewed=True,role_reclassification_proofs={'source.json':ref})
    q.validate_broad_role_proofs(root,rev,{'source.json':c},{'source.json':'REVIEW_REQUIRED'},set())
   check(doc)
   for bad in (dict(doc,evidence=[],unknown_path_gaps=['unknown']),dict(doc,evidence=[dict(doc['evidence'][0],sha256=h('wrong'))]),dict(doc,unknown_path_gaps=['unknown']),dict(doc,schema_summary='')):
    with self.assertRaises(ValueError):check(bad)
 def test_additive_review_exact_gap_count_and_flags(self):
  d=dict(original_8869_composition_sha256=q.ORIGINAL_HASH_LEDGER_SHA,additive_mandatory_ledger_sha256=q.ADD_LEDGER_SHA,addendum_candidate_paths_sha256=q.ADD_PATHS_SHA,roles_157_evidence_draft_sha256=q.ADD_META_PINS['OUTER-157-ROLE-EVIDENCE-DRAFT.json'],roles_97_evidence_draft_sha256=q.ADD_META_PINS['B4-REVIEW-97-ROLE-DRAFT.json'],early_manifest_independent_receipt_sha256=q.ADD_META_PINS['E110-EARLY-MANIFEST-AG07-ACTUAL.json'],telemetry_independent_receipt_sha256=q.ADD_META_PINS['E110-TELEMETRY-AG07-RETRY-ACTUAL.json'],b7_independent_retry2_receipt_sha256=q.ADD_META_PINS['E112-B7-AG07-RETRY2-ACTUAL.json'],all_addendum_paths_independently_reviewed=True,known_role_link_gaps_retained=True,roles_157_explicit_gap_count=17)
  q.validate_additive_review(d)
  for bad in (dict(d,additive_mandatory_ledger_sha256=h('changed')),dict(d,known_role_link_gaps_retained=False),dict(d,roles_157_explicit_gap_count=16),dict(d,roles_157_explicit_gap_count=17.0)):
   with self.assertRaises(ValueError):q.validate_additive_review(bad)
 def test_prior_gap_obligation_disposition_not_silent(self):
  import tempfile,pathlib
  with tempfile.TemporaryDirectory()as tmp:
   root=pathlib.Path(tmp).resolve();artifact=root/'source.json';artifact.write_bytes(b'{}')
   proof=root/'proof.json';c={'role':'PREFIX_PROOF_REQUIRED','sha256':p.sha(artifact),'bytes':2}
   doc=dict(schema='AG07_QUARANTINE_ROLE_PROOF_V1',agent='AG07',source_run=q.RUN,path='source.json',actual_file_sha256=c['sha256'],actual_file_bytes=2,proposed_role='PREFIX_PROOF_REQUIRED',final_role='PREFIX_PROOF_REQUIRED',reason='synthetic prefix',substantive_schema_or_provenance_reviewed=True,underlying_path_references_or_unknowns_retained=True,global_historical_clearance=False,schema_summary='synthetic prefix metadata',evidence=[dict(path='source.json',sha256=c['sha256'],bytes=2,relation='PREFIX_SOURCE_ARTIFACT')],unknown_path_gaps=['old missing suffix'],prior_gap_obligations=['old missing suffix'],prior_gap_disposition={'old missing suffix':'UNKNOWN_RETAINED'})
   def check(d):
    proof.write_bytes(p.canon(d));ref={'path':'proof.json','sha256':p.sha(proof),'bytes':proof.stat().st_size}
    rev=dict(broad_metadata_floor_sha256=q.BROAD_METADATA_SHA,role_delta_sha256=q.BROAD_ROLE_DELTA_SHA,broad_candidate_paths_sha256=q.BROAD_PATHS_SHA,broad_metadata_roles_reviewed=True,role_reclassification_proofs={'source.json':ref})
    q.validate_broad_role_proofs(root,rev,{'source.json':c},{'source.json':'PREFIX_PROOF_REQUIRED'},set(),prior_gaps={'source.json':['old missing suffix']})
   check(doc);check(dict(doc,unknown_path_gaps=[],prior_gap_disposition={'old missing suffix':'BYTE_LINK_VERIFIED_LEGAL_REPLAY_PENDING'}))
   for bad in (dict(doc,prior_gap_obligations=[]),dict(doc,unknown_path_gaps=[]),dict(doc,prior_gap_disposition={'old missing suffix':'LEGAL_HISTORY_CLEARED'})):
    with self.assertRaises(ValueError):check(bad)
 def test_new_stage_lease_not_old_run(self):
  now=dt.datetime(2026,12,25,22,0,tzinfo=dt.timezone.utc);bind={'plan':h('x')}
  d=q.lease_doc('raw_generate',bind,'DOT-test',now,now+dt.timedelta(seconds=100));q.check_lease(d,'raw_generate',bind,now=now)
  with self.assertRaises(ValueError):q.check_lease(dict(d,run=p.c.RUN),'raw_generate',bind,now=now)
if __name__=='__main__':unittest.main(verbosity=2)
