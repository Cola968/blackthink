#!/usr/bin/env python3
"""Root-only fixed class10 waves, producer then independent. No restart, no claim of global proof."""
import argparse,datetime as dt,hashlib,importlib.util,json,os,pathlib,re,resource,time,signal,sys
P=pathlib.Path
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='GEN17_REALIZED_SCOUT_V2_CLASS10_ALL164'
PLAN='cbd55dfcd61fd04c42987c7f1736a6e2a7c8042b89785ce10ef5297570847389';PREVIOUS='7bc770b63d1e6d9835fe5de281e0c25cecda0119eb8cb3d3304d71b771875401';CLASS='4c0d6fcba6fa9655447b32d6dbe7417a7152c3bee3b00189176e0c9375ebe9a4'
FIRST_PROD='af63ded52e7ed0d11ed36c6c04da0517319e5ce21e98363f761947d3ddb91668';FIRST_IND='88f0bfa71f72f376ccd68f61eeb71162257f9298262a9df8e05eddcd2ab88e31'
PRODUCER='384c0f710b81b668e822db3a5a2df77ca283fcbbc433afaa2809e2263cc02fbb'
CORE='35f750bee97e788a4e8cdf4f43410d559e14f5085b836dcab761602cb75c0360';REP='aff4ac7908f4892d345e1cf32a7e8a183819434f743022a0fb25ec8759371aba';EARLY='903d6a83a14f64b05df2648507a2f702d30bd47ab893196c7337bef8642505f1'
WAVE='8ad3bdfb4fb7173046f040668caecf3cdc9e32ee0fe451b25cce68cc36203883'
INDEPENDENT='564dcda718362ef36dbcca518c2e6e4106da846dfe6d17ddd0f3309bea6c5802';INDEPENDENT_REL='day25-expansion/agent07-v3-verify/quarantine-raw/verify_gen17_class10_chunk.py'
I_CORE='1e9861ea333416acee100e3a30e2baf83892898e6098bc06f29a3408e06f369b';I_REP='74cfb37c9fabae5fdcaaffc101af799b77ce7ad4fbaf30552ed6b93581deb2c8';I_EARLY='01da3d13a989b483577511ff6a5e8a1ad275cd5c83aeffb6d477ed213df9d88f'
SOURCE_PINS_SHA='0f483938a9835f368f9628f67812433719276b90001d05ace5b6ef8dbee4f6db'
FLOOR=3017867264;PROD_CAP=512*1024;IND_CAP=64*1024;ANC_CAP=2*2**20;TOTAL_CAP=26*2**20
METRICS=('actual_worker_attempts_replayed','actual_gameplay_accepted','actual_accepted_with_gameplay','actual_gameplay_plies','actual_opening_only_rejected','actual_gameplay_unresolved','actual_complete_paths_replayed','actual_planned_openings_regenerated','worker_path_plies','accepted_worker_path_plies','rejected_opening_path_plies','complete_duplicate_path_plies','worker_sample_rows','terminal_sample_rows','teacher_game_move_disagreements','reported_teacher_nodes','reported_game_nodes','reported_scout_nodes','retained_rows_linked','excluded_rows_linked')
RELATE=dict(attempts='actual_worker_attempts_replayed',accepted='actual_gameplay_accepted',opening_rejected='actual_opening_only_rejected',complete='actual_complete_paths_replayed',unresolved='actual_gameplay_unresolved',terminal_sample_rows='terminal_sample_rows',retained='retained_rows_linked',expected_excluded='excluded_rows_linked')
def need(x,msg):
 if not x:raise ValueError(msg)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()+b'\n'
def sha(x):return hashlib.sha256(x).hexdigest()
def utc():return dt.datetime.now(dt.timezone.utc)
def read_json(raw):
 def unique(pairs):
  d={}
  for k,v in pairs:need(k not in d,'duplicate key');d[k]=v
  return d
 def reject(k):raise ValueError('nonfinite JSON')
 return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)
def hx(s):return type(s)is str and re.fullmatch('[a-f0-9]{64}',s)is not None
def helper():
 p=P(__file__).with_name('class9_wave_watch.py');need(sha(p.read_bytes())==WAVE,'exact wave supervisor pin')
 sp=importlib.util.spec_from_file_location('class9_wave_watch',p);m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m);return m
def bounded_read(f,cap):
 need(f.is_file()and not f.is_symlink()and 0<=f.stat().st_size<=cap,'bounded regular artifact')
 with f.open('rb')as q:raw=q.read(cap+1)
 need(len(raw)<=cap and len(raw)==f.stat().st_size,'artifact cap or size drift');return raw
def file_ref(f):
 raw=bounded_read(f,2**20);return dict(path=f.name,sha256=sha(raw),bytes=len(raw))
def review_doc(runner,first_sha):
 return dict(schema='AG04_CLASS10_ROOT_CONTROLLER_STATIC_REVIEW_V1',agent='AG04',source_run=RUN,scope=SCOPE,controller_sha256=runner,wave_watch_sha256=WAVE,producer_sha256=PRODUCER,independent_sha256=INDEPENDENT,plan_sha256=PLAN,first4_pair_sha256=first_sha,class9_comparison_plan_sha256=PREVIOUS,reviewed_first4_helper_sha256=FIRST_PROD,independent_first4_helper_sha256=FIRST_IND,exact_wave_partition_and_receipt_validation_reviewed=True,descendant_cleanup_reviewed=True,max_cpu_threads=4,no_timed_jobs=True,no_actual_replay_yet=True,no_source=True,no_labels=True,no_training=True,global_historical_clearance=False)
def grant_template(runner,review_sha,first_sha,cpus,lo,hi,lease_id):
 return dict(schema='RAM_GEN17_CLASS10_SEQUENCE_GRANT_V1',coordinator='Ram Dotman',source_run=RUN,scope=SCOPE,lease_id=lease_id,issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),controller_sha256=runner,controller_static_review_sha256=review_sha,wave_watch_sha256=WAVE,producer_sha256=PRODUCER,independent_sha256=INDEPENDENT,plan_sha256=PLAN,class_plan_sha256=CLASS,first4_pair_sha256=first_sha,class9_comparison_plan_sha256=PREVIOUS,reviewed_first4_helper_sha256=FIRST_PROD,independent_first4_helper_sha256=FIRST_IND,source_pins_sha256=SOURCE_PINS_SHA,chunk_start=1,chunk_end=40,cpus=cpus,max_cpu_threads=4,max_child_wall_seconds=900,max_outer_wall_seconds=7200,max_total_receipt_bytes=TOTAL_CAP,max_ancillary_bytes=ANC_CAP,stop_on_first_fault=True,strict_actual_process_exit_witness=True,no_other_heavy_jobs=True,no_timed_jobs=True,realized_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def producer_lease(n,c,chain_hash,grant_sha,first_sha,src,cpu,lo,hi,out):
 return dict(schema='RAM_AG04_GEN17_REALIZED_CLASS10_CHUNK_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=f'DOT-CLASS10-{n:03d}-PRODUCER-'+lo.strftime('%Y%m%dT%H%M%SZ'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),verifier_sha256=PRODUCER,reviewed_realized_core_sha256=CORE,reviewed_representative_helper_sha256=REP,reviewed_early_helper_sha256=EARLY,plan_sha256=PLAN,class_plan_sha256=CLASS,chunk_index=n,chunk_sha256=sha(canon(c)),class9_comparison_plan_sha256=PREVIOUS,first4_pair_sha256=first_sha,sequence_grant_sha256=grant_sha,previous_receipt_chain_sha256=chain_hash,reviewed_first4_helper_sha256=FIRST_PROD,source_pins=src,cpu=cpu,max_cpu_threads=1,max_receipt_bytes=PROD_CAP,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=FLOOR,minimum_available_memory_bytes=1024**3,output_path=str(out.absolute()),exclusive_assigned_cpu=True,max_sequence_cpu_threads=4,realized_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def independent_lease(n,c,chain_hash,grant_sha,first_sha,src,s,lo,hi,out):
 pl,pr,_,pe,pw=s['prod'];return dict(schema='RAM_AG07_GEN17_REALIZED_CLASS10_CHUNK_TERMINAL_VERIFICATION_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=f'DOT-CLASS10-{n:03d}-AG07-'+lo.strftime('%Y%m%dT%H%M%SZ'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),verifier_sha256=INDEPENDENT,independent_representative_helper_sha256=I_REP,independent_early_helper_sha256=I_EARLY,producer_sha256=PRODUCER,plan_sha256=PLAN,class_plan_sha256=CLASS,producer_receipt_sha256=sha(s['pb']),producer_lease_sha256=s['plsha'],producer_exit=0,no_active_gen17_realized_process=True,independent_realized_core_sha256=I_CORE,chunk_index=n,chunk_sha256=sha(canon(c)),class9_comparison_plan_sha256=PREVIOUS,first4_pair_sha256=first_sha,sequence_grant_sha256=grant_sha,previous_receipt_chain_sha256=chain_hash,producer_exit_sha256=sha(pe.read_bytes()),producer_witness_sha256=sha(pw.read_bytes()),independent_first4_helper_sha256=FIRST_IND,cpu=s['cpu'],output_path=str(out.absolute()),exclusive_assigned_cpu=True,max_sequence_cpu_threads=4,max_cpu_threads=1,max_receipt_bytes=IND_CAP,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=FLOOR,minimum_available_memory_bytes=1024**3,independent_realized_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
def independent_argv(root,verifier,s,lp,ls,rp):
 pl,pr,_,pe,pw=s['prod'];return [sys.executable,'-B',str(verifier),'--root',str(root),'--producer-lease',str(pl.relative_to(root)),'--producer-receipt',str(pr.relative_to(root)),'--producer-exit',str(pe.relative_to(root)),'--producer-witness',str(pw.relative_to(root)),'--verification-lease',str(lp.relative_to(root)),'--verification-lease-sha256',ls,'--out',str(rp.absolute())]
def check_producer(q,n,c,chain_hash,grant_sha,first_sha,lease_sha,src):
 need(q['schema']=='AG04_GEN17_REALIZED_CLASS10_CHUNK_PREFIX_RECEIPT_V1'and q['status']=='SCOPED_REALIZED_PREFIX_PROOF_REVIEW_PENDING'and q['source_run']==RUN and q['scope']==SCOPE and q['verifier_sha256']==PRODUCER and q['plan_sha256']==PLAN and q['class_plan_sha256']==CLASS and q['chunk_index']==n and q['chunk_sha256']==sha(canon(c))and q['first4_pair_sha256']==first_sha and q['class9_comparison_plan_sha256']==PREVIOUS and q['sequence_grant_sha256']==grant_sha and q['previous_receipt_chain_sha256']==chain_hash and q['root_lease_sha256']==lease_sha and q['reviewed_first4_helper_sha256']==FIRST_PROD and q['source_pins']==src,'exact producer typed lease and scope')
 need(q['all_scoped_full_histories_legal']is True and q['opening_only_rejects_not_full_gameplay']is True and q['no_alias_dedupe_authorized']is True and q['separate_teacher_source_semantics_retained']is True and all(q[k]is False for k in ('scout_search_recomputed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized')),'exact proof restrictions')
 need(q['actual_shards_replayed']==c['end_ordinal_exclusive']-c['start_ordinal'] and len(q['shards'])==q['actual_shards_replayed']and q['shards_sha256']==sha(canon(q['shards']))and q['actual_worker_paths_replayed']==c['totals']['workers']and all(type(q[k])is int and q[k]>=0 for k in METRICS)and all(q[v]==c['totals'][k]for k,v in RELATE.items()) and q['worker_path_plies']+q['complete_duplicate_path_plies']<=c['worker_complete_plies_upper'],'exact chunk result scope')
def check_independent(q,n,c,chain_hash,grant_sha,first_sha,s):
 p=s['pq'];pl,pr,_,pe,pw=s['prod'];need(q['schema']=='AG07_GEN17_REALIZED_CLASS10_CHUNK_TERMINAL_INDEPENDENT_V1' and q['agent']=='AG07'and q['status']=='SCOPED_REALIZED_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING'and q['source_run']==RUN and q['scope']==SCOPE and q['verifier_sha256']==INDEPENDENT and q['plan_sha256']==PLAN and q['class_plan_sha256']==CLASS and q['chunk_index']==n and q['chunk_sha256']==sha(canon(c))and q['first4_pair_sha256']==first_sha and q['class9_comparison_plan_sha256']==PREVIOUS and q['sequence_grant_sha256']==grant_sha and q['previous_receipt_chain_sha256']==chain_hash and q['producer_receipt_sha256']==sha(s['pb']) and q['producer_lease_sha256']==s['plsha']and q['verification_lease_sha256']==s['ilsha']and q['producer_exit_sha256']==sha(pe.read_bytes()) and q['producer_witness_sha256']==sha(pw.read_bytes()),'exact independent typed actual receipt bindings')
 need(q['exact_independent_per_worker_and_shard_ledger_equality']is True and q['shards_sha256']==p['shards_sha256'] and q['actual_shards_replayed']==p['actual_shards_replayed']and q['actual_worker_paths_replayed']==p['actual_worker_paths_replayed']and all(type(q[k])is int and q[k]==p[k]for k in METRICS),'exact independent actual ledger equality')
 for k in ('scout_bestmove_not_archived','opening_only_rejects_not_full_gameplay','separate_teacher_source_semantics_retained','no_alias_dedupe_authorized'):need(q[k]is True and p[k]is True,'independent true scope '+k)
 for k in ('scout_search_recomputed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized'):need(q[k]is False and p[k]is False,'independent false scope '+k)
def verify_first4(root,folder,h,pin,plan):
 need(hx(pin),'actual first4 pair SHA required')
 f=folder/'GEN17-CLASS10-FIRST4-TERMINAL-PAIR.json';need(f.is_file()and not f.is_symlink(),'class10 first4 actual descriptor absent; no launch')
 raw=bounded_read(f,65536);need(sha(raw)==pin,'exact actual class10 first4 descriptor');d=read_json(raw);c=plan['chunks'][0];refs=d['refs']
 roles=('producer_receipt','independent_receipt','producer_lease','independent_lease','producer_exit','independent_exit')
 need(d['schema']=='RAM_GEN17_CLASS10_FIRST4_TERMINAL_PAIR_V1' and d['scope']==SCOPE and d['source_run']==RUN and d['plan_sha256']==PLAN and d['chunk_index']==0 and d['chunk_sha256']==sha(canon(c))and set(refs)==set(roles),'typed actual class10 first4 pair')
 rel=str(folder.relative_to(root))+'/';need(len({r['path']for r in refs.values()})==6 and all(set(r)=={'path','bytes','sha256'}and r['path'].startswith(rel)and type(r['bytes'])is int and 0<r['bytes']<=PROD_CAP and hx(r['sha256'])for r in refs.values()),'exact six distinct first4 refs')
 raws={}
 for k,r in refs.items():
  b=bounded_read(h.pth(root,r['path']),r['bytes']);need(len(b)==r['bytes']and sha(b)==r['sha256'],'exact first4 terminal ref '+k);raws[k]=b
 need(raws['producer_exit']==raws['independent_exit']==b'0\n','actual dual exit0')
 p=read_json(raws['producer_receipt']);i=read_json(raws['independent_receipt']);pl=read_json(raws['producer_lease']);il=read_json(raws['independent_lease'])
 need(p['schema']=='AG04_GEN17_REALIZED_CLASS10_FIRST4_PREFIX_RECEIPT_V1' and p['status']=='SCOPED_REALIZED_PREFIX_PROOF_REVIEW_PENDING' and i['schema']=='AG07_GEN17_REALIZED_CLASS10_FIRST4_TERMINAL_INDEPENDENT_V1' and i['status']=='SCOPED_REALIZED_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING' and i['agent']=='AG07' and p['class_plan_sha256']==i['class_plan_sha256']==CLASS and p['verifier_sha256']==FIRST_PROD and i['verifier_sha256']==FIRST_IND and p['scope']==i['scope']==SCOPE and p['source_run']==i['source_run']==RUN and p['plan_sha256']==i['plan_sha256']==PLAN and p['chunk_index']==i['chunk_index']==0 and p['chunk_sha256']==i['chunk_sha256']==d['chunk_sha256'] and p['class9_comparison_plan_sha256']==i['class9_comparison_plan_sha256']==PREVIOUS and sha(canon(p['source_pins']))==SOURCE_PINS_SHA and p['root_lease_sha256']==i['producer_lease_sha256']==refs['producer_lease']['sha256'] and i['producer_receipt_sha256']==refs['producer_receipt']['sha256'] and i['verification_lease_sha256']==refs['independent_lease']['sha256'] and i['producer_exit_sha256']==refs['producer_exit']['sha256'],'exact actual prior producer+independent bindings')
 need(pl['schema']=='RAM_AG04_GEN17_REALIZED_CLASS10_FIRST4_PROOF_LEASE_V1' and il['schema']=='RAM_AG07_GEN17_REALIZED_CLASS10_FIRST4_TERMINAL_VERIFICATION_LEASE_V1' and pl['verifier_sha256']==FIRST_PROD and il['verifier_sha256']==FIRST_IND and pl['plan_sha256']==il['plan_sha256']==PLAN and pl['chunk_index']==il['chunk_index']==0 and pl['chunk_sha256']==il['chunk_sha256']==d['chunk_sha256'] and il['producer_receipt_sha256']==refs['producer_receipt']['sha256'] and il['producer_lease_sha256']==refs['producer_lease']['sha256'] and pl['scope']==il['scope']==SCOPE and pl['source_run']==il['source_run']==RUN and pl['class_plan_sha256']==il['class_plan_sha256']==CLASS and pl['exclusive']is True and il['exclusive']is True and pl['no_other_heavy_jobs']is True and il['no_other_heavy_jobs']is True and type(il['producer_exit'])is int and il['producer_exit']==0 and il['no_active_gen17_realized_process']is True,'exact previous lease refs')
 need(i['exact_independent_per_worker_and_shard_ledger_equality']is True and p['all_scoped_full_histories_legal']is True and p['shards_sha256']==i['shards_sha256']==d['shards_sha256']==sha(canon(p['shards'])) and p['actual_shards_replayed']==i['actual_shards_replayed']==4 and len(p['shards'])==4 and p['actual_worker_paths_replayed']==i['actual_worker_paths_replayed']==c['totals']['workers'] and all(type(p[k])is int and type(i[k])is int and p[k]==i[k]for k in METRICS) and all(p[v]==c['totals'][k]for k,v in RELATE.items()),'actual independent first4 equality/counts')
 for k in ('scout_search_recomputed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','global_historical_clearance','source_generation_authorized','labels_authorized','training_authorized'):need(p[k]is False and i[k]is False,'prior scope restriction')
 for k in ('scout_bestmove_not_archived','opening_only_rejects_not_full_gameplay','separate_teacher_source_semantics_retained','no_alias_dedupe_authorized'):need(p[k]is True and i[k]is True,'prior true scope')
 want=plan['ordered_shards'][:4];need(all(all(a[k]==x[k]for k in ('directory','container_sha256','container_paths','file_refs_sha256'))for a,x in zip(p['shards'],want)),'exact prior first4 shard identity')
 expected=dict(schema='RAM_GEN17_CLASS10_FIRST4_TERMINAL_PAIR_V1',scope=SCOPE,source_run=RUN,plan_sha256=PLAN,chunk_index=0,chunk_sha256=sha(canon(c)),shards_sha256=p['shards_sha256'],refs=refs,producer_exit=0,independent_exit=0,actual_shards=4,actual_worker_paths=c['totals']['workers'],actual_attempts=c['totals']['attempts'],actual_complete_paths=c['totals']['complete'],actual_retained_rows=c['totals']['retained'],actual_excluded_rows=c['totals']['expected_excluded'],all_scoped_full_histories_legal=True,exact_independent_per_worker_and_shard_ledger_equality=True,all_prior_coverage_complete=False,candidate_wholepath_intersection_completed=False,global_historical_clearance=False,no_source=True,no_labels=True,no_training=True)
 need(canon(d)==canon(expected),'exact first4 receipt summary');return p['source_pins'],d,p
FAILURE=None
def main():
 w=helper();h=w.h;a=argparse.ArgumentParser()
 for k in ('root','review','grant','grant-sha256','first4-pair-sha256'):a.add_argument('--'+k,required=True)
 x=a.parse_args();root=P(x.root).resolve();folder=P(__file__).resolve().parent
 def pinned(f,d):
  raw=f.read_bytes();need(sha(raw)==d,'exact control pin '+f.name);return raw
 plan=read_json(pinned(folder/'GEN17-REALIZED-CLASS10-PLAN.json',PLAN));chunks=plan['chunks'];need(len(chunks)==41 and len(plan['ordered_shards'])==164 and sha(canon(chunks))==plan['chunks_sha256']and all(c['index']==n and c['start_ordinal']==4*n and c['end_ordinal_exclusive']==4*n+4 for n,c in enumerate(chunks)),'exact all164 partition')
 first_sha=x.first4_pair_sha256;prev=read_json(pinned(folder/'GEN17-REALIZED-CLASS9-PLAN.json',PREVIOUS));need(plan['class9_comparison_plan_sha256']==PREVIOUS and not ({v['directory']for v in prev['ordered_shards']}&{v['directory']for v in plan['ordered_shards']})and all(245100000<=v['seed_start']<=v['seed_end_inclusive']<245400000 for v in plan['ordered_shards']),'distinct class10 source scope, no class9 proof assumed');src,first,first_p=verify_first4(root,folder,h,first_sha,plan)
 producer=folder/'gen17_class10_chunk.py';verifier=root/INDEPENDENT_REL;need(hx(INDEPENDENT),'exact independent code pin');pinned(producer,PRODUCER);pinned(verifier,INDEPENDENT)
 runner=sha(P(__file__).read_bytes());review=h.pth(root,x.review);rv=review.read_bytes();need(canon(read_json(rv))==canon(review_doc(runner,first_sha)),'exact AG04 static review')
 grant=h.pth(root,x.grant);gr=pinned(grant,x.grant_sha256);auth=read_json(gr);lo=dt.datetime.fromisoformat(auth['issued_utc']);hi=dt.datetime.fromisoformat(auth['expires_utc']);cpus=auth['cpus']
 need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=utc()<hi and 0<(hi-lo).total_seconds()<=7200 and type(cpus)is list and cpus==[0,1,2,3] and all(type(c)is int and c in os.sched_getaffinity(0)for c in cpus)and len(set(cpus))==len(cpus) and re.fullmatch('DOT-[A-Za-z0-9-]+',auth['lease_id'])and canon(auth)==canon(grant_template(runner,sha(rv),first_sha,cpus,lo,hi,auth['lease_id'])),'exact current root grant')
 parent=h.process_stat(os.getppid());need(parent and parent[2]==os.getpgrp()==os.getppid() and P('/proc/'+str(os.getppid())+'/exe').resolve().name=='timeout','dedicated outer timeout mandatory')
 w.init_watch();os.sched_setaffinity(0,set(cpus));resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));outer_deadline=time.monotonic()+(hi-utc()).total_seconds()
 need(not list(folder.glob('CLASS10-CHUNK-*')) and not list(folder.glob('CLASS10-WAVE-*'))and not list(folder.glob('CLASS10-ROOT-*')),'no implicit restart or overwrite')
 start=folder/'CLASS10-ROOT-START.json';failure=folder/'CLASS10-ROOT-FAILURE.json';final=folder/'CLASS10-ROOT-TERMINAL.json'
 sb=canon(dict(schema='RAM_GEN17_CLASS10_CONTROLLER_START_V1',grant_sha256=x.grant_sha256,controller_sha256=runner,pid=os.getpid(),starttime=h.process_stat(os.getpid())[3],outer_pgid=os.getpgrp(),cpus=cpus,started_utc=utc().isoformat(),first4_pair_sha256=first_sha,chunk_start=1,chunk_end=40))
 h.write_new(start,sb)
 global FAILURE
 FAILURE=(failure,x.grant_sha256,sha(sb))
 chain=[];witness=[];wave_checkpoints=[];used=0;anc=len(sb);metrics={k:first_p[k]for k in METRICS};actual_shards=4;actual_workers=first_p['actual_worker_paths_replayed']
 rem_init=40*(PROD_CAP+IND_CAP)
 def guard(current_remaining):
  need(utc()<hi and time.monotonic()<outer_deadline and h.STOP_SIGNAL is None,'root absolute deadline or stop')
  need(grant.read_bytes()==gr and review.read_bytes()==rv,'grant/review drift')
  fs=os.statvfs(root);mem=next(int(z.split()[1])*1024 for z in P('/proc/meminfo').read_text().splitlines()if z.startswith('MemAvailable:'))
  need(fs.f_bavail*fs.f_frsize>=FLOOR+64*2**20+current_remaining+ANC_CAP and mem>=1024**3,'live floor')
  need(used+current_remaining+ANC_CAP<=TOTAL_CAP and anc<=ANC_CAP,'combined receipt cap')
 guard(rem_init)
 deps=root/'gen17-night/deps';need(deps.resolve()==deps and deps.is_dir(),'exact child dependency path')
 def spawn_guard(remaining):
  guard(remaining);mem=next(int(z.split()[1])*1024 for z in P('/proc/meminfo').read_text().splitlines()if z.startswith('MemAvailable:'));need(mem>=3*2**30,'four-child prespawn memory reserve')
 def fresh():
  now=utc();end=min(hi,now+dt.timedelta(seconds=900));need((end-now).total_seconds()>=5,'remaining root time');return now,end
 def prior_check():
  for ref in wave_checkpoints:need(file_ref(folder/ref['path'])==ref,'actual wave checkpoint drift')
  for r in witness:
   for arm in ('producer','independent'):
    z=r[arm]
    for ref in z.values():need(file_ref(folder/ref['path'])==ref,'actual prior terminal/ref drift')
    need((folder/z['exit']['path']).read_bytes()==b'0\n','prior actual exit0')
 def child_files(n,arm):
  stem=f'CLASS10-CHUNK-{n:03d}-{arm}';return tuple(folder/(stem+s)for s in ('-LEASE.json','.json','-LOG.txt','-EXIT.txt','-TERMINAL.json'))
 for wave_start in range(1,41,len(cpus)):
  indices=list(range(wave_start,min(41,wave_start+len(cpus))));remaining=(41-wave_start)*(PROD_CAP+IND_CAP);guard(remaining);prior_check();pred=sha(canon(chain));tasks=[];state={}
  for n,cpu in zip(indices,cpus):
   lp,rp,log,ex,tw=child_files(n,'PRODUCER');st,until=fresh();doc=producer_lease(n,chunks[n],pred,x.grant_sha256,first_sha,src,cpu,st,until,rp);ls=h.write_new(lp,canon(doc));state[n]=dict(cpu=cpu,prod=(lp,rp,log,ex,tw),plsha=ls)
   tasks.append(([sys.executable,'-B',str(producer),'--root',str(root),'--lease',str(lp),'--lease-sha256',ls,'--out',str(rp)],until,log,ex))
  spawn_guard(remaining);results=w.run_wave(tasks,outer_deadline,lambda:guard(remaining),deps)
  for n,t in zip(indices,results):
   s=state[n];lp,rp,log,ex,tw=s['prod'];rb=bounded_read(rp,PROD_CAP)if rp.is_file()else b'';need(len(rb)<=PROD_CAP,'producer output cap');t.update(schema='RAM_CLASS10_PRODUCER_TERMINAL_WITNESS_V1',chunk_index=n,sequence_grant_sha256=x.grant_sha256,previous_receipt_chain_sha256=pred,lease_sha256=s['plsha'],receipt_sha256=sha(rb)if rb else None);h.write_new(tw,canon(t));anc+=sum(f.stat().st_size for f in (lp,log,ex,tw));used+=len(rb);s['pt']=t;s['pb']=rb
  need(all(s['pt']['actual_exit']==0 and s['pt']['terminal_block_reason']is None and s['pt']['no_active_process_group']is True and s['pb']for s in state.values()),'actual producer wave first fault; no independent launch')
  for n,s in state.items():
   q=read_json(s['pb']);check_producer(q,n,chunks[n],pred,x.grant_sha256,first_sha,s['plsha'],src);want=plan['ordered_shards'][chunks[n]['start_ordinal']:chunks[n]['end_ordinal_exclusive']];need(all(all(a[k]==v[k]for k in ('directory','container_sha256','container_paths','file_refs_sha256'))for a,v in zip(q['shards'],want)),'exact ordered shard identities');s['pq']=q
  remaining-=len(indices)*PROD_CAP;guard(remaining);tasks=[]
  for n in indices:
   s=state[n];lp,rp,log,ex,tw=child_files(n,'AG07');st,until=fresh();doc=independent_lease(n,chunks[n],pred,x.grant_sha256,first_sha,src,s,st,until,rp);ls=h.write_new(lp,canon(doc));s.update(ind=(lp,rp,log,ex,tw),ilsha=ls);tasks.append((independent_argv(root,verifier,s,lp,ls,rp),until,log,ex))
  spawn_guard(remaining);results=w.run_wave(tasks,outer_deadline,lambda:guard(remaining),deps)
  for n,t in zip(indices,results):
   s=state[n];lp,rp,log,ex,tw=s['ind'];rb=bounded_read(rp,IND_CAP)if rp.is_file()else b'';need(len(rb)<=IND_CAP,'independent output cap');t.update(schema='RAM_CLASS10_AG07_TERMINAL_WITNESS_V1',chunk_index=n,sequence_grant_sha256=x.grant_sha256,previous_receipt_chain_sha256=pred,lease_sha256=s['ilsha'],receipt_sha256=sha(rb)if rb else None);h.write_new(tw,canon(t));anc+=sum(f.stat().st_size for f in (lp,log,ex,tw));used+=len(rb);s['it']=t;s['ib']=rb
  need(all(s['it']['actual_exit']==0 and s['it']['terminal_block_reason']is None and s['it']['no_active_process_group']is True and s['ib']for s in state.values()),'actual independent wave first fault')
  for n,s in state.items():
   q=read_json(s['ib']);check_independent(q,n,chunks[n],pred,x.grant_sha256,first_sha,s)
   for k in METRICS:metrics[k]+=q[k]
   actual_shards+=q['actual_shards_replayed'];actual_workers+=q['actual_worker_paths_replayed']
   chain.append(dict(chunk_index=n,producer_receipt_sha256=sha(s['pb']),independent_receipt_sha256=sha(s['ib']),shards_sha256=q['shards_sha256']))
   def refs(files):return {k:file_ref(f)for k,f in zip(('lease','receipt','log','exit','terminal'),files)}
   witness.append(dict(chunk_index=n,producer=refs(s['prod']),independent=refs(s['ind'])))
  remaining-=len(indices)*IND_CAP;guard(remaining);prior_check();need(not h.descendants(),'no wave descendants')
  wb=canon(dict(schema='RAM_CLASS10_WAVE_TERMINAL_V1',sequence_grant_sha256=x.grant_sha256,wave_start=wave_start,chunk_indices=indices,previous_receipt_chain_sha256=pred,current_receipt_chain_sha256=sha(canon(chain)),root_terminal_witness_chain_sha256=sha(canon(witness)),actual_receipt_bytes=used,actual_ancillary_bytes=anc))
  anc+=len(wb);wf=folder/f'CLASS10-WAVE-{wave_start:03d}-TERMINAL.json';h.write_new(wf,wb);wave_checkpoints.append(file_ref(wf));print(json.dumps(dict(chunk_start=indices[0],chunk_end=indices[-1],actual_shards=actual_shards,chain_sha256=sha(canon(chain)))),flush=True)
 need(len(chain)==len(witness)==40 and [r['chunk_index']for r in chain]==list(range(1,41))and actual_shards==164 and all(metrics[v]==plan['summary']['totals'][k]for k,v in RELATE.items())and actual_workers==plan['summary']['totals']['workers'],'exact entire class10 terminal counts')
 guard(0);prior_check();need(not h.descendants(),'terminal no descendants')
 fb=canon(dict(schema='RAM_GEN17_CLASS10_SEQUENCE_TERMINAL_V1',status='SCOPED_ALL164_LEGAL_PREFIX_PROOFS_REVIEW_PENDING',source_run=RUN,scope=SCOPE,sequence_grant_sha256=x.grant_sha256,first4_pair_sha256=first_sha,actual_chunk_pairs=40,actual_shards_replayed=actual_shards,actual_worker_paths_replayed=actual_workers,**metrics,chain=chain,chain_sha256=sha(canon(chain)),root_terminal_witness_chain=witness,root_terminal_witness_chain_sha256=sha(canon(witness)),wave_checkpoints=wave_checkpoints,wave_checkpoints_sha256=sha(canon(wave_checkpoints)),actual_receipt_bytes=used,actual_ancillary_bytes=anc,all_prior_coverage_complete=False,candidate_wholepath_intersection_completed=False,global_historical_clearance=False,no_alias_dedupe_authorized=True,no_source=True,no_labels=True,no_training=True))
 need(anc+len(fb)<=ANC_CAP,'final ancillary cap');h.write_new(final,fb);guard(0);prior_check();verify_first4(root,folder,h,first_sha,plan);pinned(producer,PRODUCER);pinned(verifier,INDEPENDENT);pinned(folder/'GEN17-REALIZED-CLASS10-PLAN.json',PLAN);pinned(folder/'GEN17-REALIZED-CLASS9-PLAN.json',PREVIOUS);guard(0);print(sha(fb),flush=True)
if __name__=='__main__':
 try:main()
 except BaseException as e:
  if FAILURE:
   f,g,s=FAILURE;w=helper();w.h.write_new(f,canon(dict(schema='RAM_GEN17_CLASS10_SEQUENCE_FAILURE_V1',sequence_grant_sha256=g,start_sha256=s,ended_utc=utc().isoformat(),exception_type=type(e).__name__,reason=str(e)[:512],no_descendants=not bool(w.h.descendants()),never_resume=True)))
  raise
