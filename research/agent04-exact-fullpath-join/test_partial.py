#!/usr/bin/env python3
"""Synthetic only; exact partial available raw + all planned job openings join."""
import copy,gzip,pathlib,random,sys,tempfile,time
import chess
from opening_keys import canonical
import pathjoin_stream as base
from partial_pathjoin import run,PARTIAL_SCHEMA,PARTIAL_SCOPE,partition_metadata
P=pathlib.Path
binary=P(sys.argv[1]).resolve()
def game(seed,length):
 b=chess.Board();r=random.Random(seed);ret=[]
 for _ in range(length):
  legal=sorted(b.legal_moves,key=lambda m:m.uci())
  if not legal or b.is_game_over():break
  m=r.choice(legal);ret.append(m.uci());b.push(m)
 return ret
def pawns(w,b):return [u for k,l in zip(w,b) for u in(k+'2'+k+'3',l+'7'+l+'6')]
a=pawns('abcdefgh','abcdefgh');h=pawns('dceafhgb','bdcefgah')
cs=[game(88,60),a,game(90,60),game(100,50)]
other=game(333,30)
def worker(i,ms,over='ply-limit'):return dict(engine='synthetic',index=i,moves=ms,over=over,samples=[],stats={})
def jl(q):return b''.join(base.canon(x)+b'\n'for x in q)
def build(root,scenario='ok'):
 root=P(root);pdir=root/'gen17-night'/'shard-partial-fixture';pdir.mkdir(parents=True)
 cdir=root/'gen17-night'/'shard-complete-fixture';cdir.mkdir(parents=True)
 n=root/'candidate';n.mkdir()
 def put(p,bs):
  f=root/p;f.write_bytes(bs);return dict(path=p,sha256=base.sha(bs),bytes=len(bs))
 seed=100 if scenario=='candidate_overlap'else 9000
 jobs=put('candidate/JOBS.jsonl',jl([dict(index=seed+i,moves_uci=m[:12])for i,m in enumerate(cs)]))
 gs=jl([worker(seed+i,m)for i,m in enumerate(cs)])
 raw=put('candidate/RAW-000000.json.gz',gzip.compress(base.canon(dict(batch=0,exit=0,stdout_utf8=gs.decode(),raw_stdout_sha256=base.sha(gs)))+b'\n',mtime=0))
 cm=dict(schema='AG05_DIFF_QUARANTINE_RAW_TERMINAL_MANIFEST_V1',run='SYNTHETIC',source_scope='RAW_QUARANTINE_ONLY',seed_start=seed,seed_end_exclusive=seed+len(cs),attempts=len(cs),raw_batch_size=32,raw_batch_count=1,files=[jobs,raw],raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,global_historical_clearance=False,training_authorized=False,producer_terminal_receipt_sha256='1'*64,independently_verified_terminal_receipt_sha256='2'*64)
 pp=str(pdir.relative_to(root))+'/'
 planned=[[103,other[:12]],[100,cs[0][:12]],[102,cs[2][:12]],[101,h[:12]]]
 if scenario=='missing_job':planned.pop()
 if scenario=='duplicate_job':planned[0][0]=100
 if scenario=='illegal_job':planned[0][1][0]='e2e5'
 pj=put(pp+'jobs.json',base.canon(planned))
 rows=[worker(102,cs[2]),worker(101,h)]
 if scenario=='out_of_range':rows[0]['index']=104
 if scenario=='wrong_prefix':rows[0]['moves']=other
 if scenario=='illegal_worker':rows[0]['moves']=cs[2][:12]+['e1e8']
 w0bytes=jl(rows)
 if scenario=='truncated':w0bytes=w0bytes[:-1]
 if scenario=='malformed':w0bytes=b'{bad}\n'+w0bytes
 w0=put(pp+'worker0.jsonl',w0bytes)
 w1=put(pp+'worker1.jsonl',jl([worker(101,h)])if scenario=='duplicate_worker'else b'')
 err=put(pp+'worker0.stderr',b'')
 pm=dict(schema=PARTIAL_SCHEMA,scope=PARTIAL_SCOPE,shards=[dict(directory=str(pdir.relative_to(root)),seed_start=100,seed_end_exclusive=104,planned_jobs=4,worker_names=['worker0.jsonl','worker1.jsonl'],missing_report=True,missing_games_complete=True)],files=sorted([pj,w0,w1],key=lambda q:q['path']),nonpath_files=[err],planned_attempts_are_not_actual_attempts=True,unknown_historical_gaps_retained=True,global_historical_clearance=False)
 cp=str(cdir.relative_to(root))+'/'
 cid=100 if scenario=='cross_scope_overlap'else 200
 cj=put(cp+'jobs.json',base.canon([[cid,cs[3][:12]]]))
 cw=put(cp+'worker0.jsonl',jl([worker(cid,cs[3])]))
 cc=put(cp+'games-complete.jsonl',b'')
 cr=put(cp+'REPORT.json',base.canon(dict(seeds=[cid,cid],games_attempted=1,valid_complete_games=0,workers=1,config=['--max-plies','300'],files={P(x['path']).name:x['sha256']for x in (cj,cw,cc)})))
 hm=dict(schema='AG04_GEN17_WHOLEPATH_SCOPE_V1',scope='gen17-night/shard-*',historical_clearance=False,files=[cj,cw,cc,cr],counts=dict(shards=1,worker_files=1,attempts=1,complete=0))
 if scenario=='extra_worker':(pdir/'worker9.jsonl').write_bytes(b'')
 if scenario=='extra_report':(pdir/'REPORT.json').write_bytes(b'{}')
 if scenario=='extra_nonpath':(pdir/'unknown.txt').write_bytes(b'')
 if scenario=='missing_worker':(pdir/'worker1.jsonl').unlink()
 if scenario=='changed_worker':(pdir/'worker0.jsonl').write_bytes(w0bytes.replace(b'synthetic',b'Synthetic',1))
 if scenario=='changed_stderr':(pdir/'worker0.stderr').write_bytes(b'changed')
 if scenario=='jobs_only':
  z=root/'gen17-night'/'shard-unclassified';z.mkdir();(z/'jobs.json').write_bytes(b'[]')
 if scenario=='false_complete':pm['planned_attempts_terminal_complete']=True
 return cm,hm,pm
def check(scenario,expired=False):
 with tempfile.TemporaryDirectory()as d:
  cm,hm,pm=build(d,scenario)
  return run(d,binary,cm,hm,pm,time.monotonic()+(-1 if expired else 10))
r=check('ok')
assert r['all_available_scoped_raw_replayed'] and r['all_scoped_available_job_openings_replayed'] and not r['planned_attempts_terminal_complete'] and not r['complete_report_scope_replayed'] and not r['global_historical_clearance'] and not r['source_gate_approved'] and not r['training_authorized']
assert r['planned_job_openings_replayed']==4 and r['actual_available_worker_rows_replayed']==2 and r['missing_worker_game_indices']==[100,103]
assert r['blocked_candidate_ordinals']==[0,1,2],r['blocked_candidate_ordinals']
assert r['collision_set_sha256']==base.sha(base.canon([0,1,2])+b'\n')
w={x['candidate_ordinal']:x for x in r['first_exact_witnesses']}
assert w[0]['historical_game_index']==100 and w[0]['historical_path_kind']=='planned_job_opening'
assert w[1]['historical_game_index']==101 and w[1]['historical_path_kind']=='partial_worker_available_raw' and w[1]['candidate_ply']==15
assert r['partial_replay_totals']['rows']==6 and r['partial_replay_totals']['files']==3
assert r['planned_job_opening_plies_replayed']==48 and r['actual_available_worker_plies_replayed']==len(cs[2])+len(h)
assert r['partial_replay_totals']['plies']==r['planned_job_opening_plies_replayed']+r['actual_available_worker_plies_replayed']
assert r['planned_job_opening_scope_path_plies']==12 and r['missing_worker_suffixes_unavailable'] is True
assert len(r['partition_metadata']['alias_classification']['same_frozen_sha_size_alias_groups'])>0
# Independently compute exact semantic join. Complete scope deliberately includes candidate 3 but is NOT replayed here.
def keys(ms):
 b=chess.Board();ret=set()
 for j,u in enumerate(ms,1):
  b.push_uci(u)
  if j>=10:ret.add(canonical(b))
 return ret
old=set().union(*(keys(m)for m in (other[:12],cs[0][:12],cs[2][:12],h[:12],cs[2],h)))
assert [j for j,m in enumerate(cs)if keys(m)&old]==r['blocked_candidate_ordinals']
print('PASS partial scoped native exact + independent canonical join; planned openings 4 actual worker 2 missing [100,103]; job-missing witness100 and late raw ply15; complete-only candidate3 correctly not blocked in partial receipt')
bad=['duplicate_worker','out_of_range','wrong_prefix','illegal_worker','truncated','malformed','missing_job','duplicate_job','illegal_job','extra_worker','extra_report','extra_nonpath','missing_worker','changed_worker','changed_stderr','cross_scope_overlap','jobs_only','candidate_overlap','false_complete']
for s in bad:
 try:check(s)
 except (ValueError,BrokenPipeError,UnicodeError,EOFError)as e:print('BLOCK',s,str(e)[:110])
 else:raise AssertionError(s+' unexpectedly accepted')
try:check('ok',expired=True)
except ValueError:print('BLOCK expired partial deadline')
else:raise AssertionError('expired')
print('Synthetic partial exact positive 1; negatives 20/20')
