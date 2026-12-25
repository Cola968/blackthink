"""Pure bounded synthetic tests. Never call actual() or read historical corpus."""
import copy,datetime as dt,gzip,importlib.util,pathlib,tempfile,unittest
import chess
import verify_quarantine_raw as q

OPEN='e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8c5 c2c3 d7d6 b1d2 c8g4'.split()
MATE='a2a3 a7a6 a3a4 a6a5 b2b3 b7b6 c2c3 c7c6 b3b4 b6b5 c3c4 c6c5 f2f3 e7e5 g2g4 d8h4'.split()
def fixture(ms,accepted=False,over='opening_rejected',cp=101,depth=8,index=q.SEED):
 n=len(ms)-12 if accepted else 0
 return dict(index=index,engine='synthetic own fixture',moves=ms,over=over,samples=[],stats=dict(nodes_sampled=0,searches_sampled=0,nodes_are_real=True,nodes_fast=2500*n,nodes_scout=20000,searches_fast=n,scout_accepted=accepted,scout_cp=cp,scout_depth=depth,seconds_sampled=0.0,seconds_fast=.01*n,game_seconds=.1+.01*n))
def job(ms,index=q.SEED):return dict(index=index,moves_uci=ms[:12])

class Test(unittest.TestCase):
 def test_legal_rejected_and_malformed_telemetry(self):
  raw=fixture(OPEN);self.assertEqual(q.replay_raw(raw,job(OPEN),lambda _:False),('opening_rejected',12))
  for bad in (dict(raw,samples=[1]),dict(raw,moves=OPEN+['h2h3']),dict(raw,stats=dict(raw['stats'],scout_accepted=0)),dict(raw,stats=dict(raw['stats'],scout_cp=1.5)),dict(raw,stats=dict(raw['stats'],scout_cp=50))):
   with self.assertRaises(ValueError):q.replay_raw(bad,job(OPEN),lambda _:False)
 def test_accepted_terminal_late_known_overlap(self):
  raw=fixture(MATE,True,'checkmate',0);self.assertEqual(q.replay_raw(raw,job(MATE),lambda _:False),('complete_quarantined',16))
  b=chess.Board()
  for m in MATE:b.push_uci(m)
  late=q.v.key(b)
  self.assertEqual(q.replay_raw(raw,job(MATE),lambda k:k==late),('known_path_overlap',16))
  for bad in (dict(raw,over='50'),dict(raw,stats=dict(raw['stats'],scout_depth=1)),dict(raw,stats=dict(raw['stats'],scout_cp=101)),dict(raw,stats=dict(raw['stats'],searches_fast=3))):
   with self.assertRaises(ValueError):q.replay_raw(bad,job(MATE),lambda _:False)
 def test_no_short_censor(self):
  with self.assertRaises(ValueError):q.replay_raw(fixture(OPEN+['h2h3'],True,'ply-limit',0),job(OPEN),lambda _:False)
 def test_opening_independent_seed_parity(self):
  root=pathlib.Path.cwd()
  spec=importlib.util.spec_from_file_location('producer_test_only',root/'day25-expansion/agent05-source-driver/rare_fresh_source_v2_r2_verifyfix.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
  f='e4 e5 Nf3 Nc6 Bb5 a6';seen1=set();seen2=set()
  for i in range(24):
   seed=q.SEED+i
   a=m.opening(seed,f,q.v.key,lambda _:False,seen1,True);b=q.exact_open(seed,f,lambda _:False,seen2)
   self.assertEqual(b,dict(index=seed,moves_uci=a['moves_uci'],opening_key=a['opening_key'],suffix_keys=a['suffix_keys']))
  self.assertEqual(seen1,seen2)
 def batch(self):
  jobs=[job(OPEN),job(MATE,q.SEED+1)];raw=q.jl([fixture(OPEN),fixture(MATE,True,'checkmate',0,index=q.SEED+1)]);inp=''.join(str(j['index'])+' '+' '.join(j['moves_uci'])+'\n'for j in jobs).encode();cmd=['pinned synthetic'];lease='a'*64
  z=dict(batch=0,cmd=cmd,input_sha256=q.digest(inp),raw_stdout_sha256=q.digest(raw),stderr_sha256=q.digest(b''),stdout_utf8=raw.decode(),stderr_utf8='',source_binary_sha256=q.v.BINARY,exit=0,lease_sha256=lease)
  return jobs,z,cmd,{lease:{}}
 def test_batch_exact_identity_and_partial_reject(self):
  jobs,z,cmd,ls=self.batch()
  encode=lambda x:gzip.compress(q.canon(x)+b'\n',compresslevel=1,mtime=0)
  self.assertEqual(len(q.raw_batch(encode(z),0,jobs,cmd,ls)),2)
  for key,val in [('exit',1),('batch',32),('source_binary_sha256','bad'),('input_sha256','bad'),('lease_sha256','b'*64),('stderr_sha256','bad')]:
   with self.assertRaises(ValueError):q.raw_batch(encode(dict(z,**{key:val})),0,jobs,cmd,ls)
  partial=q.jl([fixture(OPEN)])
  with self.assertRaises(ValueError):q.raw_batch(encode(dict(z,stdout_utf8=partial.decode(),raw_stdout_sha256=q.digest(partial))),0,jobs,cmd,ls)
 def test_gzip_and_immutable_terminal_set(self):
  with self.assertRaises(ValueError):q.exact_raw(gzip.compress(b'{"x":1,"x":2}\n',compresslevel=1,mtime=0))
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);out=root/'raw';out.mkdir()
   names=q.BASE_FILES|{'RAW-000000.json.gz','LEASE-'+'a'*64+'.json'}
   for n in names:(out/n).write_text('synthetic')
   self.assertEqual(len(q.file_refs(root,out,2)),len(names))
   (out/'FROZEN-REQUESTS.jsonl').write_text('forbidden')
   with self.assertRaises(ValueError):q.file_refs(root,out,2)
   (out/'FROZEN-REQUESTS.jsonl').unlink();(out/'RAW-000000.json.gz').unlink()
   with self.assertRaises(ValueError):q.file_refs(root,out,2)
 def test_generation_lease_strict_stage(self):
  bind={'input':'f'*64};now=dt.datetime(2026,12,25,22,tzinfo=dt.timezone.utc)
  x=dict(schema='AG05_DIFF_QUARANTINE_ROOT_LEASE_V1',run=q.RUN,stage='raw_generate',lease_id='DOT-test',issued_utc=now.isoformat(),expires_utc=(now+dt.timedelta(seconds=100)).isoformat(),coordinator='Ram Dotman',exclusive_heavy=True,no_other_heavy_jobs=True,bindings=bind,raw_quarantine_only=True,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
  q.check_gen_lease(x,bind)
  with self.assertRaises(ValueError):q.check_gen_lease(dict(x,stage='raw_reconstruct'),bind)
  with self.assertRaises(ValueError):q.check_gen_lease(dict(x,training_authorized=True),bind)
 def test_planned_prefix_separate_legal_counts(self):
  keys,stats=q.replay_prefix_jobs([[7,OPEN[:11]],[8,OPEN]],7,9,{11:1,12:1});self.assertEqual(stats,dict(planned_jobs=2,planned_opening_plies=23,suffix_occurrences=5,length_counts={'11':1,'12':1}));self.assertEqual(len(keys),3)
  for rows in ([[7,OPEN],[7,OPEN[:11]]],[[7,OPEN],[9,OPEN[:11]]],[[7,['e2e5']+OPEN[1:]],[8,OPEN[:11]]]):
   with self.assertRaises(ValueError):q.replay_prefix_jobs(rows,7,9,{11:1,12:1})
 def test_partial_policy_requirement_not_claim(self):
  bind={k:'a'*64 for k in ('historical_inventory_sha256','complete_gen17_manifest_sha256','partial_gen17_manifest_sha256','gen17_partition_metadata_sha256')};p=q.policy_document(bind)
  self.assertTrue(p['all_planned_job_prefixes_pre_source_exclusion_required']);self.assertFalse(p['source_generation_authorized']);self.assertFalse(p['planned_attempts_terminal_complete']);self.assertEqual(len(p['missing_report_and_complete_paths']),6)
  with self.assertRaises(ValueError):q.policy_document(dict(bind,extra='b'*64))
 def test_strict_path_metadata_classifications(self):
  raw={'job':('a'*64,2),'report':('b'*64,0),'other.pgn':('c'*64,9)};sc={'s':set(raw)};mandatory=set(raw)
  def ck(name,role):
   h,n=raw[name];c=dict(role=role,scope='s',sha256=h,bytes=n);q.check_class(c,role,{'job'},{'report'},{'other.pgn'},mandatory,raw,sc,name,{})
  ck('job','REPLAY_REQUIRED');ck('report','SUPPORT_METADATA');ck('other.pgn','PREFIX_PROOF_REQUIRED')
  for name,role in [('job','SUPPORT_METADATA'),('job','ALIAS_PROOF_REQUIRED'),('report','REPLAY_REQUIRED'),('other.pgn','SUPPORT_METADATA')]:
   with self.assertRaises(ValueError):ck(name,role)
 def test_broad_discovery_and_own_output_exclusion(self):
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);a=root/'gen17-extra';a.mkdir();(a/'archive.zip').write_bytes(b'fake');(a/'positions.json').write_bytes(b'{}');(a/'notes.txt').write_bytes(b'not candidate')
   own=root/q.OUT;own.mkdir(parents=True);(own/'RAW-000000.json.gz').write_bytes(b'own source')
   self.assertEqual(q.broad_discover(root,set()),{'gen17-extra/archive.zip','gen17-extra/positions.json'})
 def test_broad_role_explicit_replay_and_typed_evidence(self):
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);f=root/'proof';source=root/'source';source.write_bytes(b'abc');h=q.sha(source);cls={'source':dict(role='NON_CHESS_METADATA',scope=None,sha256=h,bytes=3,reason='synth')}
   review=dict(broad_metadata_floor_sha256=q.BROAD_METADATA_SHA,role_delta_sha256=q.BROAD_ROLE_DELTA_SHA,broad_candidate_paths_sha256=q.BROAD_PATHS_SHA,broad_metadata_roles_reviewed=True,role_reclassification_proofs={})
   with self.assertRaises(ValueError):q.broad_role_evidence(root,review,cls,{'source':'REPLAY_REQUIRED'},set())
   with self.assertRaises(ValueError):q.broad_role_evidence(root,review,cls,{'source':'PREFIX_PROOF_REQUIRED'},set())
   doc=dict(schema='AG07_QUARANTINE_ROLE_PROOF_V1',agent='AG07',source_run=q.RUN,path='source',actual_file_sha256=h,actual_file_bytes=3,proposed_role='REVIEW_REQUIRED',final_role='NON_CHESS_METADATA',reason='synthetic role fixture only',substantive_schema_or_provenance_reviewed=True,underlying_path_references_or_unknowns_retained=True,global_historical_clearance=False,schema_summary='synthetic',evidence=[dict(path='source',sha256=h,bytes=3,relation='TYPED_SCHEMA_EVIDENCE')],unknown_path_gaps=[])
   def put(x):
    f.write_bytes(q.canon(x)+b'\n');review['role_reclassification_proofs']={'source':dict(path='proof',sha256=q.sha(f),bytes=f.stat().st_size)}
   put(doc);q.broad_role_evidence(root,review,cls,{'source':'REVIEW_REQUIRED'},set())
   for bad in (dict(doc,evidence=[],unknown_path_gaps=['unknown']),dict(doc,evidence=[dict(doc['evidence'][0],sha256='0'*64)]),dict(doc,schema_summary='')):
    put(bad)
    with self.assertRaises(ValueError):q.broad_role_evidence(root,review,cls,{'source':'REVIEW_REQUIRED'},set())
 def test_additive_forced_prior_gap_exact(self):
  with tempfile.TemporaryDirectory()as d:
   root=pathlib.Path(d);f=root/'proof';source=root/'source';source.write_bytes(b'abc');h=q.sha(source);cls={'source':dict(role='PREFIX_PROOF_REQUIRED',scope='s',sha256=h,bytes=3)}
   review=dict(broad_metadata_floor_sha256=q.BROAD_METADATA_SHA,role_delta_sha256=q.BROAD_ROLE_DELTA_SHA,broad_candidate_paths_sha256=q.BROAD_PATHS_SHA,broad_metadata_roles_reviewed=True,role_reclassification_proofs={})
   roles={'source':'PREFIX_PROOF_REQUIRED'};gap={'source':['old exact missing path']}
   with self.assertRaises(ValueError):q.broad_role_evidence(root,review,cls,roles,set(),prior_gaps=gap)
   doc=dict(schema='AG07_QUARANTINE_ROLE_PROOF_V1',agent='AG07',source_run=q.RUN,path='source',actual_file_sha256=h,actual_file_bytes=3,proposed_role='PREFIX_PROOF_REQUIRED',final_role='PREFIX_PROOF_REQUIRED',reason='synthetic only',substantive_schema_or_provenance_reviewed=True,underlying_path_references_or_unknowns_retained=True,global_historical_clearance=False,schema_summary='synthetic',evidence=[],unknown_path_gaps=gap['source'],prior_gap_obligations=gap['source'],prior_gap_disposition={gap['source'][0]:'UNKNOWN_RETAINED'})
   def put(x):
    f.write_bytes(q.canon(x)+b'\n');review['role_reclassification_proofs']={'source':dict(path='proof',sha256=q.sha(f),bytes=f.stat().st_size)}
   put(doc);q.broad_role_evidence(root,review,cls,roles,set(),prior_gaps=gap)
   for bad in (dict(doc,prior_gap_obligations=[]),dict(doc,unknown_path_gaps=['different missing path']),dict(doc,prior_gap_disposition={gap['source'][0]:'LEGAL_REPLAY_PASS'}),dict(doc,prior_gap_disposition={gap['source'][0]:'BYTE_LINK_VERIFIED_LEGAL_REPLAY_PENDING'})):
    put(bad)
    with self.assertRaises(ValueError):q.broad_role_evidence(root,review,cls,roles,set(),prior_gaps=gap)
if __name__=='__main__':unittest.main(verbosity=2)
