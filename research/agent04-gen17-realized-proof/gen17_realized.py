#!/usr/bin/env python3
"""Parameterized exact realized-scout class9 historical source/prefix proof. Fixed first4 plan; no new source or search."""
import argparse,collections,datetime as dt,hashlib,importlib.util,math,os,pathlib,random,resource,time
P=pathlib.Path;sha=lambda b:hashlib.sha256(b).hexdigest();REP_SHA='aff4ac7908f4892d345e1cf32a7e8a183819434f743022a0fb25ec8759371aba';REP=P(__file__).resolve().parent.parent/'agent04-gen17-representative-proof/gen17_prefix.py'
if sha(REP.read_bytes())!=REP_SHA:raise ValueError('reviewed representative helper mismatch')
spec=importlib.util.spec_from_file_location('AG04_gen17_rep_helper',REP);v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
h=v.h;need=h.need;canon=h.canon;parse=h.parse;now=h.now;chess=v.chess
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='GEN17_REALIZED_SCOUT_V2_CLASS_FIRST4';LEDGER='day25-expansion/agent05-quarantine-outer-inventory';CLASS_REL='day25-expansion/agent04-gen17-cohort-proof/GEN17-HOMOGENEOUS-COHORT-PLAN.json';PLAN_REL='day25-expansion/agent04-gen17-realized-proof/GEN17-REALIZED-FIRST4-PLAN.json';PLAN_SHA='58eb52b65e14712bd43357c5a45ade89a583d3a8d993b1793c67d64b63014652';CLASS_SHA='4c0d6fcba6fa9655447b32d6dbe7417a7152c3bee3b00189176e0c9375ebe9a4'
SRC={'gen17-night/produce_scout_v4_realized_v2.py':'10813273c32f9be445e5f51335dd53d29cc4cf93ea911b9be3a4cd8ff57cac20','gen17-night/selfplay_equalgame_scout_realized.cpp':'15ff4768c44d046ea2fcd977d33136f37f46e1de9d225f3fddbe1d5c550ed078',**{k:v.SRC[k]for k in ('kaggle-partial-holdout/holdout_manifest.py','bt-feature-audit/asp-kaggle-source/opening_keys.py')}}
MAX_OUT=512*1024;FLOOR=3017867264
SAMPLE=v.SAMPLE;STAT=v.STATS|{'nodes_scout','scout_cp','scout_depth','scout_accepted'};OVER={'checkmate','stalemate','insufficient','75','50','threefold','ply-limit','opening_rejected'}

def descriptor(q):return dict(producer_sha256=q['producer_sha256'],engine_source_sha256=q['engine_source_sha256'],engine_sha256=q['engine_sha256'],network_sha256=q['network_sha256'],config=q['config'],production_method=q.get('production_method'),random_plies_balanced=q.get('random_plies_balanced'),balanced_start_rule=q.get('balanced_start_rule'))
def plan_validate(plan,classes):
 need(plan['schema']=='AG04_GEN17_REALIZED_FIRST4_PLAN_V1'and plan['scope']==SCOPE and plan['source_run']==RUN and plan['status']=='METADATA_ONLY_DRAFT'and plan['raw_body_reads']==0 and plan['all_prior_coverage_complete']is False and plan['global_historical_clearance']is False and plan['no_source']is True and plan['no_labels']is True and plan['no_training']is True,'exact draft scope')
 need(plan['class_plan_sha256']==CLASS_SHA and len(classes['classes'])==11 and classes['classes_sha256']==sha(canon(classes['classes']))and plan['all_report_class_counts_sha256']==sha(canon(plan['all_report_class_counts'])),'exact all class partition pins')
 totals=collections.Counter();agg=plan['all_report_class_counts'];need([a['class_sha256']for a in agg]==[c['class_sha256']for c in classes['classes']],'exact class count identity')
 for a,c in zip(agg,classes['classes']):
  need(a['shards']==c['shards']and a['report_attempts']==c['attempts'] and a['report_complete']==c['complete'] and a['report_gameplay_accepted']+a['report_opening_only_rejected']==a['report_attempts'] and a['report_complete']+a['report_unresolved_gameplay']==a['report_gameplay_accepted'],'reported attempt/played/terminal partition');totals.update({k:a[k]for k in ('report_attempts','report_gameplay_accepted','report_opening_only_rejected','report_complete','report_unresolved_gameplay')})
 need(dict(totals)==dict(report_attempts=528440,report_gameplay_accepted=192898,report_opening_only_rejected=335542,report_complete=184819,report_unresolved_gameplay=8079),'whole reported counts (not actual replay)')
 cl=max(classes['classes'],key=lambda x:x['attempts']);need(cl['shards']==207 and cl['attempts']==247920 and cl['class_sha256']==plan['selected_class_sha256']and cl['descriptor']==plan['selected_class_descriptor']and cl['descriptor']['producer_sha256']==SRC['gen17-night/produce_scout_v4_realized_v2.py']and cl['descriptor']['engine_source_sha256']==SRC['gen17-night/selfplay_equalgame_scout_realized.cpp'],'exact largest realized source schema')
 todo=plan['selected_shards'];need(plan['selected_shards_sha256']==sha(canon(todo))and [(x['seed_start'],x['attempts'],x['accepted'],x['opening_rejected'],x['complete'],x['workers'])for x in todo]==[(244752080,1200,433,767,401,6),(244753280,1200,421,779,399,8),(244754480,1200,439,761,427,8),(244755680,1200,435,765,416,8)],'exact deterministic first4 scope')
 for x,r in zip(todo,cl['reports'][:4]):need(all(x[k]==r[k]for k in r)and x['file_refs_sha256']==sha(canon(x['files'])),'selected exact descriptor/file refs')
 need(plan['selected_totals']=={k:sum(z[k]for z in todo)for k in plan['selected_totals']} and plan['worker_complete_plies_upper']==1048164,'exact aggregate scope limits');return todo,cl['descriptor']

def preflight(f,plan,classes):
 todo,desc=plan_validate(plan,classes);old=parse(f.read(LEDGER+'/OUTER-B1-B5-INTEGRATED-LEDGER.json',plan['prior_ledger_sha256']));need(old['all_scoped_b1_b5_byte_digests_independently_verified']is True and old['files_sha256']==sha(canon(old['files'])),'exact independent prior ledger');refs=h.refs(old['files']);role=parse(f.read(LEDGER+'/REPORT-BACKED-ZIP-ROLE-COMPONENT.json',plan['archive_role_component_sha256']));need(role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups']))and role['actual_legal_replay']is False,'prior archive role component');pair=plan['selected_archive_proof_pair'];need(pair==next(a for a in role['actual_pairs']if a['index']==6),'exact actual archive proof pair')
 p=parse(f.read(LEDGER+'/'+pair['producer']['path'],pair['producer']['sha256'],pair['producer']['bytes']));i=parse(f.read(LEDGER+'/'+pair['independent']['path'],pair['independent']['sha256'],pair['independent']['bytes']));need(i['producer_receipt_sha256']==pair['producer']['sha256']and i['exact_group_member_rows_equality']is True and p['groups_sha256']==i['groups_sha256']==sha(canon(p['groups'])),'exact independent batch6 member pair')
 for z in pair['terminals']:
  need(f.read(LEDGER+'/'+z['exit_path'],z['exit_sha256'],2)==b'0\n','actual prior child exit0');w=parse(f.read(LEDGER+'/'+z['witness']['path'],z['witness']['sha256'],z['witness']['bytes']));need(w['actual_exit']==0 and w['no_active_process_group']is True and w['terminal_block_reason']is None,'exact actual prior child terminal')
 for n,s in SRC.items():f.read(n,s)
 result=[]
 for x in todo:
  base=x['directory'];w=x['workers'];names={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(w)]};stderr={f'worker{i}.stderr'for i in range(w)};rr={k:z for k,z in refs.items()if k.startswith(base+'/')};need(rr==h.refs(x['files'])and set(rr)=={base+'/'+n for n in names},'exact immutable local file refs')
  g=next(z for z in p['groups']if z['scope_id']==P(base).name);rg=next(z for z in role['proved_groups']if z['container_sha256']==x['container_sha256']);ali={z['expected_ref']['path']:z['expected_ref']for z in g['member_rows']if z['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'};need(ali==rr and g['container_sha256']==x['container_sha256'] and g['all_container_path_refs_retained']==x['container_paths']==rg['paths']and g['member_rows_sha256']==x['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(g['member_rows'])),'exact archive/local role linkage, no raw archive reopen')
  report=parse(f.read(base+'/REPORT.json',x['report_ref']['sha256'],x['report_ref']['bytes']));need(descriptor(report)==desc and report['training_authorized']is False and report['seeds']==[x['seed_start'],x['seed_end_inclusive']]and report['games_attempted']==x['attempts']and report['valid_complete_games']==x['complete']and report['workers']==w and report['eligible_local_candidates']==x['retained']and report['counts']['opening_accepted']==x['accepted']and report['counts']['opening_rejected']==x['opening_rejected'],'exact selected realized report metadata')
  need(set(report['files'])==(names-{'REPORT.json'})|stderr and all(report['files'][n]==rr[base+'/'+n]['sha256']for n in names-{'REPORT.json'})and all(report['files'][n]==sha(b'')for n in stderr),'report exact file hashes');need({z.name for z in (f.root/base).iterdir()}==names|stderr,'exact original shard directory')
  for n in names:need(f.path(base+'/'+n).stat().st_size==rr[base+'/'+n]['bytes'],'exact local file size')
  for n in stderr:f.read(base+'/'+n,sha(b''),0)
  result.append((x,rr,report))
 return result

def opening(seed):
 b=chess.Board();ms=[];rng=random.Random(seed)
 for san in v.BOOK[seed%len(v.BOOK)].split():m=b.parse_san(san);ms.append(m.uci());b.push(m)
 for _ in range(5+(seed//12)%2):
  choices=sorted(b.legal_moves,key=lambda m:m.uci());good=[m for m in choices if not b.is_capture(m)and not b.gives_check(m)and b.piece_type_at(m.from_square)in (chess.PAWN,chess.KNIGHT,chess.BISHOP)];m=rng.choice(good or choices);ms.append(m.uci());b.push(m)
 return ms

def realized_result(b):
 r=b.result(claim_draw=False)
 return '1/2-1/2'if r=='*'and (b.is_repetition(3)or b.is_fifty_moves())else r

def verify_game(g,seed,job,guard):
 need(set(g)=={'engine','index','moves','over','samples','stats'}and type(g['engine'])is str and g['engine'].lower().startswith('blackthink')and h.strict(g['index'])and g['index']==seed and g['over']in OVER,'exact worker schema/id/source reason');ms=g['moves'];samples=g['samples'];st=g['stats'];n=len(job)
 need(type(ms)is list and n in (11,12)and n<=len(ms)<=300 and ms[:n]==job and type(samples)is list,'exact seeded job prefix/ply cap')
 need(set(st)==STAT and st['nodes_are_real']is True and type(st['scout_accepted'])is bool and all(h.strict(st[k])and st[k]>=0 for k in ('nodes_scout','scout_depth','nodes_sampled','nodes_fast','searches_sampled','searches_fast'))and h.strict(st['scout_cp'])and all(type(st[k])in (int,float)and math.isfinite(st[k])and st[k]>=0 for k in ('seconds_sampled','seconds_fast','game_seconds')),'exact scout/teacher/game telemetry')
 accept=st['scout_accepted'];need((g['over']=='opening_rejected') is (not accept),'scout acceptance/result flags');need(accept or (ms==job and not samples and st['nodes_fast']==st['nodes_sampled']==st['searches_fast']==st['searches_sampled']==0),'opening-only rejected path has no false gameplay');need(all(set(s)==SAMPLE and h.strict(s['ply'])for s in samples)and [s['ply']for s in samples]==(list(range(n,len(ms),5))if accept else []),'exact sample schedule')
 by={s['ply']:s for s in samples};b=chess.Board();raw_positions=[];digest=hashlib.sha256();path_count=diffs=0
 for ply,u in enumerate(ms):
  guard();need(realized_result(b)=='*'if ply>=n else not b.is_game_over(claim_draw=False),'move after realized terminal');m=h.legal_move(b,u)
  if ply==n:need(accept and st['nodes_scout']==20000 and st['scout_depth']>=2 and abs(st['scout_cp'])<=100 and not b.is_check()and bool(list(b.legal_moves)),'recorded accepted scout predicates (bestmove not stored)')
  if ply in by:
   s=by[ply];h.legal_move(b,s['bestmove']);diffs+=s['bestmove']!=u;need(h.strict(s['actual_nodes'])and s['actual_nodes']>0 and h.strict(s['depth'])and s['depth']>=0,'recorded teacher telemetry');cp,mt=s['cp'],s['mate'];need((s['depth']==0 and cp is None and mt is None)or (s['depth']>0 and ((cp is None and h.strict(mt))or (mt is None and h.strict(cp)))),'exact teacher score shape');raw_positions.append((b.fen(en_passant='legal'),s,chess.popcount(b.occupied),b.turn,sha(h.canonical(b))))
  b.push(m)
  if ply+1>=10:digest.update(h.canonical(b));path_count+=1
 if accept and len(ms)==n:need(st['nodes_scout']==20000 and st['scout_depth']>=2 and abs(st['scout_cp'])<=100 and not b.is_check()and bool(list(b.legal_moves)),'recorded accepted scout at opening endpoint')
 need(st['searches_sampled']==len(samples)and st['searches_fast']==len(ms)-n and st['nodes_sampled']==sum(s['actual_nodes']for s in samples),'actual recorded teacher/game sample count linkage')
 result=realized_result(b)if accept else 'OPENING_ONLY';need(not accept or ((result=='*')==(g['over']=='ply-limit')and (result!='*'or len(ms)==300)),'realized final terminal/source reason mismatch')
 cand=[];counts=collections.Counter();counts['opening_accepted'if accept else'opening_rejected']+=1
 if accept:
  counts['games_'+result]+=1
  if result=='*':counts['unresolved_games_excluded']+=1
  else:
   for fen,s,pieces,turn,key in raw_positions:
    counts['sampled_terminal_games']+=1
    if s['cp'] is None or s['depth']<2 or abs(s['cp'])>1000:counts['excluded_mate_or_extreme_or_incomplete']+=1;continue
    if s['actual_nodes']!=40000:counts['excluded_nonexact_nodes']+=1;continue
    cp=s['cp'];ph='opening'if s['ply']<24 else 'endgame'if pieces<=12 else 'middlegame';wdl=.5 if result=='1/2-1/2'else float((result=='1-0')==turn)
    cand.append(dict(fen=fen,game_id=f'GEN17-SELF-NNUE-{seed}',ply=s['ply'],teacher_cp_stm=cp,actual_nodes=s['actual_nodes'],depth=s['depth'],bestmove=s['bestmove'],game_result_white=result,outcome_stm=wdl,phase=ph,split='devval'if hashlib.sha256(f'GEN17-DEV-SPLIT-V1:{seed}'.encode()).digest()[0]<32 else'train_candidate',pieces=pieces,stm='white'if turn else'black',network_symmetry_sha256=key))
 return dict(seed=seed,plies=len(ms),opening_plies=n,gameplay_plies=len(ms)-n,samples=len(samples),post_ply9_paths=path_count,ordered_25B_paths_sha256=digest.hexdigest(),result=result,termination=g['over'],nodes_sampled=st['nodes_sampled'],nodes_fast=st['nodes_fast'],nodes_scout=st['nodes_scout'],scout_accepted=accept,teacher_game_move_disagreements=diffs),cand,counts

def linked_rows(candidate,retained,excluded):
 rr={(x['game_id'],x['ply']):x for x in retained};ee={(x['game_id'],x['ply']):x for x in excluded};need(len(rr)==len(retained)and len(ee)==len(excluded)and not(rr.keys()&ee.keys()),'retained/excluded identities');seen=set();r_order=[];e_order=[];counts=collections.Counter()
 for x in candidate:
  k=(x['game_id'],x['ply']);need(k in rr or k in ee,'missing eligible sample disposition')
  if k in rr:need(h.identical(x,rr[k]) and x['network_symmetry_sha256']not in seen,'retained exact row/key uniqueness');r_order.append(k);seen.add(x['network_symmetry_sha256'])
  else:
   z=ee[k];need(set(z)=={'game_id','ply','network_symmetry_sha256','reason'}and z['network_symmetry_sha256']==x['network_symmetry_sha256']and z['reason']in ('historical_AB','claude_frozen_union','canonical_duplicate_prior_or_current'),'excluded exact identity/reason provenance');counts['excluded_'+z['reason']]+=1;e_order.append(k)
 need(r_order==list(rr)and e_order==list(ee),'original ordered retained/excluded exact coverage');return counts

def worker_order(jobs,lo,w,W):
 n=11+w%2;subset=[j for j in jobs if len(j[1])==n];random.Random(lo+n+991).shuffle(subset);return [i for i,_ in subset[w//2::W//2]]
def prove_shard(f,x,rr,report,guard):
 base=x['directory'];lo=x['seed_start'];N=x['attempts'];W=x['workers']
 def get(n):z=rr[base+'/'+n];return f.read(z['path'],z['sha256'],z['bytes'])
 jobs=parse(get('jobs.json'));need(type(jobs)is list and len(jobs)==N and [z[0]for z in jobs]==list(range(lo,lo+N)),'exact job seed order')
 for seed,ms in jobs:guard();need(h.strict(seed)and ms==opening(seed),'exact seeded 11/12-ply job')
 need(len({tuple(m)for _,m in jobs})>=N*.95,'original opening diversity predicate');jobmap=dict(jobs);games={};ledgers={};all_candidates={};counts=collections.Counter();worker_ledgers=[]
 for w in range(W):
  name=f'worker{w}.jsonl';rows=h.lines(get(name));need([g['index']for g in rows]==worker_order(jobs,lo,w,W),'exact shuffled length-balanced worker order');wr=[]
  for g in rows:
   seed=g['index'];need(seed not in games,'duplicate worker game');z,c,cc=verify_game(g,seed,jobmap[seed],guard);games[seed]=g;ledgers[seed]=z;all_candidates[seed]=c;counts.update(cc);wr.append(z)
  worker_ledgers.append({**rr[base+'/'+name],'rows':len(wr),'accepted':sum(z['scout_accepted']for z in wr),'opening_rejected':sum(not z['scout_accepted']for z in wr),'accepted_with_gameplay':sum(z['scout_accepted']and z['gameplay_plies']>0 for z in wr),'gameplay_plies':sum(z['gameplay_plies']for z in wr),'plies':sum(z['plies']for z in wr),'samples':sum(z['samples']for z in wr),'post_ply9_paths':sum(z['post_ply9_paths']for z in wr),'ordered_seed_sha256':sha(canon([z['seed']for z in wr])),'ordered_game_ledger_sha256':sha(canon(wr))})
 need(set(games)==set(jobmap),'worker exact full attempt coverage');complete=h.lines(get('games-complete.jsonl'));want=[dict(seed=i,result=ledgers[i]['result'],moves=games[i]['moves'],termination=games[i]['over'])for i in sorted(games)if ledgers[i]['scout_accepted']and ledgers[i]['result']!='*'];need(h.identical(complete,want)and len(complete)==x['complete'],'complete exact accepted terminal subset')
 complete_rows=[]
 for a in complete:
  guard();i=a['seed'];b=chess.Board();dig=hashlib.sha256();np=0;n=len(jobmap[i])
  for ply,u in enumerate(a['moves']):
   guard();need(realized_result(b)=='*'if ply>=n else not b.is_game_over(claim_draw=False),'complete move after realized terminal');b.push(h.legal_move(b,u))
   if ply+1>=10:dig.update(h.canonical(b));np+=1
  need(realized_result(b)==a['result'] and dig.hexdigest()==ledgers[i]['ordered_25B_paths_sha256'] and np==ledgers[i]['post_ply9_paths'],'duplicate complete exact separately legal replay');complete_rows.append(dict(seed=i,plies=len(a['moves']),post_ply9_paths=np,ordered_25B_paths_sha256=dig.hexdigest()))
 candidate=[z for seed in sorted(games)for z in all_candidates[seed]];retained=h.lines(get('retained.jsonl'));excluded=h.lines(get('excluded.jsonl'));counts.update(linked_rows(candidate,retained,excluded));need(dict(counts)==report['counts'] and len(retained)==x['retained']==report['eligible_local_candidates'] and len(excluded)==x['expected_excluded'] and len(candidate)==len(retained)+len(excluded),'exact producer sample disposition aggregates')
 raw=[ledgers[i]for i in sorted(ledgers)];sample=sum(z['nodes_sampled']for z in raw);fast=sum(z['nodes_fast']for z in raw);scout=sum(z['nodes_scout']for z in raw);need((sample,fast,scout,sample+fast+scout)==(report['all_teacher_actual_nodes'],report['all_game_actual_nodes'],report['all_scout_actual_nodes'],report['all_actual_nodes'])and sum(z['nodes_sampled']for z in raw if z['scout_accepted']and z['result']!='*')==report['sample_nodes_terminal_games'],'reported teacher/game/scout actual node ledger linkage')
 for k,fun in [('split_counts',lambda z:z['split']),('phase',lambda z:z['phase']),('side',lambda z:z['stm']),('material_piece_count_bins4',lambda z:str(z['pieces']//4*4)),('abs_cp_bins100',lambda z:str(abs(z['teacher_cp_stm'])//100*100))]:need(dict(collections.Counter(fun(z)for z in retained))==report[k],'retained report '+k)
 need(counts['opening_accepted']==x['accepted']and counts['opening_rejected']==x['opening_rejected']and counts['games_*']==x['unresolved']and counts['sampled_terminal_games']==x['terminal_sample_rows'],'exact realized attempt/terminal counters')
 return dict(directory=base,report_sha256=x['report_ref']['sha256'],container_sha256=x['container_sha256'],container_paths=x['container_paths'],actual_worker_attempts_replayed=len(raw),actual_gameplay_accepted=x['accepted'],actual_accepted_with_gameplay=sum(z['scout_accepted']and z['gameplay_plies']>0 for z in raw),actual_gameplay_plies=sum(z['gameplay_plies']for z in raw),actual_opening_only_rejected=x['opening_rejected'],actual_gameplay_unresolved=x['unresolved'],actual_complete_paths_replayed=len(complete_rows),actual_planned_openings_regenerated=N,worker_path_plies=sum(z['plies']for z in raw),accepted_worker_path_plies=sum(z['plies']for z in raw if z['scout_accepted']),rejected_opening_path_plies=sum(z['plies']for z in raw if not z['scout_accepted']),complete_duplicate_path_plies=sum(z['plies']for z in complete_rows),worker_sample_rows=sum(z['samples']for z in raw),terminal_sample_rows=x['terminal_sample_rows'],teacher_game_move_disagreements=sum(z['teacher_game_move_disagreements']for z in raw),reported_teacher_nodes=sample,reported_game_nodes=fast,reported_scout_nodes=scout,retained_rows_linked=len(retained),excluded_rows_linked=len(excluded),report_counts=dict(counts),raw_game_ledger_sha256=sha(canon(raw)),complete_game_ledger_sha256=sha(canon(complete_rows)),file_refs_sha256=x['file_refs_sha256'],worker_ledgers=worker_ledgers)

def run(root,leasepath,lease_sha,out):
 need(leasepath.is_file()and not leasepath.is_symlink()and leasepath.stat().st_size<=65536,'lease file');raw=leasepath.read_bytes();doc=parse(raw);need(h.issha(lease_sha)and sha(raw)==lease_sha and raw==canon(doc),'external exact lease SHA');lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=now()<hi and 0<(hi-lo).total_seconds()<=900,'current bounded realized scope lease');self_sha=sha(P(__file__).read_bytes())
 expected=dict(schema='RAM_AG04_GEN17_REALIZED_FIRST4_PROOF_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),verifier_sha256=self_sha,reviewed_representative_helper_sha256=REP_SHA,reviewed_early_helper_sha256=v.HELPER_SHA,plan_sha256=PLAN_SHA,class_plan_sha256=CLASS_SHA,source_pins=SRC,cpu=doc.get('cpu'),max_cpu_threads=1,max_receipt_bytes=MAX_OUT,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=FLOOR,minimum_available_memory_bytes=1024**3,output_path=str(out.absolute()),exclusive=True,no_other_heavy_jobs=True,realized_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(h.identical(doc,expected) and type(doc['lease_id'])is str and doc['lease_id'].startswith('DOT-') and h.strict(doc['cpu']) and doc['cpu']in os.sched_getaffinity(0),'exact typed root lease');os.sched_setaffinity(0,{doc['cpu']});resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));start=time.monotonic();deadline=start+(hi-now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();need(now()<hi and t<deadline,'absolute realized proof deadline')
  if t-last[0]>=1:
   fs=os.statvfs(root);mem=next(int(z.split()[1])*1024 for z in P('/proc/meminfo').read_text().splitlines()if z.startswith('MemAvailable:'));need(fs.f_bavail*fs.f_frsize>=FLOOR+MAX_OUT and mem>=1024**3,'live disk/memory floor');last[0]=t
 need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'fresh compact receipt');f=h.Files(root,guard);ch=P(chess.__file__).resolve().parent;need(ch==root/'gen17-night/deps/chess'and chess.__version__=='1.11.2'and {z.name:sha(z.read_bytes())for z in ch.glob('*.py')}==h.CHESS,'exact reviewed independent chess package')
 plan=parse(f.read(PLAN_REL,PLAN_SHA));classes=parse(f.read(CLASS_REL,CLASS_SHA));scopes=preflight(f,plan,classes);shards=[prove_shard(f,x,rr,r,guard)for x,rr,r in scopes];need(len(shards)==4 and sum(x['actual_worker_attempts_replayed']for x in shards)==4800 and sum(x['actual_gameplay_accepted']for x in shards)==1728 and sum(x['actual_opening_only_rejected']for x in shards)==3072 and sum(x['actual_complete_paths_replayed']for x in shards)==1643 and sum(x['actual_gameplay_unresolved']for x in shards)==85 and sum(x['retained_rows_linked']for x in shards)==35541 and sum(x['excluded_rows_linked']for x in shards)==717,'exact realized chunk totals');f.close();need(leasepath.read_bytes()==raw,'lease drift')
 sums={k:sum(z[k]for z in shards)for k in ('actual_worker_attempts_replayed','actual_gameplay_accepted','actual_accepted_with_gameplay','actual_gameplay_plies','actual_opening_only_rejected','actual_gameplay_unresolved','actual_complete_paths_replayed','actual_planned_openings_regenerated','worker_path_plies','accepted_worker_path_plies','rejected_opening_path_plies','complete_duplicate_path_plies','worker_sample_rows','terminal_sample_rows','teacher_game_move_disagreements','reported_teacher_nodes','reported_game_nodes','reported_scout_nodes','retained_rows_linked','excluded_rows_linked')}
 receipt=dict(schema='AG04_GEN17_REALIZED_FIRST4_PREFIX_RECEIPT_V1',scope=SCOPE,status='SCOPED_REALIZED_PREFIX_PROOF_REVIEW_PENDING',source_run=RUN,verifier_sha256=self_sha,reviewed_representative_helper_sha256=REP_SHA,reviewed_early_helper_sha256=v.HELPER_SHA,plan_sha256=PLAN_SHA,class_plan_sha256=CLASS_SHA,source_pins=SRC,root_lease_sha256=lease_sha,actual_shards_replayed=4,actual_worker_paths_replayed=sum(len(x['worker_ledgers'])for x in shards),**sums,shards=shards,shards_sha256=sha(canon(shards)),scout_search_recomputed=False,scout_bestmove_not_archived=True,opening_only_rejects_not_full_gameplay=True,separate_teacher_source_semantics_retained=True,no_alias_dedupe_authorized=True,all_scoped_full_histories_legal=True,teacher_recomputed=False,prior_holdout_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 b=canon(receipt);need(len(b)<=MAX_OUT,'compact realized receipt cap');print(h.finish_receipt(f,leasepath,raw,out,b,root,guard),flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--lease',type=P,required=True);a.add_argument('--lease-sha256',required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args();run(x.root.resolve(strict=True),x.lease,x.lease_sha256,x.out)
