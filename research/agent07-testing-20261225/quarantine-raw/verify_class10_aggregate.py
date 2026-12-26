#!/usr/bin/env python3
"""Metadata-only independent audit of durable E130 waves; never opens game/archive files."""
import argparse,datetime as dt,hashlib,json,math,os,pathlib,re,stat
P=pathlib.Path
PLAN='cbd55dfcd61fd04c42987c7f1736a6e2a7c8042b89785ce10ef5297570847389'
PREVIOUS='7bc770b63d1e6d9835fe5de281e0c25cecda0119eb8cb3d3304d71b771875401'
FIRST_PROD='af63ded52e7ed0d11ed36c6c04da0517319e5ce21e98363f761947d3ddb91668'
FIRST_IND='88f0bfa71f72f376ccd68f61eeb71162257f9298262a9df8e05eddcd2ab88e31'
CONTROLLER='4b17ed366ff9659ee748c64c68180cd5da08cb406816bd55ec5a7bc91219b578'
STATIC_REVIEW='d14db6608fe0133b2c9cdf40f787771a8e7ffb741f3a42ffcaa0562878c8d2c0'
GRANT='ad41164f776bd1f71ad6d3c8f42de92eea8ff6a69933ca4414799dc26a96606e'
START='31ec2cafdfdc02228497dc4a716fe9ac41cb7a9a52e175aeca6e04d5fae2abe5'
FIRST='6b77a5a974e9d091012feb023e70429553ccfb457e86dfc56934eae4459c4035'
PROD='384c0f710b81b668e822db3a5a2df77ca283fcbbc433afaa2809e2263cc02fbb'
IND='564dcda718362ef36dbcca518c2e6e4106da846dfe6d17ddd0f3309bea6c5802'
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='GEN17_REALIZED_SCOUT_V2_CLASS10_ALL164'
METRICS=('actual_worker_attempts_replayed','actual_gameplay_accepted','actual_accepted_with_gameplay','actual_gameplay_plies','actual_opening_only_rejected','actual_gameplay_unresolved','actual_complete_paths_replayed','actual_planned_openings_regenerated','worker_path_plies','accepted_worker_path_plies','rejected_opening_path_plies','complete_duplicate_path_plies','worker_sample_rows','terminal_sample_rows','teacher_game_move_disagreements','reported_teacher_nodes','reported_game_nodes','reported_scout_nodes','retained_rows_linked','excluded_rows_linked')
RELATE=dict(attempts='actual_worker_attempts_replayed',accepted='actual_gameplay_accepted',opening_rejected='actual_opening_only_rejected',complete='actual_complete_paths_replayed',unresolved='actual_gameplay_unresolved',terminal_sample_rows='terminal_sample_rows',retained='retained_rows_linked',expected_excluded='excluded_rows_linked')
FALSE=('scout_search_recomputed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized')
TRUE=('scout_bestmove_not_archived','opening_only_rejects_not_full_gameplay','separate_teacher_source_semantics_retained','no_alias_dedupe_authorized')
def need(x,msg):
 if not x:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def parse(b):
 def pairs(items):
  d={}
  for k,v in items:need(k not in d,'duplicate key');d[k]=v
  return d
 def reject(k):raise ValueError('nonfinite JSON')
 return json.loads(b,object_pairs_hook=pairs,parse_constant=reject)
def stamp(s):return s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns
def iso(s):
 x=dt.datetime.fromisoformat(s);need(x.utcoffset()==dt.timedelta(0),'UTC time');return x
class Metadata:
 def __init__(self,folder):self.folder=folder.resolve();self.seen={};self.bytes=0
 def read(self,name,cap=2**20,h=None):
  need(P(name).name==name and name not in ('.','..'),'exact basename only')
  p=self.folder/name;s=stamp(p.lstat());need(stat.S_ISREG(s[2]) and s[3]<=cap,'bounded regular metadata')
  fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
  with os.fdopen(fd,'rb')as f:
   need(stamp(os.fstat(f.fileno()))==s,'initial fd identity');b=f.read(cap+1);need(stamp(os.fstat(f.fileno()))==s,'fd drift')
  need(len(b)==s[3] and stamp(p.lstat())==s and (h is None or sha(b)==h),'exact metadata byte identity')
  need(self.seen.setdefault(name,s)==s,'prior metadata changed');self.bytes+=len(b);need(self.bytes<=32*2**20,'metadata cap')
  return b
 def doc(self,name,cap=2**20,h=None):
  b=self.read(name,cap,h);d=parse(b);need(canon(d)==b,'canonical JSON metadata');return d,b
 def terminal(self):
  need(all(stamp((self.folder/n).lstat())==s for n,s in self.seen.items()),'terminal metadata drift')
def pair_check(r,n,chunk,pred,grant,first,cpus):
 refs={};docs={};raws={}
 for arm,label,cap in [('producer','PRODUCER',512*1024),('independent','AG07',64*1024)]:
  stem=f'CLASS10-CHUNK-{n:03d}-{label}';row={};data={}
  for key,suffix in [('lease','-LEASE.json'),('receipt','.json'),('log','-LOG.txt'),('exit','-EXIT.txt'),('terminal','-TERMINAL.json')]:
   name=stem+suffix;b=r.read(name,cap if key=='receipt' else 64*1024);row[key]=dict(path=name,sha256=sha(b),bytes=len(b));data[key]=b
  l,p,t=(parse(data[k]) for k in ('lease','receipt','terminal'));need(all(canon(z)==data[k]for k,z in zip(('lease','receipt','terminal'),(l,p,t))),'canonical child metadata')
  bind=dict(scope=SCOPE,source_run=RUN,chunk_index=n,chunk_sha256=sha(canon(chunk)),first4_pair_sha256=FIRST,sequence_grant_sha256=GRANT,previous_receipt_chain_sha256=pred,plan_sha256=PLAN,class_plan_sha256=grant['class_plan_sha256'],class9_comparison_plan_sha256=PREVIOUS)
  need(all(l[k]==p[k]==v for k,v in bind.items()) and l['verifier_sha256']==p['verifier_sha256']==(PROD if arm=='producer' else IND),'scope and chain')
  need(type(l['cpu'])is int and l['cpu']==cpus[(n-1)%len(cpus)] and l['max_cpu_threads']==1 and l['exclusive_assigned_cpu']is True and l['max_sequence_cpu_threads']==4 and l['max_receipt_bytes']==cap and P(l['output_path']).resolve()==r.folder/(stem+'.json'),'exact child resources')
  lo,hi=iso(l['issued_utc']),iso(l['expires_utc']);st,en=iso(t['started_utc']),iso(t['ended_utc']);need(iso(grant['issued_utc'])<=lo<=st<=en<=hi<=iso(grant['expires_utc']) and 0<(hi-lo).total_seconds()<=900 and type(t['wall_s'])in (float,int)and math.isfinite(t['wall_s'])and 0<=t['wall_s']<=900,'actual terminal time bounds')
  need(t['schema']==('RAM_CLASS10_PRODUCER_TERMINAL_WITNESS_V1'if arm=='producer' else'RAM_CLASS10_AG07_TERMINAL_WITNESS_V1')and t['chunk_index']==n and t['sequence_grant_sha256']==GRANT and t['previous_receipt_chain_sha256']==pred and t['lease_sha256']==row['lease']['sha256']and t['receipt_sha256']==row['receipt']['sha256']and t['exit_sha256']==row['exit']['sha256']and t['log_sha256']==row['log']['sha256']and data['exit']==b'0\n'and type(t['actual_exit'])is int and t['actual_exit']==0 and type(t['actual_pid'])is int and t['actual_pid']>0 and t['actual_process_group']>0 and t['no_active_process_group']is True and t['zombie_members']==[] and t['terminal_block_reason']is None,'actual terminal witness')
  need(all(p[k]is False for k in FALSE) and all(p[k]is True for k in TRUE),'proof restrictions')
  refs[arm]=row;docs[arm]=(l,p,t);raws[arm]=data
 pl,p,pt=docs['producer'];il,i,it=docs['independent'];pr=refs['producer'];ir=refs['independent']
 need(p['schema']=='AG04_GEN17_REALIZED_CLASS10_CHUNK_PREFIX_RECEIPT_V1'and p['status']=='SCOPED_REALIZED_PREFIX_PROOF_REVIEW_PENDING'and p['root_lease_sha256']==pr['lease']['sha256']and p['reviewed_first4_helper_sha256']==pl['reviewed_first4_helper_sha256']==FIRST_PROD and il['independent_first4_helper_sha256']==FIRST_IND and p['source_pins']==pl['source_pins'] and sha(canon(p['source_pins']))==grant['source_pins_sha256'] and p['all_scoped_full_histories_legal']is True,'producer exact receipt')
 need(i['schema']=='AG07_GEN17_REALIZED_CLASS10_CHUNK_TERMINAL_INDEPENDENT_V1'and i['agent']=='AG07'and i['status']=='SCOPED_REALIZED_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING'and i['producer_receipt_sha256']==il['producer_receipt_sha256']==pr['receipt']['sha256']and i['producer_lease_sha256']==il['producer_lease_sha256']==pr['lease']['sha256']and i['verification_lease_sha256']==ir['lease']['sha256']and i['producer_exit_sha256']==il['producer_exit_sha256']==pr['exit']['sha256']and i['producer_witness_sha256']==il['producer_witness_sha256']==pr['terminal']['sha256']and i['exact_independent_per_worker_and_shard_ledger_equality']is True and iso(pt['ended_utc'])<=iso(il['issued_utc']),'independent actual predecessor')
 need(p['shards_sha256']==i['shards_sha256']==sha(canon(p['shards'])) and p['actual_shards_replayed']==i['actual_shards_replayed']==len(p['shards'])==chunk['end_ordinal_exclusive']-chunk['start_ordinal'] and p['actual_worker_paths_replayed']==i['actual_worker_paths_replayed']==chunk['totals']['workers'],'exact shard ledger digest')
 need(all(type(p[k])is int and type(i[k])is int and p[k]==i[k]==sum(z[k] for z in p['shards']) and p[k]>=0 for k in METRICS) and all(p[v]==chunk['totals'][k] for k,v in RELATE.items()),'exact aggregate counts')
 need(p['worker_path_plies']+p['complete_duplicate_path_plies']<=chunk['worker_complete_plies_upper'],'bounded plies')
 for a,b in zip(p['shards'],first):
  need(all(a[k]==b[k]for k in ('directory','container_sha256','container_paths','file_refs_sha256'))and len(a['worker_ledgers'])==b['workers']and len({z['path']for z in a['worker_ledgers']})==b['workers'],'exact shard identity/worker count')
 return dict(chunk_index=n,producer_receipt_sha256=pr['receipt']['sha256'],independent_receipt_sha256=ir['receipt']['sha256'],shards_sha256=p['shards_sha256']),dict(chunk_index=n,**refs),p,docs
def audit(folder,require_terminal=False,outer_exit=None):
 r=Metadata(folder);plan,_=r.doc('GEN17-REALIZED-CLASS10-PLAN.json',h=PLAN);grant,_=r.doc('ROOT-CLASS10-SEQUENCE-GRANT.json',h=GRANT);start,sb=r.doc('CLASS10-ROOT-START.json',h=START);first,_=r.doc('GEN17-CLASS10-FIRST4-TERMINAL-PAIR.json',h=FIRST)
 need(grant['scope']==SCOPE and grant['source_run']==RUN and grant['cpus']==[0,1,2,3] and grant['chunk_start']==1 and grant['chunk_end']==40 and grant['producer_sha256']==PROD and grant['independent_sha256']==IND and grant['first4_pair_sha256']==FIRST and grant['plan_sha256']==PLAN and start['grant_sha256']==GRANT and start['first4_pair_sha256']==FIRST,'exact start grant')
 need(len(plan['ordered_shards'])==164 and len(plan['chunks'])==41 and len({z['directory'] for z in plan['ordered_shards']})==164 and sha(canon(plan['ordered_shards']))==plan['ordered_shards_sha256'] and sha(canon(plan['chunks']))==plan['chunks_sha256'],'fixed complete class')
 previous,_=r.doc('GEN17-REALIZED-CLASS9-PLAN.json',h=PREVIOUS);review,_=r.doc('AG04-CLASS10-ROOT-CONTROLLER-STATIC-REVIEW.json',h=STATIC_REVIEW)
 need(grant['class9_comparison_plan_sha256']==plan['class9_comparison_plan_sha256']==review['class9_comparison_plan_sha256']==PREVIOUS and grant['controller_sha256']==start['controller_sha256']==review['controller_sha256']==CONTROLLER and grant['controller_static_review_sha256']==STATIC_REVIEW and grant['reviewed_first4_helper_sha256']==review['reviewed_first4_helper_sha256']==FIRST_PROD and grant['independent_first4_helper_sha256']==review['independent_first4_helper_sha256']==FIRST_IND and not {x['directory']for x in plan['ordered_shards']}&{x['directory']for x in previous['ordered_shards']} and all(245100000<=x['seed_start']<=x['seed_end_inclusive']<245400000 for x in plan['ordered_shards']),'distinct class10 source and controller review')
 refs=first['refs'];roles={'producer_receipt','independent_receipt','producer_lease','independent_lease','producer_exit','independent_exit'}
 need(first['schema']=='RAM_GEN17_CLASS10_FIRST4_TERMINAL_PAIR_V1' and set(refs)==roles and len({z['path']for z in refs.values()})==6 and all(P(z['path']).parent==P('day25-expansion/agent04-gen17-realized-proof')for z in refs.values()),'actual separate first4 six refs')
 raw={k:r.read(P(z['path']).name,h=z['sha256'])for k,z in refs.items()};need(all(len(raw[k])==z['bytes']for k,z in refs.items()),'exact first4 ref sizes')
 p,i,pl,il=(parse(raw[k])for k in ('producer_receipt','independent_receipt','producer_lease','independent_lease'))
 need(raw['producer_exit']==raw['independent_exit']==b'0\n' and first['shards_sha256']==p['shards_sha256']==i['shards_sha256']==sha(canon(p['shards'])) and all(type(p[k])is int and type(i[k])is int and p[k]==i[k]for k in METRICS),'actual first4 pair')
 need(p['verifier_sha256']==pl['verifier_sha256']==FIRST_PROD and i['verifier_sha256']==il['verifier_sha256']==FIRST_IND and i['producer_receipt_sha256']==refs['producer_receipt']['sha256']and p['root_lease_sha256']==i['producer_lease_sha256']==refs['producer_lease']['sha256']and i['verification_lease_sha256']==refs['independent_lease']['sha256']and i['producer_exit_sha256']==refs['producer_exit']['sha256'] and p['source_pins']==pl['source_pins'] and sha(canon(p['source_pins']))==grant['source_pins_sha256'],'exact first4 actual source/lease binding')
 need([z['directory']for z in p['shards']]==[z['directory']for z in plan['ordered_shards'][:4]],'exact immutable first4')
 metrics={k:p[k]for k in METRICS};workers=p['actual_worker_paths_replayed'];shards=4;chain=[];witness=[];wave=[];used=0;anc=len(sb);last=None
 for n0 in range(1,41,4):
  name=f'CLASS10-WAVE-{n0:03d}-TERMINAL.json'
  if not (r.folder/name).is_file():break
  checkpoint,cb=r.doc(name);indices=list(range(n0,min(n0+4,41)));pred=sha(canon(chain));times=[]
  for n in indices:
   c=plan['chunks'][n];lo=n*4;hi=min(164,lo+4)
   need(c['index']==n and c['start_ordinal']==lo and c['end_ordinal_exclusive']==hi and c['shard_rows_sha256']==sha(canon(plan['ordered_shards'][lo:hi])),'exact no-gap chunk')
   a,b,q,docs=pair_check(r,n,c,pred,grant,plan['ordered_shards'][lo:hi],grant['cpus']);chain.append(a);witness.append(b)
   for arm in b['producer'],b['independent']:
    used+=arm['receipt']['bytes'];anc+=sum(y['bytes']for k,y in arm.items()if k!='receipt')
   for k in METRICS:metrics[k]+=q[k]
   shards+=q['actual_shards_replayed'];workers+=q['actual_worker_paths_replayed']
   times.append([iso(docs[a][2][k])for a,k in [('producer','started_utc'),('producer','ended_utc'),('independent','started_utc'),('independent','ended_utc')]])
  need(max(z[1]for z in times)<=min(z[2]for z in times) and (last is None or last<=min(z[0]for z in times)),'serial producer/independent waves')
  last=max(z[3]for z in times)
  expect=dict(schema='RAM_CLASS10_WAVE_TERMINAL_V1',sequence_grant_sha256=GRANT,wave_start=n0,chunk_indices=indices,previous_receipt_chain_sha256=pred,current_receipt_chain_sha256=sha(canon(chain)),root_terminal_witness_chain_sha256=sha(canon(witness)),actual_receipt_bytes=used,actual_ancillary_bytes=anc)
  need(checkpoint==expect,'exact durable wave aggregate');wave.append(dict(path=name,sha256=sha(cb),bytes=len(cb)));anc+=len(cb)
 # Reject any later checkpoint after gap, ignore incomplete active child files.
 need({x.name for x in r.folder.glob('CLASS10-WAVE-*-TERMINAL.json')}=={x['path']for x in wave},'wave gap or concurrent new checkpoint; retry metadata only later')
 complete=len(chain)==40
 terminal_present=(r.folder/'CLASS10-ROOT-TERMINAL.json').is_file()
 if require_terminal:
  need(complete and terminal_present and outer_exit is not None and r.read(outer_exit,2)==b'0\n' and not (r.folder/'CLASS10-ROOT-FAILURE.json').exists(),'verified external controller exit0 required')
 if terminal_present:
  t,tb=r.doc('CLASS10-ROOT-TERMINAL.json')
  need(complete and shards==164 and workers==plan['summary']['totals']['workers'] and all(metrics[v]==plan['summary']['totals'][k]for k,v in RELATE.items()),'all164 exact metric coverage')
  expected=dict(schema='RAM_GEN17_CLASS10_SEQUENCE_TERMINAL_V1',status='SCOPED_ALL164_LEGAL_PREFIX_PROOFS_REVIEW_PENDING',source_run=RUN,scope=SCOPE,sequence_grant_sha256=GRANT,first4_pair_sha256=FIRST,actual_chunk_pairs=40,actual_shards_replayed=shards,actual_worker_paths_replayed=workers,**metrics,chain=chain,chain_sha256=sha(canon(chain)),root_terminal_witness_chain=witness,root_terminal_witness_chain_sha256=sha(canon(witness)),wave_checkpoints=wave,wave_checkpoints_sha256=sha(canon(wave)),actual_receipt_bytes=used,actual_ancillary_bytes=anc,all_prior_coverage_complete=False,candidate_wholepath_intersection_completed=False,global_historical_clearance=False,no_alias_dedupe_authorized=True,no_source=True,no_labels=True,no_training=True)
  need(t==expected,'exact controller terminal aggregate')
 r.terminal()
 return dict(schema='AG07_E130_CLASS10_METADATA_AGGREGATE_V1',source_run=RUN,scope=SCOPE,agent='AG07',grant_sha256=GRANT,start_sha256=START,first4_pair_sha256=FIRST,actual_verified_chunk_pairs=len(chain),actual_verified_waves=len(wave),actual_shards_replayed=shards,actual_worker_paths_replayed=workers,**metrics,chain_sha256=sha(canon(chain)),root_terminal_witness_chain_sha256=sha(canon(witness)),wave_checkpoints_sha256=sha(canon(wave)),actual_receipt_bytes=used,actual_ancillary_bytes=anc,controller_terminal_sha256=sha(tb)if terminal_present else None,controller_external_exit0_verified=require_terminal,all164_scoped_terminal_verified=require_terminal and complete,metadata_only=True,actual_raw_replay=False,all_prior_coverage_complete=False,candidate_wholepath_intersection_completed=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--folder',type=P,required=True);a.add_argument('--require-terminal',action='store_true');a.add_argument('--outer-exit');q=a.parse_args();print(canon(audit(q.folder,q.require_terminal,q.outer_exit)).decode(),end='')
