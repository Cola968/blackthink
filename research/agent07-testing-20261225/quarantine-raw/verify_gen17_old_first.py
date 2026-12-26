#!/usr/bin/env python3
"""Independent old prospective classes1–7 first-shard replay; no raw before separate actual lease."""
import argparse,collections as C,datetime as dt,hashlib,math,os,pathlib,resource,time
import verify_gen17_realized as v
e=v.e;g=v.g;P=pathlib.Path;sha=v.sha;canon=v.canon;req=v.req;chess=v.chess
RUN=v.RUN;LEDGER=v.LEDGER;CLASS=v.CLASS;HELPER=v.HELPER;EARLY=v.EARLY
CORE='1e9861ea333416acee100e3a30e2baf83892898e6098bc06f29a3408e06f369b'
PLAN='34f98f8e63931d48e6d6112ddb3d8b1e5a3171bba8cbadc5c90d17ddf229aad4'
PRODUCER='827b22a7875a5eb433bcc8fefb5354416c327bd47dd4bd24537b1890b18c3b1b'
FOLDER='day25-expansion/agent04-gen17-realized-proof/'
RELATE=dict(attempts='actual_worker_attempts_replayed',accepted='actual_gameplay_accepted',opening_rejected='actual_opening_only_rejected',complete='actual_complete_paths_replayed',unresolved='actual_gameplay_unresolved',terminal_sample_rows='terminal_sample_rows',retained='retained_rows_linked',expected_excluded='excluded_rows_linked')
def scope(i):return f'GEN17_OLD_PROSPECTIVE_CLAIM_FIRST_SHARD_CLASS{i}'
def select(plan,classes,i):
 req(type(i)is int and 1<=i<=7,'distinct class index')
 req(plan['schema']=='AG04_GEN17_OLD_CLASSES1_7_METADATA_PLAN_V1' and plan['scope']=='GEN17_OLD_PROSPECTIVE_CLAIM_CLASSES1_7_DISTINCT'and plan['status']=='METADATA_ONLY_DRAFT' and plan['class_plan_sha256']==CLASS and plan['source_run']==RUN and plan['raw_body_reads']==0,'fixed plan')
 scopes=plan['ordered_distinct_scopes'];req(len(scopes)==7 and [s['class_index']for s in scopes]==list(range(1,8))and plan['ordered_distinct_scopes_sha256']==sha(canon(scopes)),'seven exact scopes')
 allrows=[]
 for j,s in enumerate(scopes,1):
  cl=classes['classes'][j];rows=s['ordered_shards'];pol=s['semantics']
  req(len(rows)==len(cl['reports'])==cl['shards'] and s['class_sha256']==cl['class_sha256'] and s['descriptor']==cl['descriptor'] and s['ordered_shards_sha256']==sha(canon(rows)) and s['first_gate_shard_sha256']==sha(canon(rows[0]))and s['first_gate_shard']==rows[0]['directory']and s['first_gate_actual_dual_terminal_required']is True,'exact class gate')
  req(all(all(x[k]==z for k,z in y.items()) and x['file_refs_sha256']==sha(canon(x['files'])) for x,y in zip(rows,cl['reports'])),'exact report refs')
  req(pol['scout']is(j>=5)and pol['sample_is_played_move']is(j<=2)and pol['teacher_nodes']==(20000 if j<=4 else 40000)and pol['split']==('INDEX_MOD8'if j==1 else'GAME_HASH_SPLIT')and pol['worker_order']==('LENGTH_FAMILY_SEEDED_SHUFFLE_STRIPE'if j>=6 else'LENGTH_FAMILY_ORIGINAL_STRIPE')and pol['terminal_policy']=='PYTHON_CLAIM_DRAW_TRUE_ARCHIVED'and pol['archived_disposition_only']is True and pol['prior_holdout_selection_recomputed']is False,'distinct source semantics')
  allrows.extend(rows)
 req(len(allrows)==len({x['directory']for x in allrows})==18 and sum(x['attempts']for x in allrows)==32600,'finite exact partition')
 s=scopes[i-1];return s,s['ordered_shards'][0]
def source_pins(s):return {s['producer_source_ref']['path']:s['producer_source_ref']['sha256'],s['driver_source_ref']['path']:s['driver_source_ref']['sha256'],**{k:v.SRC[k]for k in ('kaggle-partial-holdout/holdout_manifest.py','bt-feature-audit/asp-kaggle-source/opening_keys.py')}}
def game(x,seed,job,pol,guard):
 scout_mode=pol["scout"];bias=pol["sample_is_played_move"]
 req(set(x)=={'engine','index','moves','over','samples','stats'}and type(x['index'])is int and x['index']==seed and x['engine'].lower().startswith('blackthink')and x['over']in {'checkmate','stalemate','insufficient','75','50','50claim','threefold','threefold-next','ply-limit','opening_rejected'},'exact worker ID')
 ms=x['moves'];ss=x['samples'];s=x['stats'];n=len(job);req(type(ms)is list and n in (11,12)and n<=len(ms)<=300 and ms[:n]==job and type(ss)is list,'exact seeded opening/ply cap')
 req(set(s)==({'nodes_sampled','nodes_fast','searches_sampled','searches_fast','seconds_sampled','seconds_fast','game_seconds','nodes_are_real'}|({'nodes_scout','scout_cp','scout_depth','scout_accepted'}if scout_mode else set()))and s['nodes_are_real']is True and (not scout_mode or(type(s['scout_accepted'])is bool and type(s['scout_cp'])is int and type(s['nodes_scout'])is int and s['nodes_scout']>=0 and type(s['scout_depth'])is int and s['scout_depth']>=0)) and all(type(s[k])is int and s[k]>=0 for k in ('nodes_sampled','nodes_fast','searches_sampled','searches_fast'))and all(type(s[k])in (int,float)and math.isfinite(s[k])and s[k]>=0 for k in ('seconds_sampled','seconds_fast','game_seconds')),'exact telemetry')
 accepted=s.get('scout_accepted',True);req((x['over']=='opening_rejected') is (not accepted) and (accepted or(ms==job and not ss and s['nodes_fast']==s['nodes_sampled']==s['searches_fast']==s['searches_sampled']==0)),'reject is opening-only')
 req([z['ply']for z in ss]==(list(range(n,len(ms),5))if accepted else[])and all(type(z['ply'])is int and set(z)=={'ply','cp','mate','bestmove','actual_nodes','depth'}for z in ss),'sample schedule')
 sample={z['ply']:z for z in ss};b=chess.Board();h=hashlib.sha256();path_n=diff=0;data=[]
 for j,u in enumerate(ms):
  guard();req(not b.is_game_over(claim_draw=False),'move after automatic terminal');m=g.move(b,u)
  if scout_mode and accepted and j==n:v.scout(b,s)
  if j in sample:
   z=sample[j];g.move(b,z['bestmove']);req(not bias or z['bestmove']==u,'historical biased played sample');diff+=z['bestmove']!=u
   cp,mt=z['cp'],z['mate'];req(type(z['actual_nodes'])is int and z['actual_nodes']>0 and type(z['depth'])is int and z['depth']>=0 and ((z['depth']==0 and cp is None and mt is None)or (z['depth']>0 and ((cp is None and type(mt)is int)or(mt is None and type(cp)is int)))),'separate teacher telemetry/sample shape')
   data.append((z,b.fen(en_passant='legal'),int(b.occupied).bit_count(),b.turn,sha(e.canonical25(b))))
  b.push(m)
  if j>=9:h.update(e.canonical25(b));path_n+=1
 if scout_mode and accepted and len(ms)==n:v.scout(b,s)
 req(s['searches_sampled']==len(ss)and s['searches_fast']==len(ms)-n-(len(ss)if bias else 0) and s['nodes_sampled']==sum(z['actual_nodes']for z in ss),'exact separate game/teacher sample telemetry')
 req(not accepted or x['over']!='ply-limit' or len(ms)==300,'native ply cap')
 outcome=b.result(claim_draw=True)if accepted else'OPENING_ONLY'
 automatic=b.result(claim_draw=False)if accepted else'OPENING_ONLY'
 realized=v.result(b)if accepted else'OPENING_ONLY'
 prospective=accepted and outcome=='1/2-1/2' and realized=='*'
 native='OPENING_ONLY'if not accepted else '*'if x['over']=='ply-limit'else ('0-1'if b.turn else'1-0')if x['over']=='checkmate'else'1/2-1/2'
 counts=C.Counter({'opening_accepted'if accepted else'opening_rejected':1})if scout_mode else C.Counter();cand=[]
 if accepted:
  counts['games_'+outcome]+=1
  if outcome=='*':counts['unresolved_games_excluded']+=1
  else:
   for z,fen,pieces,turn,key in data:
    counts['sampled_terminal_games']+=1
    if z['cp']is None or z['depth']<2 or abs(z['cp'])>1000:counts['excluded_mate_or_extreme_or_incomplete']+=1;continue
    if z['actual_nodes']!=pol['teacher_nodes']:counts['excluded_nonexact_nodes']+=1;continue
    cand.append(dict(fen=fen,game_id=f'GEN17-SELF-NNUE-{seed}',ply=z['ply'],teacher_cp_stm=z['cp'],actual_nodes=z['actual_nodes'],depth=z['depth'],bestmove=z['bestmove'],game_result_white=outcome,outcome_stm=.5 if outcome=='1/2-1/2'else float((outcome=='1-0')==turn),phase='opening'if z['ply']<24 else'endgame'if pieces<=12 else'middlegame',split='devval'if (seed%8==0 if pol['split']=='INDEX_MOD8' else hashlib.sha256(f'GEN17-DEV-SPLIT-V1:{seed}'.encode()).digest()[0]<32) else'train_candidate',pieces=pieces,stm='white'if turn else'black',network_symmetry_sha256=key))
 return dict(seed=seed,plies=len(ms),opening_plies=n,gameplay_plies=len(ms)-n,samples=len(ss),post_ply9_paths=path_n,ordered_25B_paths_sha256=h.hexdigest(),result=outcome,automatic_result=automatic,realized_result=realized,prospective_claim_endpoint=prospective,native_result=native,native_python_result_mismatch=native!=outcome,termination=x['over'],nodes_sampled=s['nodes_sampled'],nodes_fast=s['nodes_fast'],nodes_scout=s.get('nodes_scout',0),scout_accepted=accepted,teacher_game_move_disagreements=diff),cand,counts
def replay(ms,n,guard):
 b=chess.Board();h=hashlib.sha256();cnt=0
 for j,u in enumerate(ms):
  guard();req(not b.is_game_over(claim_draw=False),'complete automatic terminal');b.push(g.move(b,u))
  if j>=9:h.update(e.canonical25(b));cnt+=1
 return b.result(claim_draw=True),h.hexdigest(),cnt
def link(candidates,retained,excluded):
 def key(x):return x['game_id'],x['ply']
 rr={key(x):x for x in retained};ee={key(x):x for x in excluded};req(len(rr)==len(retained)and len(ee)==len(excluded)and not(rr.keys()&ee.keys()),'distinct source dispositions')
 out=[];ex=[];seen=set();cnt=C.Counter()
 for x in candidates:
  k=key(x);req(k in rr or k in ee,'missing eligible row')
  if k in rr:req(canon(x)==canon(rr[k])and x['network_symmetry_sha256']not in seen,'retained exact source row');out.append(x);seen.add(x['network_symmetry_sha256'])
  else:
   z=ee[k];req(set(z)=={'game_id','ply','network_symmetry_sha256','reason'}and z['network_symmetry_sha256']==x['network_symmetry_sha256']and z['reason']in ('historical_AB','claude_frozen_union','canonical_duplicate_prior_or_current'),'excluded identity and reason');ex.append(z);cnt['excluded_'+z['reason']]+=1
 req(canon(out)==canon(retained)and canon(ex)==canon(excluded),'ordered source row coverage');return cnt
def worker_order(jobs,lo,w,N):
 length=11+w%2;ids=[i for i,m in jobs if len(m)==length];random.Random(lo+length+991).shuffle(ids);return ids[w//2::N//2]
def prove(f,s,x,rr,report,guard):
 pol=s["semantics"]
 d=x['directory'];lo=x['seed_start'];N=x['attempts'];W=x['workers']
 def get(n):z=rr[d+'/'+n];return f.read(z['path'],z['sha256'],z['bytes'])
 jobs=e.decode(get('jobs.json'));req(len(jobs)==N and [x[0]for x in jobs]==list(range(lo,lo+N)),'exact planned seed order')
 for i,ms in jobs:guard();req(type(i)is int and ms==v.opening(i),'exact independently regenerated opening')
 req(len({tuple(m)for _,m in jobs})>=N*.95,'opening diversity');jm=dict(jobs);games={};led={};cands={};cnt=C.Counter();workers=[]
 for w in range(W):
  name=f'worker{w}.jsonl';rs=e.rows(get(name));req([a['index']for a in rs]==(v.worker_order(jobs,lo,w,W)if pol['worker_order']=='LENGTH_FAMILY_SEEDED_SHUFFLE_STRIPE'else [i for i,ms in jobs if len(ms)==11+w%2][w//2::W//2]),'exact shuffled length-balance worker order');wr=[]
  for a in rs:
   i=a['index'];req(i not in games,'duplicate attempt');z,cc,t=game(a,i,jm[i],pol,guard);games[i]=a;led[i]=z;cands[i]=cc;cnt.update(t);wr.append(z)
  workers.append({**rr[d+'/'+name],'rows':len(wr),'accepted':sum(z['scout_accepted']for z in wr),'opening_rejected':sum(not z['scout_accepted']for z in wr),'prospective_claim_endpoints':sum(z['prospective_claim_endpoint']for z in wr),'native_python_result_mismatches':sum(z['native_python_result_mismatch']for z in wr),'plies':sum(z['plies']for z in wr),'samples':sum(z['samples']for z in wr),'ordered_seed_sha256':sha(canon([z['seed']for z in wr])),'ordered_game_ledger_sha256':sha(canon(wr))})
 req(set(games)==set(jm),'exact worker attempts')
 cl=e.rows(get('games-complete.jsonl'));want=[dict(seed=i,result=led[i]['result'],moves=games[i]['moves'],termination=games[i]['over'])for i in sorted(games)if led[i]['scout_accepted']and led[i]['result']!='*'];req(canon(cl)==canon(want) and len(cl)==x['complete'],'exact accepted terminal subset')
 complete=[]
 for z in cl:
  i=z['seed'];res,h,n=replay(z['moves'],len(jm[i]),guard);req(res==z['result'] and h==led[i]['ordered_25B_paths_sha256']and n==led[i]['post_ply9_paths'],'independently replay duplicate complete path')
  complete.append(dict(seed=i,plies=len(z['moves']),post_ply9_paths=n,ordered_25B_paths_sha256=h))
 raw=[led[i]for i in sorted(led)];candidate=[z for i in sorted(cands)for z in cands[i]];retained=e.rows(get('retained.jsonl'));excluded=e.rows(get('excluded.jsonl'));req(all(z['reason'] in pol['excluded_reasons'] for z in excluded),'old exclusion reasons');cnt.update(v.link(candidate,retained,excluded))
 req(dict(cnt)==report['counts'] and len(retained)==x['retained'] and len(excluded)==x['expected_excluded'],'exact retained/excluded counts')
 sample=sum(z['nodes_sampled']for z in raw);fast=sum(z['nodes_fast']for z in raw);scout_n=sum(z['nodes_scout']for z in raw)
 req(sample+fast+scout_n==report['all_actual_nodes'] and sum(z['nodes_sampled']for z in raw if z['scout_accepted']and z['result']!='*')==report['sample_nodes_terminal_games'],'exact archived node sums')
 if pol['report_separate_teacher_game_node_fields']:req(sample==report['all_teacher_actual_nodes']and fast==report['all_game_actual_nodes'],'separate nodes')
 if pol['scout']:req(scout_n==report['all_scout_actual_nodes'],'scout nodes')
 for k,fn in [('split_counts',lambda z:z['split']),('phase',lambda z:z['phase']),('side',lambda z:z['stm']),('material_piece_count_bins4',lambda z:str(z['pieces']//4*4)),('abs_cp_bins100',lambda z:str(abs(z['teacher_cp_stm'])//100*100))]:req(dict(C.Counter(fn(z)for z in retained))==report[k],'retained report cell')
 return dict(directory=d,report_sha256=x['report_ref']['sha256'],container_sha256=x['container_sha256'],container_paths=x['container_paths'],actual_worker_attempts_replayed=len(raw),actual_gameplay_accepted=sum(z['scout_accepted']for z in raw),actual_accepted_with_gameplay=sum(z['scout_accepted']and z['gameplay_plies']>0 for z in raw),actual_gameplay_plies=sum(z['gameplay_plies']for z in raw),actual_opening_only_rejected=sum(not z['scout_accepted']for z in raw),actual_gameplay_unresolved=sum(z['result']=='*'for z in raw),actual_complete_paths_replayed=len(complete),actual_planned_openings_regenerated=N,worker_path_plies=sum(z['plies']for z in raw),complete_duplicate_path_plies=sum(z['plies']for z in complete),worker_sample_rows=sum(z['samples']for z in raw),terminal_sample_rows=cnt['sampled_terminal_games'],teacher_game_move_disagreements=sum(z['teacher_game_move_disagreements']for z in raw),prospective_claim_endpoints=sum(z['prospective_claim_endpoint']for z in raw),native_python_result_mismatches=sum(z['native_python_result_mismatch']for z in raw),native_reason_counts=dict(C.Counter(z['termination']for z in raw)),reported_teacher_nodes=sample,reported_game_nodes=fast,reported_scout_nodes=scout_n,retained_rows_linked=len(retained),excluded_rows_linked=len(excluded),report_counts=dict(cnt),raw_game_ledger_sha256=sha(canon(raw)),complete_game_ledger_sha256=sha(canon(complete)),file_refs_sha256=x['file_refs_sha256'],worker_ledgers=workers)
def preflight(f,plan,s,x):
 old=e.decode(f.read(LEDGER+'/OUTER-B1-B5-INTEGRATED-LEDGER.json',plan['prior_ledger_sha256']));role=e.decode(f.read(LEDGER+'/REPORT-BACKED-ZIP-ROLE-COMPONENT.json',plan['archive_role_component_sha256']));req(old['all_scoped_b1_b5_byte_digests_independently_verified']is True and old['files_sha256']==sha(canon(old['files']))and role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups']))and role['actual_legal_replay']is False,'prior role links')
 pairs={z['index']:z for z in role['actual_pairs']};req(plan['archive_proof_pairs']==[pairs[2],pairs[3]],'exact prior archive pairs');j=x['archive_proof_pair_index'];a=pairs[j]
 zp=e.decode(f.read(LEDGER+'/'+a['producer']['path'],a['producer']['sha256'],a['producer']['bytes']));zi=e.decode(f.read(LEDGER+'/'+a['independent']['path'],a['independent']['sha256'],a['independent']['bytes']));req(zp['groups_sha256']==zi['groups_sha256']==sha(canon(zp['groups'])),'exact archive proof')
 if j==2:
  req(zi['bindings']['producer_receipt_sha256']==a['producer']['sha256']and zi['exact_member_row_equality']is True and len(a['exit_paths'])==2,'old batch2 independent')
  for n in a['exit_paths']:req(f.read(LEDGER+'/'+n,sha(b'0\n'),2)==b'0\n','actual prior exit0')
 else:
  req(j==3 and zi['producer_receipt_sha256']==a['producer']['sha256']and zi['exact_group_member_rows_equality']is True,'generic batch3 independent')
  for z in a['terminals']:
   req(f.read(LEDGER+'/'+z['exit_path'],z['exit_sha256'],2)==b'0\n','actual prior exit0')
   aw=e.decode(f.read(LEDGER+'/'+z['witness']['path'],z['witness']['sha256'],z['witness']['bytes']));req(aw['actual_exit']==0 and aw['no_active_process_group']is True and aw['terminal_block_reason']is None,'actual terminal witness')
 for n,h in source_pins(s).items():f.read(n,h)
 dd=x['directory'];w=x['workers'];names={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(w)]};stderr={f'worker{i}.stderr'for i in range(w)}
 rr={a['path']:{k:a[k]for k in ('path','sha256','bytes')}for a in old['files']if a['path'].startswith(dd+'/')};req(set(rr)=={dd+'/'+n for n in names}and rr=={a['path']:a for a in x['files']}and sha(canon([rr[k]for k in sorted(rr)]))==x['file_refs_sha256'],'exact local artifact identities')
 z=next(y for y in zp['groups']if y['scope_id']==P(dd).name);rg=next(y for y in role['proved_groups']if y['container_sha256']==x['container_sha256']);req(rg['proof_pair']==j and z['container_sha256']==x['container_sha256']and z['all_container_path_refs_retained']==x['container_paths']==rg['paths']and z['member_rows_sha256']==x['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(z['member_rows'])) and {y['expected_ref']['path']:y['expected_ref']for y in z['member_rows']if y['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'}==rr,'exact archive/local byte role linkage')
 r=e.decode(f.read(dd+'/REPORT.json',x['report_ref']['sha256'],x['report_ref']['bytes']));desc=s['descriptor'];pol=s['semantics']
 req({k:r.get(k)for k in desc}==desc and r['counts']==x['report_counts'] and r['training_authorized']is False and r['seeds']==[x['seed_start'],x['seed_end_inclusive']]and r['games_attempted']==x['attempts']and r['valid_complete_games']==x['complete']and r['eligible_local_candidates']==x['retained']and r['workers']==w and r['seen_prior_canonical_keys']==x['original_seen_prior_canonical_keys']and r['known_historical_union']==x['original_historical_union_size'],'exact archived report')
 req(('all_teacher_actual_nodes'in r)==('all_game_actual_nodes'in r)==pol['report_separate_teacher_game_node_fields']and ('all_scout_actual_nodes'in r)==pol['report_scout_node_field']and ('used_parity_paths_sha256'in r)==pol['report_separate_teacher_game_node_fields']and 'static_technical_reserve_sha256'not in r and 'excluded_claude_frozen_union'not in r['counts'],'exact old source report semantics')
 req(set(r['files'])==(names-{'REPORT.json'})|stderr and all(r['files'][n]==rr[dd+'/'+n]['sha256']for n in names-{'REPORT.json'})and {z.name for z in (f.root/dd).iterdir()}==names|stderr,'exact original file set')
 for n in stderr:req(r['files'][n]==sha(b'')and f.read(dd+'/'+n,sha(b''),0)==b'','exact empty stderr')
 return rr,r
def main():
 a=argparse.ArgumentParser()
 for k in ('root','producer-lease','producer-receipt','producer-exit','verification-lease','verification-lease-sha256','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 def read(n,cap=4*2**20):
  f=root/n;req(f.is_relative_to(root)and f.resolve()==f and f.is_file()and f.stat().st_size<=cap,'bounded pinned control');return f.read_bytes()
 req(sha(read(FOLDER+'gen17_old_first.py'))==PRODUCER and sha(P(v.__file__).read_bytes())==CORE and sha(P(g.__file__).read_bytes())==HELPER and sha(P(e.__file__).read_bytes())==EARLY,'exact own helpers/producer')
 planraw=read(FOLDER+'GEN17-OLD-CLASSES1-7-PLAN.json');classraw=read('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json');req(sha(planraw)==PLAN and sha(classraw)==CLASS,'exact frozen plan/class metadata');plan=e.decode(planraw);classes=e.decode(classraw)
 pb=read(q.producer_receipt);plb=read(q.producer_lease);lb=read(q.verification_lease);xb=read(q.producer_exit,2);req(xb==b'0\n'and sha(lb)==q.verification_lease_sha256,'actual producer exit0 and external lease SHA');p=e.decode(pb);pl=e.decode(plb);l=e.decode(lb)
 i=l['class_index'];s,x=select(plan,classes,i);src=source_pins(s);bind=dict(class_index=i,class_sha256=s['class_sha256'],first_gate_shard_sha256=s['first_gate_shard_sha256'],source_semantics_sha256=sha(canon(s['semantics'])),python_claim_draw_true_archived=True,native_reason_separate=True,archived_disposition_only=True)
 lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc']);req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=e.now()<hi and 0<(hi-lo).total_seconds()<=900,'current separate verifier lease')
 selfsha=sha(P(__file__).read_bytes());expected=dict(schema='RAM_AG07_GEN17_OLD_CLASS_FIRST_SHARD_TERMINAL_VERIFICATION_LEASE_V1',scope=scope(i),source_run=RUN,coordinator='Ram Dotman',lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],verifier_sha256=selfsha,independent_representative_helper_sha256=HELPER,independent_early_helper_sha256=EARLY,producer_sha256=PRODUCER,plan_sha256=PLAN,class_plan_sha256=CLASS,producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),producer_exit=0,no_active_gen17_old_process=True,independent_realized_core_sha256=CORE,**bind,source_pins=src,producer_exit_sha256=sha(xb),cpu=l['cpu'],output_path=str(P(q.out).absolute()),exclusive=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=3017867264,minimum_available_memory_bytes=1024**3,independent_old_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and type(l['cpu'])is int and l['cpu'] in os.sched_getaffinity(0),'exact current distinct root lease')
 os.sched_setaffinity(0,{l['cpu']});resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));resource.setrlimit(resource.RLIMIT_CPU,(900,901));start=time.monotonic();deadline=start+(hi-e.now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();req(e.now()<hi and t<deadline,'absolute deadline')
  if t-last[0]>=1:
   st=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));req(st.f_bavail*st.f_frsize>=3017867264+65536 and mem>=1024**3,'live memory/storage');last[0]=t
 f=e.Reader(root,guard);f.read(FOLDER+'gen17_old_first.py',PRODUCER)
 req(pl['schema']=='RAM_AG04_GEN17_OLD_CLASS_FIRST_SHARD_PROOF_LEASE_V1' and pl['cpu']==l['cpu'] and pl['exclusive']is True and pl['no_other_heavy_jobs']is True and pl['max_cpu_threads']==1 and pl['output_path']==str((root/q.producer_receipt).absolute()),'producer lease scope')
 req(p['schema']=='AG04_GEN17_OLD_CLASS_FIRST_SHARD_PREFIX_RECEIPT_V1'and p['scope']==scope(i)and p['source_run']==RUN and p['status']=='SCOPED_OLD_PREFIX_PROOF_REVIEW_PENDING'and p['root_lease_sha256']==sha(plb)and p['verifier_sha256']==pl['verifier_sha256']==PRODUCER and p['plan_sha256']==pl['plan_sha256']==PLAN and p['class_plan_sha256']==pl['class_plan_sha256']==CLASS and p['source_pins']==pl['source_pins']==src and all(canon(p[k])==canon(pl[k])==canon(z)for k,z in bind.items()),'actual producer receipt')
 for k in ('scout_search_recomputed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'):req(p[k]is False,'producer scope '+k)
 for k in ('opening_only_rejects_not_full_gameplay','no_alias_dedupe_authorized','all_scoped_full_histories_legal'):req(p[k]is True,'producer scope '+k)
 req(p['old_teacher_game_feedback_bias_retained']is s['semantics']['sample_is_played_move'],'historic feedback bias distinct')
 for n,h in e.CHESS.items():f.read('gen17-night/deps/chess/'+n,h)
 req(P(chess.__file__).resolve().parent==root/'gen17-night/deps/chess' and chess.__version__=='1.11.2' and {z.name for z in (root/'gen17-night/deps/chess').glob('*.py')}==set(e.CHESS),'exact chess dependence')
 rr,r=preflight(f,plan,s,x);z=prove(f,s,x,rr,r,guard)
 req(canon(z)==canon(p['shard']) and sha(canon(z))==p['shard_sha256'] and p['actual_shards_replayed']==1 and p['actual_worker_paths_replayed']==len(z['worker_ledgers'])==x['workers'] and all(z[k]==x[t]for t,k in RELATE.items()),'exact independently recomputed old shard/worker ledger')
 def terminal():
  f.terminal();req(read(FOLDER+'GEN17-OLD-CLASSES1-7-PLAN.json')==planraw and read('day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json')==classraw and read(q.producer_exit)==xb and read(q.producer_receipt)==pb and read(q.producer_lease)==plb and read(q.verification_lease)==lb,'exact control drift');guard()
 terminal();out=P(q.out);req(out.parent.resolve().is_relative_to(root)and not out.exists(),'fresh scoped output')
 metrics={k:t for k,t in z.items()if type(t)is int or k in ('native_reason_counts','report_counts','raw_game_ledger_sha256','complete_game_ledger_sha256')}
 receipt=dict(schema='AG07_GEN17_OLD_CLASS_FIRST_SHARD_TERMINAL_INDEPENDENT_V1',scope=scope(i),source_run=RUN,agent='AG07',status='SCOPED_OLD_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING',producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),verification_lease_sha256=sha(lb),exclusive_verification_lease=l['lease_id'],verifier_sha256=selfsha,plan_sha256=PLAN,class_plan_sha256=CLASS,**bind,source_pins=src,producer_exit_sha256=sha(xb),shard_sha256=sha(canon(z)),actual_shards_replayed=1,actual_worker_paths_replayed=len(z['worker_ledgers']),**metrics,exact_independent_per_worker_and_shard_ledger_equality=True,old_teacher_game_feedback_bias_retained=s['semantics']['sample_is_played_move'],opening_only_rejects_not_full_gameplay=True,no_alias_dedupe_authorized=True,teacher_recomputed=False,scout_search_recomputed=False,prior_holdout_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=65536,'receipt cap');guard()
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
