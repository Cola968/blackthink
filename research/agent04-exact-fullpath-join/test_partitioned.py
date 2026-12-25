#!/usr/bin/env python3
"""Synthetic only: partition-aware complete + partial typed receipts and collision union."""
import copy,gzip,pathlib,random,sys,tempfile,time
import chess
from opening_keys import canonical
import pathjoin_stream as base
import partial_pathjoin as partial
import partitioned_complete as complete
from partition_union import pair_union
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
cs=[game(88,60),a,game(90,60),game(100,50)];other=game(333,30);mate=['f2f3','e7e5','g2g4','d8h4']
def worker(i,ms,over='ply-limit'):return dict(engine='synthetic',index=i,moves=ms,over=over,samples=[],stats={})
def jl(q):return b''.join(base.canon(x)+b'\n'for x in q)
def build(root,scenario='ok'):
 root=P(root);pdir=root/'gen17-night'/'shard-partial-fixture';pdir.mkdir(parents=True)
 cdir=root/'gen17-night'/'shard-complete-fixture';cdir.mkdir(parents=True)
 n=root/'candidate';n.mkdir()
 def put(p,bs):
  f=root/p;f.write_bytes(bs);return dict(path=p,sha256=base.sha(bs),bytes=len(bs))
 seed=9000
 jobs=put('candidate/JOBS.jsonl',jl([dict(index=seed+i,moves_uci=m[:12])for i,m in enumerate(cs)]))
 gs=jl([worker(seed+i,m)for i,m in enumerate(cs)])
 raw=put('candidate/RAW-000000.json.gz',gzip.compress(base.canon(dict(batch=0,exit=0,stdout_utf8=gs.decode(),raw_stdout_sha256=base.sha(gs)))+b'\n',mtime=0))
 cm=dict(schema='AG05_DIFF_QUARANTINE_RAW_TERMINAL_MANIFEST_V1',run='SYNTHETIC',source_scope='RAW_QUARANTINE_ONLY',seed_start=seed,seed_end_exclusive=seed+len(cs),attempts=len(cs),raw_batch_size=32,raw_batch_count=1,files=[jobs,raw],raw_paths_all_attempted_including_rejected_censored=True,no_selection=True,no_labels=True,source_gate_approved=False,global_historical_clearance=False,training_authorized=False,producer_terminal_receipt_sha256='1'*64,independently_verified_terminal_receipt_sha256='2'*64)
 pp=str(pdir.relative_to(root))+'/'
 planned=[[103,other[:12]],[100,cs[0][:12]],[102,cs[2][:12]],[101,h[:12]]]
 pj=put(pp+'jobs.json',base.canon(planned));w0=put(pp+'worker0.jsonl',jl([worker(102,cs[2]),worker(101,h)]));w1=put(pp+'worker1.jsonl',b'');err=put(pp+'worker0.stderr',b'')
 pm=dict(schema=partial.PARTIAL_SCHEMA,scope=partial.PARTIAL_SCOPE,shards=[dict(directory=str(pdir.relative_to(root)),seed_start=100,seed_end_exclusive=104,planned_jobs=4,worker_names=['worker0.jsonl','worker1.jsonl'],missing_report=True,missing_games_complete=True)],files=sorted([pj,w0,w1],key=lambda q:q['path']),nonpath_files=[err],planned_attempts_are_not_actual_attempts=True,unknown_historical_gaps_retained=True,global_historical_clearance=False)
 cp=str(cdir.relative_to(root))+'/'
 cj=put(cp+'jobs.json',base.canon([[200,cs[3][:12]],[201,mate]]))
 rows=[worker(201,mate,'checkmate'),worker(200,cs[3])]
 if scenario=='missing_worker':rows.pop()
 if scenario=='duplicate_worker':rows[1]['index']=201
 if scenario=='wrong_prefix':rows[1]['moves']=other
 if scenario=='illegal_worker':rows[1]['moves']=cs[3][:12]+['e1e8']
 cw=put(cp+'worker0.jsonl',jl(rows))
 complete_rows=[dict(seed=201,moves=mate,result='0-1',termination='checkmate')]
 if scenario=='missing_complete':complete_rows=[]
 if scenario=='wrong_complete':complete_rows[0]['moves']=cs[3]
 cc=put(cp+'games-complete.jsonl',jl(complete_rows))
 cr=put(cp+'REPORT.json',base.canon(dict(seeds=[200,201],games_attempted=2,valid_complete_games=1,workers=1,config=['--max-plies','300'],files={P(x['path']).name:x['sha256']for x in (cj,cw,cc)})))
 hm=dict(schema='AG04_GEN17_WHOLEPATH_SCOPE_V1',scope='gen17-night/shard-*',historical_clearance=False,files=[cj,cw,cc,cr],counts=dict(shards=1,worker_files=1,attempts=2,complete=1))
 if scenario=='extra_unclassified':
  q=root/'gen17-night'/'shard-extra';q.mkdir();(q/'worker9.jsonl').write_bytes(b'')
 if scenario=='changed_worker':(root/cw['path']).write_bytes((root/cw['path']).read_bytes().replace(b'synthetic',b'Synthetic',1))
 return cm,hm,pm
def b(q):return base.canon(q)+b'\n'
def authority(r,lease):
 rb=b(r);coord=dict(schema='RAM_GEN17_SCOPED_JOIN_TERMINAL_V1',source_run='SYNTHETIC',scope=r['scope'],producer_receipt_sha256=base.sha(rb),producer_exit=0,no_active_join_process=True,exclusive_verify_lease=lease)
 independent=dict(schema='AG07_GEN17_SCOPED_JOIN_INDEPENDENT_V1',agent='AG07',source_run='SYNTHETIC',scope=r['scope'],producer_receipt_sha256=base.sha(rb),coordinator_terminal_receipt_sha256=base.sha(b(coord)),candidate_manifest_canonical_sha256=r['candidate_manifest_canonical_sha256'],collision_set_sha256=r['collision_set_sha256'],blocked_candidate_ordinals=r['blocked_candidate_ordinals'],independent_replay=True,all_scoped_available_paths_replayed=True,exact_collision_set_equality=True,verifier_sha256='7'*64,exclusive_verification_lease=lease,global_historical_clearance=False,source_gate_approved=False,labels_authorized=False,training_authorized=False)
 return coord,independent
def union(root,c,hm,pm,cr,pr,mut=None):
 co,ci=authority(cr,'DOT-synthetic-complete');po,pi=authority(pr,'DOT-synthetic-partial')
 if mut=='bad_independent':ci['exact_collision_set_equality']=False
 if mut=='bad_ordinal_proof':pi['blocked_candidate_ordinals']=[]
 if mut=='bool_ordinal':pi['blocked_candidate_ordinals']=[False,True,2]
 if mut=='bad_exit':co['producer_exit']=False;ci['coordinator_terminal_receipt_sha256']=base.sha(b(co))
 if mut=='same_lease':po,pi=authority(pr,'DOT-synthetic-complete')
 return pair_union(root,c,hm,pm,b(cr),b(pr),b(co),b(po),b(ci),b(pi))
with tempfile.TemporaryDirectory()as d:
 c,hm,pm=build(d)
 cr=complete.run(d,binary,c,hm,pm,time.monotonic()+10)
 pr=partial.run(d,binary,c,hm,pm,time.monotonic()+10)
 assert cr['blocked_candidate_ordinals']==[3] and pr['blocked_candidate_ordinals']==[0,1,2]
 assert cr['historical_replay_totals']['rows']==3 and cr['partial_scope_replayed']is False
 assert cr['history_counts']['complete']==1
 # Original standalone gate still rejects unclassified extra partial files.
 try:base.scope_refs(P(d),hm,False)
 except ValueError:pass
 else:raise AssertionError('original standalone weakened')
 r=union(d,c,hm,pm,cr,pr)
 assert r['blocked_candidate_ordinals']==[0,1,2,3]and r['partial_scope_missing_worker_game_indices']==[100,103]and r['all_prior_coverage_complete']is False and r['global_historical_clearance']is False
 def keys(ms):
  B=chess.Board();z=set()
  for j,u in enumerate(ms,1):
   B.push_uci(u)
   if j>=10:z.add(canonical(B))
  return z
 comp=keys(cs[3])|keys(mate)
 part=set().union(*(keys(m)for m in (other[:12],cs[0][:12],cs[2][:12],h[:12],cs[2],h)))
 assert [j for j,m in enumerate(cs)if keys(m)&comp]==cr['blocked_candidate_ordinals']
 assert [j for j,m in enumerate(cs)if keys(m)&(comp|part)]==r['blocked_candidate_ordinals']
 print('PASS complete+partial exact independent canonical scopes, original standalone BLOCK, both typed receipts union [0,1,2,3]; missing suffix unknown retained')
 for s in ('bad_independent','bad_ordinal_proof','bool_ordinal','bad_exit','same_lease'):
  try:union(d,c,hm,pm,cr,pr,s)
  except ValueError:print('BLOCK typed authority',s)
  else:raise AssertionError(s)
 for scope,key,val in [('complete','schema',pr['schema']),('partial','schema',cr['schema']),('complete','global_historical_clearance',True),('complete','candidate_terminal_receipt_sha256','0'*64),('complete','historical_raw_files',[]),('partial','missing_worker_game_count',0),('partial','first_exact_witnesses',[]),('partial','collision_set_sha256','0'*64),('complete','complete_pair_union_authorized',True),('complete','actual_production_scope',True)]:
  cc,pp=copy.deepcopy((cr,pr));{'complete':cc,'partial':pp}[scope][key]=val
  try:union(d,c,hm,pm,cc,pp)
  except ValueError:print('BLOCK typed receipt',scope,key)
  else:raise AssertionError((scope,key))
bad=['missing_worker','duplicate_worker','wrong_prefix','illegal_worker','missing_complete','wrong_complete','extra_unclassified','changed_worker']
for s in bad:
 with tempfile.TemporaryDirectory()as d:
  c,hm,pm=build(d,s)
  try:complete.run(d,binary,c,hm,pm,time.monotonic()+10)
  except (ValueError,BrokenPipeError,UnicodeError,EOFError)as e:print('BLOCK complete scope',s,str(e)[:90])
  else:raise AssertionError(s)
with tempfile.TemporaryDirectory()as d:
 c,hm,pm=build(d)
 try:complete.run(d,binary,c,hm,pm,time.monotonic()-1)
 except ValueError:print('BLOCK expired complete deadline')
 else:raise AssertionError('expired')
print('Synthetic partitioned complete + typed pair union positive 1; negatives 24/24')
# Pure production-proof helper tests using tiny synthetic bytes, not actual manifests/leases.
from partition_union import outer_binding,check_actual_scope_bindings,hash_revalidate,union_lease,UNION_SCOPE
import datetime,os
with tempfile.TemporaryDirectory()as d:
 root=P(d)
 def put(name,data):
  f=root/name;f.write_bytes(data);return dict(path=name,sha256=base.sha(data),bytes=len(data))
 cm={'synthetic':'complete'};pm={'synthetic':'partial'}
 cf=put('complete.json',b(cm));pf=put('partial.json',b(pm))
 outer=dict(schema='AG04_QUARANTINE_HISTORICAL_INVENTORY_V1',source_run=base.RUN,available_scopes_inventory_complete=True,independent_inventory_review_agent='AG07',unknown_historical_gaps_retained=True,global_historical_clearance=False,full_path_join_completed=False,scope_manifests=[dict(cf,scope='gen17-night/shard-*'),dict(pf,scope=partial.PARTIAL_SCOPE)])
 ob=b(outer);prior=put('prior.json',b({'inventory':{'inventory_sha256':base.sha(ob)}}))
 meta=dict(contract={'bindings':{'historical_inventory_sha256':base.sha(ob)}},byname={'PRIOR-KNOWN-MANIFEST.json':prior})
 pins=outer_binding(root,meta,ob,cm,pm)
 sp,si,sc,cb=b({'p':'synthetic'}),b({'i':'synthetic'}),b({'c':'synthetic'}),b({'candidate':'synthetic'})
 actual_scope=dict(complete_manifest_sha256=cf['sha256'],partial_manifest_sha256=pf['sha256'],candidate_manifest_sha256=base.sha(cb),producer_terminal_sha256=base.sha(sp),independent_terminal_sha256=base.sha(si),coordinator_terminal_sha256=base.sha(sc))
 assert check_actual_scope_bindings(actual_scope,actual_scope,pins,sp,si,sc,cb)==actual_scope
 for kind in ('wrong_outer','wrong_prior','wrong_scope_sha','different_scoped_input'):
  mm=copy.deepcopy(meta);oo=ob;xx=copy.deepcopy(actual_scope)
  if kind=='wrong_outer':mm['contract']['bindings']['historical_inventory_sha256']='0'*64
  if kind=='wrong_prior':
   data=(root/'prior.json').read_bytes();(root/'prior.json').write_bytes(data.replace(b'a',b'b',1))
  if kind=='wrong_scope_sha':(root/'partial.json').write_bytes(b({'synthetic':'changed'}))
  if kind=='different_scoped_input':xx['complete_manifest_sha256']='0'*64
  try:
   if kind=='different_scoped_input':check_actual_scope_bindings(actual_scope,xx,pins,sp,si,sc,cb)
   else:outer_binding(root,mm,oo,cm,pm)
  except ValueError:print('BLOCK actual outer/input binding',kind)
  else:raise AssertionError(kind)
  if kind=='wrong_prior':(root/'prior.json').write_bytes(data)
  if kind=='wrong_scope_sha':(root/'partial.json').write_bytes(b(pm))
 # Hash-only final scope revalidation finds same-size mutation without replay.
 ref=put('old-raw.jsonl',b'{"raw":"synthetic"}\n')
 expires=datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(seconds=10)
 assert hash_revalidate(root,{ref['path']:ref},time.monotonic()+5,expires)['all_scoped_actual_sha256_revalidated'] is True
 (root/ref['path']).write_bytes(b'{"raw":"Synthetic"}\n')
 try:hash_revalidate(root,{ref['path']:ref},time.monotonic()+5,expires)
 except ValueError:print('BLOCK union same-size historical bytes changed')
 else:raise AssertionError('history same-size')
 print('PASS synthetic source CONTRACT+prior outer inventory binding and hash-only scope revalidation')
 # Exact future union lease/review schema helper; no authority created outside /tmp.
 hashes={'fixture_sha256':'5'*64};now=datetime.datetime.now(datetime.timezone.utc)
 review=dict(schema='AG07_GEN17_PARTITION_UNION_REVIEW_V1',agent='AG07',source_run='SYNTHETIC',scope=UNION_SCOPE,typed_scope_receipts_validated=True,actual_source_outer_inventory_binding_validated=True,scoped_historical_sha_revalidation_authorized=True,source_gate_approved=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,**hashes)
 lease=dict(schema='RAM_GEN17_PARTITION_UNION_HASH_LEASE_V1',source_run='SYNTHETIC',scope=UNION_SCOPE,review_sha256=base.sha(b(review)),issued_utc=now.isoformat(),expires_utc=(now+datetime.timedelta(seconds=30)).isoformat(),cpu_core=min(os.sched_getaffinity(0)),exclusive=True,root_approved=True,labels_authorized=False,training_authorized=False)
 union_lease('SYNTHETIC',hashes,b(review),b(lease))
 bad=dict(lease,expires_utc=(now-datetime.timedelta(seconds=1)).isoformat())
 try:union_lease('SYNTHETIC',hashes,b(review),b(bad))
 except ValueError:print('BLOCK expired union hash lease')
 else:raise AssertionError('expiry')
 print('PASS exact typed union hash-only separate lease helper')
print('Synthetic typed partition scope + proof helpers total positives 3; negatives 30/30')
