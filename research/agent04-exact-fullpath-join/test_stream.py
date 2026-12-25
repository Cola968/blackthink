#!/usr/bin/env python3
"""All temporary data synthetically generated, no real historical data."""
import copy,gzip,hashlib,json,pathlib,random,subprocess,sys,tempfile,time
import chess
from pathjoin_stream import run,sha,canon
binary=pathlib.Path(sys.argv[1]).resolve()
def game(seed,length):
 b=chess.Board();r=random.Random(seed);ret=[]
 for _ in range(length):
  legal=sorted(b.legal_moves,key=lambda m:m.uci())
  if not legal or b.is_game_over():break
  m=r.choice(legal);ret.append(m.uci());b.push(m)
 return ret
def pawns(w,b):return [u for k,l in zip(w,b) for u in(k+'2'+k+'3',l+'7'+l+'6')]
a=pawns('abcdefgh','abcdefgh');h=pawns('dceafhgb','bdcefgah')
cs=[a,game(88,60),game(90,60),game(100,50)]
old=[h,cs[1],['f2f3','e7e5','g2g4','d8h4']]
def worker(i,ms,over='ply-limit'):return dict(engine='synthetic',index=i,moves=ms,over=over,samples=[],stats={})
def jl(q):return b''.join(canon(x)+b'\n'for x in q)
def build(root,scenario='ok'):
 root=pathlib.Path(root);d=root/'candidate';d.mkdir()
 olddir=root/'gen17-night'/'shard-100-3-20000';olddir.mkdir(parents=True)
 def put(p,b):
  f=root/p; f.write_bytes(b);return dict(path=p,sha256=sha(b),bytes=len(b))
 cseed=9000
 jobs=put('candidate/JOBS.jsonl',jl([dict(index=cseed+i,moves_uci=m[:12])for i,m in enumerate(cs)]))
 gs=jl([worker(cseed+i,m)for i,m in enumerate(cs)])
 raw=put('candidate/RAW-000000.json.gz',gzip.compress(canon(dict(batch=0,exit=0,stdout_utf8=gs.decode(),raw_stdout_sha256=sha(gs)))+b'\n',mtime=0))
 cm=dict(schema='AG05_DIFF_QUARANTINE_RAW_TERMINAL_MANIFEST_V1',run='SYNTHETIC',source_scope='RAW_QUARANTINE_ONLY',seed_start=cseed,seed_end_exclusive=cseed+len(cs),attempts=len(cs),raw_batch_size=32,raw_batch_count=1,files=[jobs,raw],raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,global_historical_clearance=False,training_authorized=False,producer_terminal_receipt_sha256='1'*64,independently_verified_terminal_receipt_sha256='2'*64)
 prefix=str(olddir.relative_to(root))+'/'
 job=put(prefix+'jobs.json',canon([[100+i,m[:min(12,len(m))]]for i,m in enumerate(old)]))
 gs=[worker(100+i,m,'checkmate'if i==2 else 'ply-limit')for i,m in enumerate(old)]
 if scenario=='illegal':
  gs[0]['moves']=gs[0]['moves'][:12]+['e1e8'] # wrong legal path after correct job prefix
 if scenario=='missing_seed':gs.pop(1)
 if scenario=='duplicate_seed':gs[1]['index']=gs[0]['index']
 w=put(prefix+'worker0.jsonl',jl(gs))
 c=put(prefix+'games-complete.jsonl',jl([dict(seed=102,moves=old[2],result='0-1',termination='checkmate')])if scenario!='missing_complete' else b'')
 report=put(prefix+'REPORT.json',canon(dict(seeds=[100,102],games_attempted=3,valid_complete_games=1,workers=1,config=['--max-plies','300'],files={pathlib.Path(x['path']).name:x['sha256']for x in (job,w,c)})))
 hm=dict(schema='AG04_GEN17_WHOLEPATH_SCOPE_V1',scope='gen17-night/shard-*',historical_clearance=False,files=[job,w,c,report],counts=dict(shards=1,worker_files=1,attempts=3,complete=1))
 if scenario=='extra_raw': (olddir/'worker9.jsonl').write_bytes(b'')
 if scenario=='extra_reportless':
  p=root/'gen17-night'/'shard-unreported';p.mkdir();(p/'worker0.jsonl').write_bytes(b'')
 if scenario=='tampered': (root/w['path']).write_bytes((root/w['path']).read_bytes().replace(b'synthetic',b'Synthetic',1))
 if scenario=='already_frozen': (d/'FROZEN-REQUESTS.jsonl').write_bytes(b'')
 if scenario=='truncated': (root/w['path']).write_bytes((root/w['path']).read_bytes()[:-1])
 if scenario=='candidate_sha':cm['files'][1]['sha256']='3'*64
 return cm,hm
def check(scenario):
 with tempfile.TemporaryDirectory()as d:
  cm,hm=build(d,scenario)
  return run(d,binary,cm,hm,time.monotonic()+10)
r=check('ok')
assert r['all_scoped_historical_paths_replayed'] and not r['global_historical_clearance'] and not r['labels_authorized'] and not r['training_authorized'] and not r['actual_production_scope']
assert r['blocked_game_indices']==[9000,9001] and r['blocked_candidate_ordinals']==[0,1]
assert r['first_exact_witnesses'][0]['candidate_ply']==15
assert r['historical_replay_totals']['rows']==4 and r['historical_replay_totals']['files']==2
assert len(r['historical_metadata_files'])==2 and len(r['historical_raw_files'])==2
print('Synthetic exact join 1/1; 4 candidate /3 historic attempts +1 complete duplicate, late witness 15, blocks whole two candidates; scope-only')
bad=['illegal','missing_seed','duplicate_seed','missing_complete','extra_raw','extra_reportless','tampered','already_frozen','truncated','candidate_sha']
for s in bad:
 try:check(s)
 except (ValueError,BrokenPipeError,UnicodeError,EOFError) as e:
  print('BLOCK',s,str(e)[:110])
 else:raise AssertionError(s+' unexpectedly accepted')
print('Synthetic wrapper negative',len(bad),'/',len(bad),sep='')
