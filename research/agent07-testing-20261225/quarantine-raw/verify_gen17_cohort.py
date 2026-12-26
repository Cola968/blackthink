#!/usr/bin/env python3
"""Independent same-class two-shard replay; code only until exact root lease."""
import argparse,collections as C,datetime as dt,os,pathlib,resource,time
import verify_gen17_first_prefix as g
import verify_early_prefix as e
P=pathlib.Path;req=e.req;sha=e.sha;canon=e.canon
RUN=g.RUN;SCOPE='GEN17_OLD_BIASED_CLASS_REMAINING_TWO_SHARDS'
PLAN='4c0d6fcba6fa9655447b32d6dbe7417a7152c3bee3b00189176e0c9375ebe9a4'
HELPER='74cfb37c9fabae5fdcaaffc101af799b77ce7ad4fbaf30552ed6b93581deb2c8'
EARLY='01da3d13a989b483577511ff6a5e8a1ad275cd5c83aeffb6d477ed213df9d88f'
CLASS='5e393980b61cc83f4de342226ea432c6377af5175cfa36838cde8a61caa8aaf2'
DIRS=('gen17-night/shard-244501480-480-20000','gen17-night/shard-244501960-480-20000')
def prove_shard(f,d,report,rr,container,guard):
 lo,hi=report['seeds'];n=hi-lo+1;w=report['workers']
 def get(name):x=rr[d+'/'+name];return f.read(x['path'],x['sha256'],x['bytes'])
 jobs=e.decode(get('jobs.json'));req(len(jobs)==n and [x[0]for x in jobs]==list(range(lo,hi+1)),'exact planned job range')
 for i,ms in jobs:guard();req(type(i)is int and ms==g.opening(i),'independent seeded opening')
 req(len({tuple(m)for _,m in jobs})>=n*.95,'opening diversity')
 jm=dict(jobs);games={};led={};cand={};counts=C.Counter();workers=[]
 for i in range(w):
  name=f'worker{i}.jsonl';rs=e.rows(get(name));req([x['index']for x in rs]==list(range(lo+i,hi+1,w)),'worker exact seed slice')
  worker=[]
  for x in rs:
   seed=x['index'];req(seed not in games,'duplicate worker game');z,cc,t=g.game(x,seed,jm[seed],guard);games[seed]=x;led[seed]=z;cand[seed]=cc;counts.update(t);worker.append(z)
  workers.append({**rr[d+'/'+name],'rows':len(worker),'plies':sum(x['plies']for x in worker),'samples':sum(x['samples']for x in worker),'post_ply9_paths':sum(x['post_ply9_paths']for x in worker),'ordered_seed_sha256':sha(canon([x['seed']for x in worker])),'ordered_game_ledger_sha256':sha(canon(worker))})
 req(set(games)==set(jm),'exact worker membership')
 complete=e.rows(get('games-complete.jsonl'));want=[dict(seed=i,result=led[i]['result'],moves=games[i]['moves'],termination=games[i]['over'])for i in sorted(games)if led[i]['result']!='*'];req(canon(complete)==canon(want)and len(complete)==report['valid_complete_games'],'exact complete subset')
 cl=[]
 for x in complete:
  result,digest,num=g.replay(x['moves'],guard);i=x['seed'];req(result==x['result']and digest==led[i]['ordered_25B_paths_sha256'] and num==led[i]['post_ply9_paths'],'independently replay complete duplicate')
  cl.append(dict(seed=i,plies=len(x['moves']),post_ply9_paths=num,ordered_25B_paths_sha256=digest))
 rl=[led[i]for i in sorted(led)];candidate=[x for i in sorted(cand)for x in cand[i]];retained=e.rows(get('retained.jsonl'));excluded=e.rows(get('excluded.jsonl'));counts.update(g.link(candidate,retained,excluded))
 req(dict(counts)==report['counts'] and len(retained)==report['eligible_local_candidates'] and sum(x['nodes_sampled']+x['nodes_fast']for x in rl)==report['all_actual_nodes']and sum(x['nodes_sampled']for x in rl if x['result']!='*')==report['sample_nodes_terminal_games'],'exact source row/node counts')
 for k,fn in [('split_counts',lambda x:x['split']),('phase',lambda x:x['phase']),('side',lambda x:x['stm']),('material_piece_count_bins4',lambda x:str(x['pieces']//4*4)),('abs_cp_bins100',lambda x:str(abs(x['teacher_cp_stm'])//100*100))]:req(dict(C.Counter(fn(x)for x in retained))==report[k],'retained report cell')
 return dict(directory=d,report_sha256=rr[d+'/REPORT.json']['sha256'],container_sha256=container['container_sha256'],container_paths=container['paths'],actual_worker_games_replayed=len(rl),actual_complete_paths_replayed=len(cl),actual_planned_openings_regenerated=len(jm),worker_path_plies=sum(x['plies']for x in rl),complete_duplicate_path_plies=sum(x['plies']for x in cl),worker_sample_rows=sum(x['samples']for x in rl),retained_rows_linked=len(retained),excluded_rows_linked=len(excluded),report_counts=dict(counts),raw_game_ledger_sha256=sha(canon(rl)),complete_game_ledger_sha256=sha(canon(cl)),file_refs_sha256=sha(canon([rr[k]for k in sorted(rr)])),worker_ledgers=workers)
PRODUCER='c0e65feed26c56d0463157f5a97f5ccb1ef4aba4b158a09ecbc2e5abe877f14c'
LEDGER=g.LEDGER;E120DIR='day25-expansion/agent04-gen17-representative-proof'
def plan_check(plan):
 req(plan['schema']=='AG04_GEN17_HOMOGENEOUS_COHORT_PLAN_V1' and plan['scope']==SCOPE and plan['source_run']==RUN and plan['status']=='METADATA_ONLY_DRAFT' and plan['raw_body_reads']==0 and plan['all_prior_coverage_complete']is False and plan['global_historical_clearance']is False,'fixed plan')
 classes=plan['classes'];req(len(classes)==11 and sha(canon(classes))==plan['classes_sha256'] and sum(x['shards']for x in classes)==432 and sum(x['attempts']for x in classes)==528440 and sum(x['complete']for x in classes)==184819 and sum(x['workers']for x in classes)==3174,'exact report classes')
 req(all(x['class_sha256']==sha(canon(x['descriptor']))and len(x['reports'])==x['shards']for x in classes),'class digest')
 todo=plan['selected_shards'];req(plan['selected_shards_sha256']==sha(canon(todo)) and tuple(x['directory']for x in todo)==DIRS and plan['selected_class_sha256']==classes[0]['class_sha256']==CLASS and tuple((x['seed_start'],x['seed_end_inclusive'],x['attempts'],x['complete'],x['workers'],x['retained'],x['expected_excluded'])for x in todo)==((244501480,244501959,480,480,6,8698,41),(244501960,244502439,480,479,8,8913,51)),'exact finite same-class remaining shards')
 for x,r in zip(todo,classes[0]['reports'][1:]):req(all(x[k]==v for k,v in r.items())and x['file_refs_sha256']==sha(canon(x['files'])),'selected exact file refs')
 return todo,classes[0]['descriptor']
def main():
 a=argparse.ArgumentParser()
 for k in ('root','plan','producer','producer-lease','producer-receipt','verification-lease','verification-lease-sha256','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 def read(n,cap=2*2**20):
  f=root/n;req(f.resolve()==f and f.is_file()and f.stat().st_size<=cap,'bounded pinned control');return f.read_bytes()
 req(sha(read(q.producer))==PRODUCER and sha(P(g.__file__).read_bytes())==HELPER and sha(P(e.__file__).read_bytes())==EARLY,'exact producer/independent replay helpers')
 planraw=read(q.plan);req(sha(planraw)==PLAN,'exact frozen plan');plan=e.decode(planraw);todo,desc=plan_check(plan)
 pb=read(q.producer_receipt);plb=read(q.producer_lease);lb=read(q.verification_lease);req(sha(lb)==q.verification_lease_sha256,'exact external lease SHA');p=e.decode(pb);pl=e.decode(plb);l=e.decode(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc']);req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=e.now()<hi and 0<(hi-lo).total_seconds()<=600,'current verifier lease')
 selfsha=sha(P(__file__).read_bytes());expected=dict(schema='RAM_AG07_GEN17_HOMOGENEOUS_COHORT_TERMINAL_VERIFICATION_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],verifier_sha256=selfsha,independent_representative_helper_sha256=HELPER,independent_early_helper_sha256=EARLY,producer_sha256=PRODUCER,plan_sha256=PLAN,producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),producer_exit=0,no_active_gen17_cohort_process=True,exclusive=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=3017867264,minimum_available_memory_bytes=1024**3,independent_homogeneous_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and len(os.sched_getaffinity(0))==1,'exact root lease/CPU')
 resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));resource.setrlimit(resource.RLIMIT_CPU,(600,601));start=time.monotonic();deadline=start+(hi-e.now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();req(e.now()<hi and t<deadline,'absolute deadline')
  if t-last[0]>=1:
   st=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));req(st.f_bavail*st.f_frsize>=3017867264+65536 and mem>=1024**3,'live memory/storage');last[0]=t
 f=e.Reader(root,guard)
 req(p['schema']=='AG04_GEN17_HOMOGENEOUS_COHORT_PREFIX_RECEIPT_V1' and p['scope']==SCOPE and p['source_run']==RUN and p['status']=='SCOPED_HOMOGENEOUS_PREFIX_PROOF_REVIEW_PENDING' and p['root_lease_sha256']==sha(plb) and p['verifier_sha256']==PRODUCER==pl['verifier_sha256'] and p['plan_sha256']==PLAN==pl['plan_sha256'],'exact actual producer')
 for k in ('first_E120_prior_proof_replayed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'):req(p[k]is False,'producer scope '+k)
 for k in ('old_teacher_game_feedback_bias_retained','no_alias_dedupe_authorized','all_scoped_full_histories_legal'):req(p[k]is True,'producer scope '+k)
 docs={n:e.decode(f.read(LEDGER+'/'+n,h))for n,h in plan['prior_pins'].items()};o=docs['OUTER-B1-B5-INTEGRATED-LEDGER.json'];req(o['all_scoped_b1_b5_byte_digests_independently_verified']is True and o['files_sha256']==sha(canon(o['files'])),'integrated exact byte ledger')
 idx={x['path']:{k:x[k]for k in ('path','sha256','bytes')}for x in o['files']};role=docs['REPORT-BACKED-ZIP-ROLE-COMPONENT.json'];zp=docs['E114-ZIP-BATCH2-ACTUAL.json'];zi=docs['E114-ZIP-BATCH2-AG07-ACTUAL.json']
 req(role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups'])) and role['actual_legal_replay']is False and zi['exact_member_row_equality']is True and zi['bindings']['producer_receipt_sha256']==plan['prior_pins']['E114-ZIP-BATCH2-ACTUAL.json'] and zp['groups_sha256']==zi['groups_sha256']==sha(canon(zp['groups'])),'exact archive proof pair')
 epin=plan['first_actual_proof_pins'];ep=e.decode(f.read(E120DIR+'/E120-GEN17-ACTUAL.json',epin['E120-GEN17-ACTUAL.json']));ei=e.decode(f.read(E120DIR+'/E120-AG07-ACTUAL.json',epin['E120-AG07-ACTUAL.json']));req(ei['producer_receipt_sha256']==epin['E120-GEN17-ACTUAL.json']and ei['exact_independent_raw_and_complete_ledger_equality']is True and ep['raw_game_ledger_sha256']==ei['raw_game_ledger_sha256']and ep['complete_game_ledger_sha256']==ei['complete_game_ledger_sha256']and ep['actual_worker_games_replayed']==480 and ep['actual_complete_paths_replayed']==475,'E120 actual prior independent proof')
 for n in ('E120-GEN17-EXIT.txt','E120-AG07-EXIT.txt'):req(f.read(E120DIR+'/'+n,sha(b'0\n'),2)==b'0\n','prior terminal exit0')
 for n,h in g.SRC.items():f.read(n,h)
 for n,h in e.CHESS.items():f.read('gen17-night/deps/chess/'+n,h)
 req(P(e.chess.__file__).resolve().parent==root/'gen17-night/deps/chess' and e.chess.__version__=='1.11.2' and {x.name for x in (root/'gen17-night/deps/chess').glob('*.py')}==set(e.CHESS),'exact chess dependence')
 shards=[]
 for x in todo:
  d=x['directory'];w=x['workers'];names={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(w)]};stderr={f'worker{i}.stderr'for i in range(w)}
  rr={k:v for k,v in idx.items()if k.startswith(d+'/')};req(set(rr)=={d+'/'+n for n in names} and rr=={a['path']:a for a in x['files']} and sha(canon([rr[k]for k in sorted(rr)]))==x['file_refs_sha256'],'immutable exact selected refs')
  gz=next(z for z in zp['groups']if z['scope_id']==P(d).name);rg=next(z for z in role['proved_groups']if z['container_sha256']==x['container_sha256']);req(gz['container_sha256']==x['container_sha256']and gz['all_container_path_refs_retained']==x['container_paths']==rg['paths']and gz['member_rows_sha256']==x['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(gz['member_rows'])),'exact archive role linkage')
  req({z['expected_ref']['path']:z['expected_ref']for z in gz['member_rows']if z['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'}==rr,'exact local alias refs')
  r=e.decode(f.read(d+'/REPORT.json',x['report_ref']['sha256'],x['report_ref']['bytes']));rd={k:r.get(k)for k in desc};req(rd==desc and r['training_authorized']is False and r['seeds']==[x['seed_start'],x['seed_end_inclusive']]and r['games_attempted']==x['attempts']and r['valid_complete_games']==x['complete']and r['workers']==w and r['eligible_local_candidates']==x['retained'],'exact homogeneous report')
  req(set(r['files'])==(names-{'REPORT.json'})|stderr and all(r['files'][n]==rr[d+'/'+n]['sha256']for n in names-{'REPORT.json'})and {z.name for z in (root/d).iterdir()}==names|stderr,'exact report/file membership')
  for n in stderr:req(r['files'][n]==sha(b'')and f.read(d+'/'+n,sha(b''),0)==b'','exact empty stderr')
  shards.append(prove_shard(f,d,r,rr,rg,guard))
 req(shards==p['shards'] and sha(canon(shards))==p['shards_sha256'],'exact producer/independent per-worker+shard digest equality')
 totals={k:sum(x[k]for x in shards)for k in ('actual_worker_games_replayed','actual_complete_paths_replayed','worker_path_plies','complete_duplicate_path_plies','worker_sample_rows','retained_rows_linked','excluded_rows_linked')}
 req((len(shards),sum(len(x['worker_ledgers'])for x in shards),totals['actual_worker_games_replayed'],totals['actual_complete_paths_replayed'],totals['retained_rows_linked'],totals['excluded_rows_linked'])==(2,14,960,959,17611,92)and all(p[k]==v for k,v in totals.items()),'exact cohort totals')
 def terminal():
  f.terminal();req(read(q.plan)==planraw and read(q.producer_receipt)==pb and read(q.producer_lease)==plb and read(q.verification_lease)==lb,'exact control drift');guard()
 terminal();out=P(q.out);req(out.parent.resolve().is_relative_to(root)and not out.exists(),'fresh scoped output')
 receipt=dict(schema='AG07_GEN17_HOMOGENEOUS_COHORT_TERMINAL_INDEPENDENT_V1',scope=SCOPE,source_run=RUN,agent='AG07',status='SCOPED_HOMOGENEOUS_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING',producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),verification_lease_sha256=sha(lb),exclusive_verification_lease=l['lease_id'],verifier_sha256=selfsha,plan_sha256=PLAN,shards_sha256=sha(canon(shards)),actual_shards_replayed=2,actual_worker_paths_replayed=14,**totals,exact_independent_per_worker_and_shard_ledger_equality=True,first_E120_prior_proof_replayed=False,old_teacher_game_feedback_bias_retained=True,no_alias_dedupe_authorized=True,teacher_recomputed=False,prior_holdout_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=65536,'receipt cap');guard()
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
