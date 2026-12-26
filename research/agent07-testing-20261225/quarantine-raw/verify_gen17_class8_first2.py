#!/usr/bin/env python3
# Independent class8 first2 verifier, no producer imports.
import argparse,datetime as dt,os,pathlib,resource,time
import verify_gen17_realized as v
e=v.e;g=v.g;P=pathlib.Path;sha=v.sha;canon=v.canon;req=v.req;chess=v.chess
RUN=v.RUN;LEDGER=v.LEDGER;SCOPE='GEN17_REALIZED_SCOUT_V1_CLASS8_ALL40';CLASS=v.CLASS;HELPER=v.HELPER;EARLY=v.EARLY;OLD_SOURCE="gen17-night/produce_scout_v4_realized_v2.py";NEW_SOURCE="gen17-night/produce_scout_v4_realized.py";SRC={k:h for k,h in v.SRC.items()if k!=OLD_SOURCE};SRC[NEW_SOURCE]="12893bf49602b3c8256d8da3c3ca30812ff3f84da80d7da811323a94e487f391"
CORE='1e9861ea333416acee100e3a30e2baf83892898e6098bc06f29a3408e06f369b'
PLAN='fbe192eead8d69321c3ad9dff31d233c925b20f6126f55f8bbe8f1b362f9c3f3'
PRODUCER='0b08169b7f43fcc4760c3642dd16397ba4ff5041666a5f44703408138bf84819'
PREVIOUS='7bc770b63d1e6d9835fe5de281e0c25cecda0119eb8cb3d3304d71b771875401'
FOLDER='day25-expansion/agent04-gen17-realized-proof/'
RELATE=dict(attempts='actual_worker_attempts_replayed',accepted='actual_gameplay_accepted',opening_rejected='actual_opening_only_rejected',complete='actual_complete_paths_replayed',unresolved='actual_gameplay_unresolved',terminal_sample_rows='terminal_sample_rows',retained='retained_rows_linked',expected_excluded='excluded_rows_linked')
def verify_source(newer,older):
 # Independent line-level diff: exactly the four reserve lines and one report field.
 lines=newer.splitlines(keepends=True)
 reserve=[b"static_reserve=P/'static-tech-fresh-20261225/full-path-keys.txt'\n",b"assert sha(static_reserve)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50'\n",b"static_keys=static_reserve.read_text().splitlines();assert len(static_keys)==6023 and len(set(static_keys))==6023\n",b"seen.update(static_keys)\n"]
 req(all(lines.count(x)==1 for x in reserve),'exact reserve source lines')
 offset=lines.index(reserve[0]);req(lines[offset:offset+4]==reserve,'exact contiguous reserve block')
 del lines[offset:offset+4]
 field=b",'static_technical_reserve_sha256':sha(static_reserve)"
 body=b''.join(lines);req(body.count(field)==1 and body.replace(field,b'')==older,'only old reserve and report field absent')
def select(plan,classes,first,index):
 cl=classes['classes'][8];desc=cl['descriptor'];rows=plan['ordered_shards'];chunks=plan['chunks']
 req(plan['schema']=='AG04_GEN17_REALIZED_CLASS8_FULL_PLAN_V1' and plan['scope']==SCOPE and plan['source_run']==RUN and plan['status']=='METADATA_ONLY_DRAFT' and plan['raw_body_reads']==0 and plan['class9_comparison_plan_sha256']==PREVIOUS and plan['class_plan_sha256']==CLASS and plan['selected_class_descriptor']==desc and plan['selected_class_sha256']==cl['class_sha256'] and plan['producer_delta_old_missing_static_reserve_6023_and_report_field']is True and plan['prior_holdout_selection_recomputed']is False and plan['first2_requires_new_dual_actual_terminal']is True,'exact distinct full plan')
 req(len(rows)==len(cl['reports'])==40 and len(chunks)==20 and plan['ordered_shards_sha256']==sha(canon(rows)) and plan['chunks_sha256']==sha(canon(chunks)),'complete partition')
 req(desc['producer_sha256']==SRC[NEW_SOURCE] and {k:v for k,v in desc.items()if k!='producer_sha256'}=={k:v for k,v in first['selected_class_descriptor'].items()if k!='producer_sha256'} and not {x['directory']for x in rows}&{x['directory']for x in first['ordered_shards']} and all(244700000<=x['seed_start']<=x['seed_end_inclusive']<244752080 for x in rows),'separate namespace exact')
 for x,r in zip(rows,cl['reports']):req(all(x[k]==y for k,y in r.items()) and x['file_refs_sha256']==sha(canon(x['files'])),'exact report refs')
 for j,c in enumerate(chunks):
  lo=j*2;hi=lo+2;rs=rows[lo:hi];t={k:sum(z[k] for z in rs) for k in (*RELATE,'workers')}
  req(c==dict(index=j,start_ordinal=lo,end_ordinal_exclusive=hi,shard_rows_sha256=sha(canon(rs)),archive_proof_pair_indices=sorted({x['archive_proof_pair_index'] for x in rs}),totals=t,files=sum(len(z['files']) for z in rs),file_bytes=sum(y['bytes'] for z in rs for y in z['files']),worker_complete_plies_upper=300*(t['accepted']+t['complete'])+12*t['opening_rejected']),'no gap/skip')
 req(type(index)is int and index==0,'first2 only')
 c=chunks[index];return c,rows[c['start_ordinal']:c['end_ordinal_exclusive']],desc
def main():
 a=argparse.ArgumentParser()
 for k in ('root','producer-lease','producer-receipt','producer-exit','verification-lease','verification-lease-sha256','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 def read(n,cap=4*2**20):
  f=root/n;req(f.is_relative_to(root),'control path within root');req(f.resolve()==f and f.is_file()and f.stat().st_size<=cap,'bounded pinned control');return f.read_bytes()
 req(sha(read(FOLDER+'gen17_class8_first2.py'))==PRODUCER and sha(P(v.__file__).read_bytes())==CORE and sha(P(g.__file__).read_bytes())==HELPER and sha(P(e.__file__).read_bytes())==EARLY,'exact producer/independent replay helpers')
 planraw=read(FOLDER+'GEN17-REALIZED-CLASS8-PLAN.json');classraw=read('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json');req(sha(planraw)==PLAN and sha(classraw)==CLASS,'exact frozen plan/class metadata');plan=e.decode(planraw);classes=e.decode(classraw)
 pb=read(q.producer_receipt);plb=read(q.producer_lease);lb=read(q.verification_lease);req(sha(lb)==q.verification_lease_sha256,'exact external lease SHA');p=e.decode(pb);pl=e.decode(plb);l=e.decode(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc']);req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=e.now()<hi and 0<(hi-lo).total_seconds()<=900,'current verifier lease')
 xb=read(q.producer_exit,2);req(xb==b'0\n','actual producer exit0')
 prevraw=read(FOLDER+'GEN17-REALIZED-CLASS9-PLAN.json');req(sha(prevraw)==PREVIOUS,'metadata only comparison plan')
 index=l['chunk_index'];chunk,todo,desc=select(plan,classes,e.decode(prevraw),index)
 bind=dict(chunk_index=index,chunk_sha256=sha(canon(chunk)),class9_comparison_plan_sha256=PREVIOUS,old_static_reserve_6023_absent=True,archived_disposition_only=True)
 selfsha=sha(P(__file__).read_bytes());expected=dict(schema='RAM_AG07_GEN17_REALIZED_CLASS8_FIRST2_TERMINAL_VERIFICATION_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],verifier_sha256=selfsha,independent_representative_helper_sha256=HELPER,independent_early_helper_sha256=EARLY,producer_sha256=PRODUCER,plan_sha256=PLAN,class_plan_sha256=CLASS,producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),producer_exit=0,no_active_gen17_realized_process=True,independent_realized_core_sha256=CORE,**bind,producer_exit_sha256=sha(xb),cpu=l['cpu'],output_path=str(P(q.out).absolute()),exclusive=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=3017867264,minimum_available_memory_bytes=1024**3,independent_realized_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and type(l['cpu'])is int and l['cpu'] in os.sched_getaffinity(0),'exact root lease/CPU')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));resource.setrlimit(resource.RLIMIT_CPU,(900,901));start=time.monotonic();deadline=start+(hi-e.now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();req(e.now()<hi and t<deadline,'absolute deadline')
  if t-last[0]>=1:
   st=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));req(st.f_bavail*st.f_frsize>=3017867264+65536 and mem>=1024**3,'live memory/storage');last[0]=t
 f=e.Reader(root,guard)
 f.read(FOLDER+'GEN17-REALIZED-CLASS9-PLAN.json',PREVIOUS);f.read(FOLDER+'gen17_class8_first2.py',PRODUCER)
 req(pl['schema']=='RAM_AG04_GEN17_REALIZED_CLASS8_FIRST2_PROOF_LEASE_V1' and pl['cpu']==l['cpu'] and pl['exclusive']is True and pl['no_other_heavy_jobs']is True and pl['max_cpu_threads']==1 and pl['output_path']==str((root/q.producer_receipt).absolute()),'producer lease scope')
 req(p['schema']=='AG04_GEN17_REALIZED_CLASS8_FIRST2_PREFIX_RECEIPT_V1' and p['scope']==SCOPE and p['source_run']==RUN and p['status']=='SCOPED_REALIZED_PREFIX_PROOF_REVIEW_PENDING' and p['root_lease_sha256']==sha(plb) and p['verifier_sha256']==PRODUCER==pl['verifier_sha256'] and p['plan_sha256']==PLAN==pl['plan_sha256'] and p['class_plan_sha256']==CLASS==pl['class_plan_sha256'] and p['source_pins']==SRC==pl['source_pins'] and all(p[k]==pl[k]==z for k,z in bind.items()),'exact actual producer')
 for k in ('scout_search_recomputed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'):req(p[k]is False,'producer scope '+k)
 for k in ('scout_bestmove_not_archived','opening_only_rejects_not_full_gameplay','separate_teacher_source_semantics_retained','no_alias_dedupe_authorized','all_scoped_full_histories_legal'):req(p[k]is True,'producer scope '+k)
 old=e.decode(f.read(LEDGER+'/OUTER-B1-B5-INTEGRATED-LEDGER.json',plan['prior_ledger_sha256']));role=e.decode(f.read(LEDGER+'/REPORT-BACKED-ZIP-ROLE-COMPONENT.json',plan['archive_role_component_sha256']));req(old['all_scoped_b1_b5_byte_digests_independently_verified']is True and old['files_sha256']==sha(canon(old['files']))and role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups']))and role['actual_legal_replay']is False,'exact prior ledger/role')
 idx={x['path']:{k:x[k]for k in ('path','sha256','bytes')}for x in old['files']}
 pairs={z['index']:z for z in role['actual_pairs']};req(plan['archive_proof_pairs']==[pairs[j] for j in range(4,7)],'exact relevant archive pair plan')
 groups={}
 for j in chunk['archive_proof_pair_indices']:
  pair=pairs[j]
  zp=e.decode(f.read(LEDGER+'/'+pair['producer']['path'],pair['producer']['sha256'],pair['producer']['bytes']));zi=e.decode(f.read(LEDGER+'/'+pair['independent']['path'],pair['independent']['sha256'],pair['independent']['bytes']))
  req(zi['producer_receipt_sha256']==pair['producer']['sha256'] and zi['exact_group_member_rows_equality']is True and zp['groups_sha256']==zi['groups_sha256']==sha(canon(zp['groups'])),'exact independent archive batch')
  for z in pair['terminals']:
   req(f.read(LEDGER+'/'+z['exit_path'],z['exit_sha256'],2)==b'0\n','actual prior child exit')
   aw=e.decode(f.read(LEDGER+'/'+z['witness']['path'],z['witness']['sha256'],z['witness']['bytes']));req(aw['actual_exit']==0 and aw['no_active_process_group']is True and aw['terminal_block_reason']is None,'exact actual prior child witness')
  for z in zp['groups']:
   req(z['scope_id'] not in groups,'duplicate archive scope');groups[z['scope_id']]=(j,z)
 for n,h in SRC.items():f.read(n,h)
 old_source=f.read(OLD_SOURCE,v.SRC[OLD_SOURCE]);new_source=f.read(NEW_SOURCE,SRC[NEW_SOURCE])
 verify_source(old_source,new_source)

 for n,h in e.CHESS.items():f.read('gen17-night/deps/chess/'+n,h)
 req(P(chess.__file__).resolve().parent==root/'gen17-night/deps/chess' and chess.__version__=='1.11.2' and {x.name for x in (root/'gen17-night/deps/chess').glob('*.py')}==set(e.CHESS),'exact chess dependence')
 shards=[]
 for x in todo:
  d=x['directory'];w=x['workers'];names={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(w)]};stderr={f'worker{i}.stderr'for i in range(w)}
  rr={k:v for k,v in idx.items()if k.startswith(d+'/')};req(set(rr)=={d+'/'+n for n in names} and rr=={a['path']:a for a in x['files']}and sha(canon([rr[k]for k in sorted(rr)]))==x['file_refs_sha256'],'exact immutable selected refs')
  j,gz=groups[P(d).name];rg=next(z for z in role['proved_groups']if z['container_sha256']==x['container_sha256']);req(j==x['archive_proof_pair_index']==rg['proof_pair'] and gz['container_sha256']==x['container_sha256']and gz['all_container_path_refs_retained']==x['container_paths']==rg['paths']and gz['member_rows_sha256']==x['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(gz['member_rows'])),'exact member role proof')
  req({z['expected_ref']['path']:z['expected_ref']for z in gz['member_rows']if z['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'}==rr,'exact local alias refs')
  r=e.decode(f.read(d+'/REPORT.json',x['report_ref']['sha256'],x['report_ref']['bytes']));req({k:r.get(k)for k in desc}==desc and 'static_technical_reserve_sha256' not in r and r['training_authorized']is False and r['seeds']==[x['seed_start'],x['seed_end_inclusive']]and r['games_attempted']==x['attempts']and r['valid_complete_games']==x['complete']and r['workers']==w and r['eligible_local_candidates']==x['retained']and r['counts']['opening_accepted']==x['accepted']and r['counts']['opening_rejected']==x['opening_rejected'],'exact source report')
  req(set(r['files'])==(names-{'REPORT.json'})|stderr and all(r['files'][n]==rr[d+'/'+n]['sha256']for n in names-{'REPORT.json'})and {z.name for z in (root/d).iterdir()}==names|stderr,'exact report file membership')
  for n in stderr:req(r['files'][n]==sha(b'')and f.read(d+'/'+n,sha(b''),0)==b'','exact empty stderr')
  shards.append(v.prove(f,x,rr,r,guard))
 req(canon(shards)==canon(p['shards']) and sha(canon(shards))==p['shards_sha256'],'exact independently recomputed per-worker and shard digests')
 keys=('actual_worker_attempts_replayed','actual_gameplay_accepted','actual_accepted_with_gameplay','actual_gameplay_plies','actual_opening_only_rejected','actual_gameplay_unresolved','actual_complete_paths_replayed','actual_planned_openings_regenerated','worker_path_plies','accepted_worker_path_plies','rejected_opening_path_plies','complete_duplicate_path_plies','worker_sample_rows','terminal_sample_rows','teacher_game_move_disagreements','reported_teacher_nodes','reported_game_nodes','reported_scout_nodes','retained_rows_linked','excluded_rows_linked')
 total={k:sum(z[k]for z in shards)for k in keys}
 req(len(shards)==len(todo)==p['actual_shards_replayed'] and sum(len(x['worker_ledgers'])for x in shards)==chunk['totals']['workers']==p['actual_worker_paths_replayed'] and all(total[z]==chunk['totals'][k] for k,z in RELATE.items()) and all(type(p[k])is int and p[k]==z for k,z in total.items()) and total['worker_path_plies']+total['complete_duplicate_path_plies']<=chunk['worker_complete_plies_upper'],'exact cohort totals')
 def terminal():
  f.terminal();req(read(FOLDER+'GEN17-REALIZED-CLASS8-PLAN.json')==planraw and read('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json')==classraw and read(q.producer_exit)==xb and read(FOLDER+'GEN17-REALIZED-CLASS9-PLAN.json')==prevraw and read(q.producer_receipt)==pb and read(q.producer_lease)==plb and read(q.verification_lease)==lb,'exact control drift');guard()
 terminal();out=P(q.out);req(out.parent.resolve().is_relative_to(root)and not out.exists(),'fresh scoped output')
 receipt=dict(schema='AG07_GEN17_REALIZED_CLASS8_FIRST2_TERMINAL_INDEPENDENT_V1',scope=SCOPE,source_run=RUN,agent='AG07',status='SCOPED_REALIZED_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING',producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),verification_lease_sha256=sha(lb),exclusive_verification_lease=l['lease_id'],verifier_sha256=selfsha,plan_sha256=PLAN,class_plan_sha256=CLASS,shards_sha256=sha(canon(shards)),**bind,producer_exit_sha256=sha(xb),actual_shards_replayed=len(shards),actual_worker_paths_replayed=sum(len(x['worker_ledgers'])for x in shards),**total,exact_independent_per_worker_and_shard_ledger_equality=True,scout_search_recomputed=False,scout_bestmove_not_archived=True,opening_only_rejects_not_full_gameplay=True,separate_teacher_source_semantics_retained=True,no_alias_dedupe_authorized=True,teacher_recomputed=False,prior_holdout_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=65536,'receipt cap');guard()
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
