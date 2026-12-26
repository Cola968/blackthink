#!/usr/bin/env python3
"""Independent realized scout first4 historical source identity proof. No engine/search."""
import argparse,collections as C,datetime as dt,hashlib,math,os,pathlib,random,resource,time
import verify_gen17_first_prefix as g
import verify_early_prefix as e
P=pathlib.Path;chess=e.chess;req=e.req;sha=e.sha;canon=e.canon
RUN=g.RUN;SCOPE='GEN17_REALIZED_SCOUT_V2_CLASS_FIRST4';LEDGER=g.LEDGER
PLAN='58eb52b65e14712bd43357c5a45ade89a583d3a8d993b1793c67d64b63014652';CLASS='4c0d6fcba6fa9655447b32d6dbe7417a7152c3bee3b00189176e0c9375ebe9a4'
PRODUCER='35f750bee97e788a4e8cdf4f43410d559e14f5085b836dcab761602cb75c0360';HELPER='74cfb37c9fabae5fdcaaffc101af799b77ce7ad4fbaf30552ed6b93581deb2c8';EARLY='01da3d13a989b483577511ff6a5e8a1ad275cd5c83aeffb6d477ed213df9d88f'
SRC={'gen17-night/produce_scout_v4_realized_v2.py':'10813273c32f9be445e5f51335dd53d29cc4cf93ea911b9be3a4cd8ff57cac20','gen17-night/selfplay_equalgame_scout_realized.cpp':'15ff4768c44d046ea2fcd977d33136f37f46e1de9d225f3fddbe1d5c550ed078',**{k:g.SRC[k]for k in ('kaggle-partial-holdout/holdout_manifest.py','bt-feature-audit/asp-kaggle-source/opening_keys.py')}}
def opening(seed):
 b=chess.Board();r=random.Random(seed);moves=[]
 for token in g.BOOK[seed%12].split():
  m=b.parse_san(token);moves.append(m.uci());b.push(m)
 for _ in range(5+(seed//12)%2):
  legal=sorted(b.legal_moves,key=chess.Move.uci);preferred=[m for m in legal if b.piece_type_at(m.from_square)in(1,2,3)and not b.is_capture(m)and not b.gives_check(m)]
  m=r.choice(preferred or legal);moves.append(m.uci());b.push(m)
 return moves
def result(b):
 x=b.result(claim_draw=False)
 return '1/2-1/2'if x=='*'and(b.is_repetition(3)or b.is_fifty_moves())else x
def scout(b,s):
 req(s['nodes_scout']==20000 and s['scout_depth']>=2 and abs(s['scout_cp'])<=100 and not b.is_check() and bool(list(b.legal_moves)),'recorded accepted scout predicates (bestmove not stored)')
def game(x,seed,job,guard):
 req(set(x)=={'engine','index','moves','over','samples','stats'}and type(x['index'])is int and x['index']==seed and x['engine'].lower().startswith('blackthink')and x['over']in {'checkmate','stalemate','insufficient','75','50','threefold','ply-limit','opening_rejected'},'exact worker ID')
 ms=x['moves'];ss=x['samples'];s=x['stats'];n=len(job);req(type(ms)is list and n in (11,12)and n<=len(ms)<=300 and ms[:n]==job and type(ss)is list,'exact seeded opening/ply cap')
 req(set(s)=={'nodes_sampled','nodes_fast','searches_sampled','searches_fast','seconds_sampled','seconds_fast','game_seconds','nodes_are_real','nodes_scout','scout_cp','scout_depth','scout_accepted'}and s['nodes_are_real']is True and type(s['scout_accepted'])is bool and type(s['scout_cp'])is int and all(type(s[k])is int and s[k]>=0 for k in ('nodes_scout','scout_depth','nodes_sampled','nodes_fast','searches_sampled','searches_fast'))and all(type(s[k])in (int,float)and math.isfinite(s[k])and s[k]>=0 for k in ('seconds_sampled','seconds_fast','game_seconds')),'exact telemetry')
 accepted=s['scout_accepted'];req((x['over']=='opening_rejected') is (not accepted) and (accepted or(ms==job and not ss and s['nodes_fast']==s['nodes_sampled']==s['searches_fast']==s['searches_sampled']==0)),'reject is opening-only')
 req([z['ply']for z in ss]==(list(range(n,len(ms),5))if accepted else[])and all(type(z['ply'])is int and set(z)=={'ply','cp','mate','bestmove','actual_nodes','depth'}for z in ss),'sample schedule')
 sample={z['ply']:z for z in ss};b=chess.Board();h=hashlib.sha256();path_n=diff=0;data=[]
 for j,u in enumerate(ms):
  guard();req(result(b)=='*'if j>=n else not b.is_game_over(claim_draw=False),'move after realized terminal');m=g.move(b,u)
  if j==n:scout(b,s)
  if j in sample:
   z=sample[j];g.move(b,z['bestmove']);diff+=z['bestmove']!=u
   cp,mt=z['cp'],z['mate'];req(type(z['actual_nodes'])is int and z['actual_nodes']>0 and type(z['depth'])is int and z['depth']>=0 and ((z['depth']==0 and cp is None and mt is None)or (z['depth']>0 and ((cp is None and type(mt)is int)or(mt is None and type(cp)is int)))),'separate teacher telemetry/sample shape')
   data.append((z,b.fen(en_passant='legal'),int(b.occupied).bit_count(),b.turn,sha(e.canonical25(b))))
  b.push(m)
  if j>=9:h.update(e.canonical25(b));path_n+=1
 if accepted and len(ms)==n:scout(b,s)
 req(s['searches_sampled']==len(ss)and s['searches_fast']==len(ms)-n and s['nodes_sampled']==sum(z['actual_nodes']for z in ss),'exact separate game/teacher sample telemetry')
 outcome=result(b)if accepted else'OPENING_ONLY';req(not accepted or((outcome=='*')==(x['over']=='ply-limit')and(outcome!='*'or len(ms)==300)),'realized final terminal')
 counts=C.Counter({'opening_accepted'if accepted else'opening_rejected':1});cand=[]
 if accepted:
  counts['games_'+outcome]+=1
  if outcome=='*':counts['unresolved_games_excluded']+=1
  else:
   for z,fen,pieces,turn,key in data:
    counts['sampled_terminal_games']+=1
    if z['cp']is None or z['depth']<2 or abs(z['cp'])>1000:counts['excluded_mate_or_extreme_or_incomplete']+=1;continue
    if z['actual_nodes']!=40000:counts['excluded_nonexact_nodes']+=1;continue
    cand.append(dict(fen=fen,game_id=f'GEN17-SELF-NNUE-{seed}',ply=z['ply'],teacher_cp_stm=z['cp'],actual_nodes=z['actual_nodes'],depth=z['depth'],bestmove=z['bestmove'],game_result_white=outcome,outcome_stm=.5 if outcome=='1/2-1/2'else float((outcome=='1-0')==turn),phase='opening'if z['ply']<24 else'endgame'if pieces<=12 else'middlegame',split='devval'if hashlib.sha256(f'GEN17-DEV-SPLIT-V1:{seed}'.encode()).digest()[0]<32 else'train_candidate',pieces=pieces,stm='white'if turn else'black',network_symmetry_sha256=key))
 return dict(seed=seed,plies=len(ms),opening_plies=n,gameplay_plies=len(ms)-n,samples=len(ss),post_ply9_paths=path_n,ordered_25B_paths_sha256=h.hexdigest(),result=outcome,termination=x['over'],nodes_sampled=s['nodes_sampled'],nodes_fast=s['nodes_fast'],nodes_scout=s['nodes_scout'],scout_accepted=accepted,teacher_game_move_disagreements=diff),cand,counts
def replay(ms,n,guard):
 b=chess.Board();h=hashlib.sha256();cnt=0
 for j,u in enumerate(ms):
  guard();req(result(b)=='*'if j>=n else not b.is_game_over(claim_draw=False),'complete realized terminal');b.push(g.move(b,u))
  if j>=9:h.update(e.canonical25(b));cnt+=1
 return result(b),h.hexdigest(),cnt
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
def prove(f,x,rr,report,guard):
 d=x['directory'];lo=x['seed_start'];N=x['attempts'];W=x['workers']
 def get(n):z=rr[d+'/'+n];return f.read(z['path'],z['sha256'],z['bytes'])
 jobs=e.decode(get('jobs.json'));req(len(jobs)==N and [x[0]for x in jobs]==list(range(lo,lo+N)),'exact planned seed order')
 for i,ms in jobs:guard();req(type(i)is int and ms==opening(i),'exact independently regenerated opening')
 req(len({tuple(m)for _,m in jobs})>=N*.95,'opening diversity');jm=dict(jobs);games={};led={};cands={};cnt=C.Counter();workers=[]
 for w in range(W):
  name=f'worker{w}.jsonl';rs=e.rows(get(name));req([a['index']for a in rs]==worker_order(jobs,lo,w,W),'exact shuffled length-balance worker order');wr=[]
  for a in rs:
   i=a['index'];req(i not in games,'duplicate attempt');z,cc,t=game(a,i,jm[i],guard);games[i]=a;led[i]=z;cands[i]=cc;cnt.update(t);wr.append(z)
  workers.append({**rr[d+'/'+name],'rows':len(wr),'accepted':sum(z['scout_accepted']for z in wr),'opening_rejected':sum(not z['scout_accepted']for z in wr),'accepted_with_gameplay':sum(z['scout_accepted']and z['gameplay_plies']>0 for z in wr),'gameplay_plies':sum(z['gameplay_plies']for z in wr),'plies':sum(z['plies']for z in wr),'samples':sum(z['samples']for z in wr),'post_ply9_paths':sum(z['post_ply9_paths']for z in wr),'ordered_seed_sha256':sha(canon([z['seed']for z in wr])),'ordered_game_ledger_sha256':sha(canon(wr))})
 req(set(games)==set(jm),'exact worker attempts')
 cl=e.rows(get('games-complete.jsonl'));want=[dict(seed=i,result=led[i]['result'],moves=games[i]['moves'],termination=games[i]['over'])for i in sorted(games)if led[i]['scout_accepted']and led[i]['result']!='*'];req(canon(cl)==canon(want) and len(cl)==x['complete'],'exact accepted terminal subset')
 complete=[]
 for z in cl:
  i=z['seed'];res,h,n=replay(z['moves'],len(jm[i]),guard);req(res==z['result'] and h==led[i]['ordered_25B_paths_sha256']and n==led[i]['post_ply9_paths'],'independently replay duplicate complete path')
  complete.append(dict(seed=i,plies=len(z['moves']),post_ply9_paths=n,ordered_25B_paths_sha256=h))
 raw=[led[i]for i in sorted(led)];candidate=[z for i in sorted(cands)for z in cands[i]];retained=e.rows(get('retained.jsonl'));excluded=e.rows(get('excluded.jsonl'));cnt.update(link(candidate,retained,excluded))
 req(dict(cnt)==report['counts'] and len(retained)==x['retained'] and len(excluded)==x['expected_excluded'],'exact retained/excluded counts')
 sample=sum(z['nodes_sampled']for z in raw);fast=sum(z['nodes_fast']for z in raw);scout_n=sum(z['nodes_scout']for z in raw)
 req((sample,fast,scout_n,sample+fast+scout_n)==(report['all_teacher_actual_nodes'],report['all_game_actual_nodes'],report['all_scout_actual_nodes'],report['all_actual_nodes'])and sum(z['nodes_sampled']for z in raw if z['scout_accepted']and z['result']!='*')==report['sample_nodes_terminal_games'],'actual separate node totals')
 for k,fn in [('split_counts',lambda z:z['split']),('phase',lambda z:z['phase']),('side',lambda z:z['stm']),('material_piece_count_bins4',lambda z:str(z['pieces']//4*4)),('abs_cp_bins100',lambda z:str(abs(z['teacher_cp_stm'])//100*100))]:req(dict(C.Counter(fn(z)for z in retained))==report[k],'retained report cell')
 req((cnt['opening_accepted'],cnt['opening_rejected'],cnt['games_*'],cnt['sampled_terminal_games'])==(x['accepted'],x['opening_rejected'],x['unresolved'],x['terminal_sample_rows']),'actual attempt counts')
 return dict(directory=d,report_sha256=x['report_ref']['sha256'],container_sha256=x['container_sha256'],container_paths=x['container_paths'],actual_worker_attempts_replayed=len(raw),actual_gameplay_accepted=x['accepted'],actual_accepted_with_gameplay=sum(z['scout_accepted']and z['gameplay_plies']>0 for z in raw),actual_gameplay_plies=sum(z['gameplay_plies']for z in raw),actual_opening_only_rejected=x['opening_rejected'],actual_gameplay_unresolved=x['unresolved'],actual_complete_paths_replayed=len(complete),actual_planned_openings_regenerated=N,worker_path_plies=sum(z['plies']for z in raw),accepted_worker_path_plies=sum(z['plies']for z in raw if z['scout_accepted']),rejected_opening_path_plies=sum(z['plies']for z in raw if not z['scout_accepted']),complete_duplicate_path_plies=sum(z['plies']for z in complete),worker_sample_rows=sum(z['samples']for z in raw),terminal_sample_rows=x['terminal_sample_rows'],teacher_game_move_disagreements=sum(z['teacher_game_move_disagreements']for z in raw),reported_teacher_nodes=sample,reported_game_nodes=fast,reported_scout_nodes=scout_n,retained_rows_linked=len(retained),excluded_rows_linked=len(excluded),report_counts=dict(cnt),raw_game_ledger_sha256=sha(canon(raw)),complete_game_ledger_sha256=sha(canon(complete)),file_refs_sha256=x['file_refs_sha256'],worker_ledgers=workers)
def plancheck(plan,classes):
 req(plan['schema']=='AG04_GEN17_REALIZED_FIRST4_PLAN_V1' and plan['scope']==SCOPE and plan['source_run']==RUN and plan['status']=='METADATA_ONLY_DRAFT' and plan['raw_body_reads']==0 and plan['all_prior_coverage_complete']is False and plan['global_historical_clearance']is False and plan['class_plan_sha256']==CLASS,'fixed metadata plan')
 cc=classes['classes'];req(len(cc)==11 and classes['classes_sha256']==sha(canon(cc)) and plan['all_report_class_counts_sha256']==sha(canon(plan['all_report_class_counts'])),'exact all class partition')
 cl=max(cc,key=lambda a:a['attempts']);req(cl['shards']==207 and cl['attempts']==247920 and cl['class_sha256']==plan['selected_class_sha256'] and cl['descriptor']==plan['selected_class_descriptor'] and cl['descriptor']['producer_sha256']==SRC['gen17-night/produce_scout_v4_realized_v2.py']and cl['descriptor']['engine_source_sha256']==SRC['gen17-night/selfplay_equalgame_scout_realized.cpp'],'exact largest realized class')
 todo=plan['selected_shards'];req(plan['selected_shards_sha256']==sha(canon(todo))and [(x['seed_start'],x['attempts'],x['accepted'],x['opening_rejected'],x['complete'],x['workers'])for x in todo]==[(244752080,1200,433,767,401,6),(244753280,1200,421,779,399,8),(244754480,1200,439,761,427,8),(244755680,1200,435,765,416,8)],'exact selected first4 scope')
 for x,r in zip(todo,cl['reports'][:4]):req(all(x[k]==v for k,v in r.items())and x['file_refs_sha256']==sha(canon(x['files'])),'selected exact file refs')
 return todo,cl['descriptor']
def main():
 a=argparse.ArgumentParser()
 for k in ('root','plan','class-plan','producer','producer-lease','producer-receipt','verification-lease','verification-lease-sha256','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 def read(n,cap=4*2**20):
  f=root/n;req(f.resolve()==f and f.is_file()and f.stat().st_size<=cap,'bounded pinned control');return f.read_bytes()
 req(sha(read(q.producer))==PRODUCER and sha(P(g.__file__).read_bytes())==HELPER and sha(P(e.__file__).read_bytes())==EARLY,'exact producer/independent replay helpers')
 planraw=read(q.plan);classraw=read(q.class_plan);req(sha(planraw)==PLAN and sha(classraw)==CLASS,'exact frozen plan/class metadata');plan=e.decode(planraw);classes=e.decode(classraw);todo,desc=plancheck(plan,classes)
 pb=read(q.producer_receipt);plb=read(q.producer_lease);lb=read(q.verification_lease);req(sha(lb)==q.verification_lease_sha256,'exact external lease SHA');p=e.decode(pb);pl=e.decode(plb);l=e.decode(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc']);req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=e.now()<hi and 0<(hi-lo).total_seconds()<=900,'current verifier lease')
 selfsha=sha(P(__file__).read_bytes());expected=dict(schema='RAM_AG07_GEN17_REALIZED_FIRST4_TERMINAL_VERIFICATION_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],verifier_sha256=selfsha,independent_representative_helper_sha256=HELPER,independent_early_helper_sha256=EARLY,producer_sha256=PRODUCER,plan_sha256=PLAN,class_plan_sha256=CLASS,producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),producer_exit=0,no_active_gen17_realized_process=True,exclusive=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=3017867264,minimum_available_memory_bytes=1024**3,independent_realized_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and len(os.sched_getaffinity(0))==1,'exact root lease/CPU')
 resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));resource.setrlimit(resource.RLIMIT_CPU,(900,901));start=time.monotonic();deadline=start+(hi-e.now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();req(e.now()<hi and t<deadline,'absolute deadline')
  if t-last[0]>=1:
   st=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));req(st.f_bavail*st.f_frsize>=3017867264+65536 and mem>=1024**3,'live memory/storage');last[0]=t
 f=e.Reader(root,guard)
 req(p['schema']=='AG04_GEN17_REALIZED_FIRST4_PREFIX_RECEIPT_V1' and p['scope']==SCOPE and p['source_run']==RUN and p['status']=='SCOPED_REALIZED_PREFIX_PROOF_REVIEW_PENDING' and p['root_lease_sha256']==sha(plb) and p['verifier_sha256']==PRODUCER==pl['verifier_sha256'] and p['plan_sha256']==PLAN==pl['plan_sha256'] and p['class_plan_sha256']==CLASS==pl['class_plan_sha256'] and p['source_pins']==SRC==pl['source_pins'],'exact actual producer')
 for k in ('scout_search_recomputed','teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'):req(p[k]is False,'producer scope '+k)
 for k in ('scout_bestmove_not_archived','opening_only_rejects_not_full_gameplay','separate_teacher_source_semantics_retained','no_alias_dedupe_authorized','all_scoped_full_histories_legal'):req(p[k]is True,'producer scope '+k)
 old=e.decode(f.read(LEDGER+'/OUTER-B1-B5-INTEGRATED-LEDGER.json',plan['prior_ledger_sha256']));role=e.decode(f.read(LEDGER+'/REPORT-BACKED-ZIP-ROLE-COMPONENT.json',plan['archive_role_component_sha256']));req(old['all_scoped_b1_b5_byte_digests_independently_verified']is True and old['files_sha256']==sha(canon(old['files']))and role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups']))and role['actual_legal_replay']is False,'exact prior ledger/role')
 idx={x['path']:{k:x[k]for k in ('path','sha256','bytes')}for x in old['files']};pair=plan['selected_archive_proof_pair'];req(pair==next(a for a in role['actual_pairs']if a['index']==6),'exact actual archive pair')
 zp=e.decode(f.read(LEDGER+'/'+pair['producer']['path'],pair['producer']['sha256'],pair['producer']['bytes']));zi=e.decode(f.read(LEDGER+'/'+pair['independent']['path'],pair['independent']['sha256'],pair['independent']['bytes']));req(zi['producer_receipt_sha256']==pair['producer']['sha256']and zi['exact_group_member_rows_equality']is True and zp['groups_sha256']==zi['groups_sha256']==sha(canon(zp['groups'])),'exact independent archive batch6')
 for z in pair['terminals']:
  req(f.read(LEDGER+'/'+z['exit_path'],z['exit_sha256'],2)==b'0\n','actual prior child exit')
  w=e.decode(f.read(LEDGER+'/'+z['witness']['path'],z['witness']['sha256'],z['witness']['bytes']));req(w['actual_exit']==0 and w['no_active_process_group']is True and w['terminal_block_reason']is None,'exact actual prior child witness')
 for n,h in SRC.items():f.read(n,h)
 for n,h in e.CHESS.items():f.read('gen17-night/deps/chess/'+n,h)
 req(P(chess.__file__).resolve().parent==root/'gen17-night/deps/chess' and chess.__version__=='1.11.2' and {x.name for x in (root/'gen17-night/deps/chess').glob('*.py')}==set(e.CHESS),'exact chess dependence')
 shards=[]
 for x in todo:
  d=x['directory'];w=x['workers'];names={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(w)]};stderr={f'worker{i}.stderr'for i in range(w)}
  rr={k:v for k,v in idx.items()if k.startswith(d+'/')};req(set(rr)=={d+'/'+n for n in names} and rr=={a['path']:a for a in x['files']}and sha(canon([rr[k]for k in sorted(rr)]))==x['file_refs_sha256'],'exact immutable selected refs')
  gz=next(z for z in zp['groups']if z['scope_id']==P(d).name);rg=next(z for z in role['proved_groups']if z['container_sha256']==x['container_sha256']);req(gz['container_sha256']==x['container_sha256']and gz['all_container_path_refs_retained']==x['container_paths']==rg['paths']and gz['member_rows_sha256']==x['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(gz['member_rows'])),'exact member role proof')
  req({z['expected_ref']['path']:z['expected_ref']for z in gz['member_rows']if z['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'}==rr,'exact local alias refs')
  r=e.decode(f.read(d+'/REPORT.json',x['report_ref']['sha256'],x['report_ref']['bytes']));req({k:r.get(k)for k in desc}==desc and r['training_authorized']is False and r['seeds']==[x['seed_start'],x['seed_end_inclusive']]and r['games_attempted']==x['attempts']and r['valid_complete_games']==x['complete']and r['workers']==w and r['eligible_local_candidates']==x['retained']and r['counts']['opening_accepted']==x['accepted']and r['counts']['opening_rejected']==x['opening_rejected'],'exact source report')
  req(set(r['files'])==(names-{'REPORT.json'})|stderr and all(r['files'][n]==rr[d+'/'+n]['sha256']for n in names-{'REPORT.json'})and {z.name for z in (root/d).iterdir()}==names|stderr,'exact report file membership')
  for n in stderr:req(r['files'][n]==sha(b'')and f.read(d+'/'+n,sha(b''),0)==b'','exact empty stderr')
  shards.append(prove(f,x,rr,r,guard))
 req(shards==p['shards'] and sha(canon(shards))==p['shards_sha256'],'exact independently recomputed per-worker and shard digests')
 keys=('actual_worker_attempts_replayed','actual_gameplay_accepted','actual_accepted_with_gameplay','actual_gameplay_plies','actual_opening_only_rejected','actual_gameplay_unresolved','actual_complete_paths_replayed','actual_planned_openings_regenerated','worker_path_plies','accepted_worker_path_plies','rejected_opening_path_plies','complete_duplicate_path_plies','worker_sample_rows','terminal_sample_rows','teacher_game_move_disagreements','reported_teacher_nodes','reported_game_nodes','reported_scout_nodes','retained_rows_linked','excluded_rows_linked')
 total={k:sum(z[k]for z in shards)for k in keys}
 req(len(shards)==4 and sum(len(x['worker_ledgers'])for x in shards)==30 and tuple(total[k]for k in ('actual_worker_attempts_replayed','actual_gameplay_accepted','actual_opening_only_rejected','actual_gameplay_unresolved','actual_complete_paths_replayed','retained_rows_linked','excluded_rows_linked'))==(4800,1728,3072,85,1643,35541,717)and all(p[k]==v for k,v in total.items()),'exact cohort totals')
 def terminal():
  f.terminal();req(read(q.plan)==planraw and read(q.class_plan)==classraw and read(q.producer_receipt)==pb and read(q.producer_lease)==plb and read(q.verification_lease)==lb,'exact control drift');guard()
 terminal();out=P(q.out);req(out.parent.resolve().is_relative_to(root)and not out.exists(),'fresh scoped output')
 receipt=dict(schema='AG07_GEN17_REALIZED_FIRST4_TERMINAL_INDEPENDENT_V1',scope=SCOPE,source_run=RUN,agent='AG07',status='SCOPED_REALIZED_PREFIX_PROOF_INDEPENDENT_REVIEW_PENDING',producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),verification_lease_sha256=sha(lb),exclusive_verification_lease=l['lease_id'],verifier_sha256=selfsha,plan_sha256=PLAN,class_plan_sha256=CLASS,shards_sha256=sha(canon(shards)),actual_shards_replayed=4,actual_worker_paths_replayed=30,**total,exact_independent_per_worker_and_shard_ledger_equality=True,scout_search_recomputed=False,scout_bestmove_not_archived=True,opening_only_rejects_not_full_gameplay=True,separate_teacher_source_semantics_retained=True,no_alias_dedupe_authorized=True,teacher_recomputed=False,prior_holdout_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=65536,'receipt cap');guard()
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
