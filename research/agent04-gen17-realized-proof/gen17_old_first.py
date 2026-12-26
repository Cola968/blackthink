#!/usr/bin/env python3
"""Distinct first historical shard per old prospective-claim source classes1–7; no search/relabel."""
import argparse,collections,datetime as dt,hashlib,importlib.util,math,os,pathlib,resource,time
P=pathlib.Path;sha=lambda b:hashlib.sha256(b).hexdigest()
CORE_SHA='35f750bee97e788a4e8cdf4f43410d559e14f5085b836dcab761602cb75c0360'
core=P(__file__).resolve().with_name('gen17_realized.py')
if sha(core.read_bytes())!=CORE_SHA:raise ValueError('reviewed game helper SHA')
spec=importlib.util.spec_from_file_location('AG04_realized_helpers',core);g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
h=g.h;need=g.need;canon=g.canon;parse=g.parse;now=g.now;chess=g.chess
PLAN_REL='day25-expansion/agent04-gen17-realized-proof/GEN17-OLD-CLASSES1-7-PLAN.json';PLAN_SHA='34f98f8e63931d48e6d6112ddb3d8b1e5a3171bba8cbadc5c90d17ddf229aad4'
RUN=g.RUN;OVER=g.v.OVER;SAMPLE=g.SAMPLE;STAT=g.v.STATS
FIRST_SEEDS=(244502440,244503640,244510000,244511200,244520000,244523600,244528400)
def scope(i):return f'GEN17_OLD_PROSPECTIVE_CLAIM_FIRST_SHARD_CLASS{i}'
def select(plan,classes,i):
 need(h.strict(i)and 1<=i<=7,'distinct class index')
 need(plan['schema']=='AG04_GEN17_OLD_CLASSES1_7_METADATA_PLAN_V1' and plan['scope']=='GEN17_OLD_PROSPECTIVE_CLAIM_CLASSES1_7_DISTINCT'and plan['status']=='METADATA_ONLY_DRAFT' and plan['class_plan_sha256']==g.CLASS_SHA and plan['source_run']==RUN and plan['raw_body_reads']==0 and all(plan[k]is False for k in ('all_prior_coverage_complete','global_historical_clearance')) and all(plan[k]is True for k in ('no_source','no_labels','no_training')),'exact nonactual plan')
 sc=plan['ordered_distinct_scopes'];need(len(sc)==7 and [z['class_index']for z in sc]==list(range(1,8))and plan['ordered_distinct_scopes_sha256']==sha(canon(sc)),'exact seven disjoint scopes')
 rows=[]
 for j,s in enumerate(sc,1):
  cl=classes['classes'][j];r=s['ordered_shards'];p=s['semantics'];need(s['class_sha256']==cl['class_sha256'] and s['descriptor']==cl['descriptor'] and len(r)==cl['shards'] and s['ordered_shards_sha256']==sha(canon(r))and s['first_gate_shard']==r[0]['directory']and s['first_gate_shard_sha256']==sha(canon(r[0]))and r[0]['seed_start']==FIRST_SEEDS[j-1]and s['first_gate_actual_dual_terminal_required']is True,'exact distinct class/first gate')
  need(all(all(x[k]==v for k,v in y.items()) and x['file_refs_sha256']==sha(canon(x['files']))for x,y in zip(r,cl['reports']))and len(r)==len(cl['reports']),'exact report order/refs')
  need(p['scout']is(j>=5)and p['sample_is_played_move']is(j<=2)and p['teacher_nodes']==(20000 if j<=4 else 40000)and p['game_nodes']==2500 and p['worker_order']==('LENGTH_FAMILY_SEEDED_SHUFFLE_STRIPE'if j>=6 else'LENGTH_FAMILY_ORIGINAL_STRIPE')and p['split']==('INDEX_MOD8'if j==1 else'GAME_HASH_SPLIT')and p['terminal_policy']=='PYTHON_CLAIM_DRAW_TRUE_ARCHIVED'and p['report_separate_teacher_game_node_fields']is(j>=4)and p['report_scout_node_field']is(j>=5)and p['source_parity_paths_in_original_seen']is(j>=3)and p['source_technical_compare_keys_in_original_seen']is(j==7)and p['source_static_reserve6023_in_original_seen']is False and p['archived_disposition_only']is True and p['prior_holdout_selection_recomputed']is False and p['excluded_reasons']==['historical_AB','canonical_duplicate_prior_or_current'],'exact source policy')
  rows.extend(r)
 need(len(rows)==18 and len({x['directory']for x in rows})==18 and sum(x['attempts']for x in rows)==32600,'exact finite partition')
 s=sc[i-1];return s,s['ordered_shards'][0]
def source_pins(s):return {s['producer_source_ref']['path']:s['producer_source_ref']['sha256'],s['driver_source_ref']['path']:s['driver_source_ref']['sha256'],**{k:g.SRC[k]for k in ('kaggle-partial-holdout/holdout_manifest.py','bt-feature-audit/asp-kaggle-source/opening_keys.py')}}
def preflight(f,plan,s,x):
 old=parse(f.read(g.LEDGER+'/OUTER-B1-B5-INTEGRATED-LEDGER.json',plan['prior_ledger_sha256']));role=parse(f.read(g.LEDGER+'/REPORT-BACKED-ZIP-ROLE-COMPONENT.json',plan['archive_role_component_sha256']));need(old['all_scoped_b1_b5_byte_digests_independently_verified']is True and old['files_sha256']==sha(canon(old['files'])) and role['actual_group_count']==432 and role['proved_groups_sha256']==sha(canon(role['proved_groups']))and role['actual_legal_replay']is False,'prior actual role links')
 pairs={z['index']:z for z in role['actual_pairs']};need(plan['archive_proof_pairs']==[pairs[2],pairs[3]],'exact two prior archive pair refs');j=x['archive_proof_pair_index'];a=pairs[j]
 p=parse(f.read(g.LEDGER+'/'+a['producer']['path'],a['producer']['sha256'],a['producer']['bytes']));i=parse(f.read(g.LEDGER+'/'+a['independent']['path'],a['independent']['sha256'],a['independent']['bytes']));need(p['groups_sha256']==i['groups_sha256']==sha(canon(p['groups'])),'exact group proof equality')
 if j==2:
  need(i['bindings']['producer_receipt_sha256']==a['producer']['sha256']and i['exact_member_row_equality']is True and len(a['exit_paths'])==2,'exact old batch2 actual pair')
  for n in a['exit_paths']:need(f.read(g.LEDGER+'/'+n,sha(b'0\n'),2)==b'0\n','actual prior exit0')
 else:
  need(j==3 and i['producer_receipt_sha256']==a['producer']['sha256']and i['exact_group_member_rows_equality']is True,'exact generic batch3 actual pair')
  for w in a['terminals']:
   need(f.read(g.LEDGER+'/'+w['exit_path'],w['exit_sha256'],2)==b'0\n','actual prior exit0');q=parse(f.read(g.LEDGER+'/'+w['witness']['path'],w['witness']['sha256'],w['witness']['bytes']));need(q['actual_exit']==0 and q['no_active_process_group']is True and q['terminal_block_reason']is None,'exact actual prior witness')
 for n,hh in source_pins(s).items():f.read(n,hh)
 base=x['directory'];W=x['workers'];names={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(W)]};stderr={f'worker{i}.stderr'for i in range(W)}
 rr={k:v for k,v in h.refs(old['files']).items()if k.startswith(base+'/')};need(rr==h.refs(x['files'])and set(rr)=={base+'/'+z for z in names},'exact original local pins')
 z=next(y for y in p['groups']if y['scope_id']==P(base).name);rg=next(y for y in role['proved_groups']if y['container_sha256']==x['container_sha256']);ali={y['expected_ref']['path']:y['expected_ref']for y in z['member_rows']if y['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'}
 need(ali==rr and rg['proof_pair']==j and z['container_sha256']==x['container_sha256']and z['all_container_path_refs_retained']==x['container_paths']==rg['paths']and z['member_rows_sha256']==x['member_rows_sha256']==rg['member_rows_sha256']==sha(canon(z['member_rows'])),'exact alias paths, no dedupe')
 q=parse(f.read(base+'/REPORT.json',x['report_ref']['sha256'],x['report_ref']['bytes']));pol=s['semantics'];need(g.descriptor(q)==s['descriptor']and q['counts']==x['report_counts']and q['training_authorized']is False and q['seeds']==[x['seed_start'],x['seed_end_inclusive']]and q['games_attempted']==x['attempts']and q['valid_complete_games']==x['complete']and q['eligible_local_candidates']==x['retained']and q['workers']==W and q['seen_prior_canonical_keys']==x['original_seen_prior_canonical_keys']and q['known_historical_union']==x['original_historical_union_size'],'exact original source report')
 need(('all_teacher_actual_nodes'in q)==('all_game_actual_nodes'in q)==pol['report_separate_teacher_game_node_fields']and ('all_scout_actual_nodes'in q)==pol['report_scout_node_field']and ('used_parity_paths_sha256'in q)==pol['report_separate_teacher_game_node_fields']and 'static_technical_reserve_sha256'not in q and 'excluded_claude_frozen_union'not in q['counts'],'exact old source report semantics')
 need(set(q['files'])==(names-{'REPORT.json'})|stderr and all(q['files'][n]==rr[base+'/'+n]['sha256']for n in names-{'REPORT.json'})and all(q['files'][n]==sha(b'')for n in stderr)and {z.name for z in (f.root/base).iterdir()}==names|stderr,'exact original file set')
 for n in names:need(f.path(base+'/'+n).stat().st_size==rr[base+'/'+n]['bytes'],'exact local size')
 for n in stderr:f.read(base+'/'+n,sha(b''),0)
 return rr,q
def verify_game(game,seed,job,pol,guard):
 scout=pol['scout'];bias=pol['sample_is_played_move'];ms=game['moves'];samples=game['samples'];st=game['stats'];n=len(job);reason=game['over']
 need(set(game)=={'engine','index','moves','over','samples','stats'}and type(game['engine'])is str and game['engine'].lower().startswith('blackthink')and h.strict(game['index'])and game['index']==seed and reason in (OVER|({'opening_rejected'}if scout else set()))and type(ms)is list and n in (11,12)and n<=len(ms)<=300 and ms[:n]==job and type(samples)is list,'exact old worker schema/seed/opening/ply cap')
 need(set(st)==(g.STAT if scout else STAT)and st['nodes_are_real']is True and all(h.strict(st[k])and st[k]>=0 for k in ('nodes_sampled','nodes_fast','searches_sampled','searches_fast'))and all(type(st[k])in (int,float)and math.isfinite(st[k])and st[k]>=0 for k in ('seconds_sampled','seconds_fast','game_seconds')),'exact old telemetry shape')
 accept=True
 if scout:
  accept=st['scout_accepted'];need(type(accept)is bool and h.strict(st['nodes_scout'])and st['nodes_scout']>=0 and h.strict(st['scout_depth'])and st['scout_depth']>=0 and h.strict(st['scout_cp'])and (reason=='opening_rejected')is(not accept),'exact scout telemetry')
  if not accept:need(ms==job and not samples and all(st[k]==0 for k in ('nodes_sampled','nodes_fast','searches_sampled','searches_fast')),'opening-only reject never gameplay')
 need(all(set(x)==SAMPLE and h.strict(x['ply'])for x in samples)and [x['ply']for x in samples]==(list(range(n,len(ms),5))if accept else []),'exact sample schedule')
 b=chess.Board();by={x['ply']:x for x in samples};rawpos=[];dig=hashlib.sha256();np=diff=0
 def accepted_scout():need(st['nodes_scout']==20000 and st['scout_depth']>=2 and abs(st['scout_cp'])<=100 and not b.is_check()and bool(list(b.legal_moves)),'recorded accepted scout predicates')
 for ply,u in enumerate(ms):
  guard();need(not b.is_game_over(claim_draw=False),'move after automatic terminal');m=h.legal_move(b,u)
  if scout and accept and ply==n:accepted_scout()
  if ply in by:
   z=by[ply];h.legal_move(b,z['bestmove']);need(not bias or z['bestmove']==u,'original feedback-biased teacher equals played move');diff+=z['bestmove']!=u
   cp,mt=z['cp'],z['mate'];need(h.strict(z['actual_nodes'])and z['actual_nodes']>0 and h.strict(z['depth'])and z['depth']>=0 and ((z['depth']==0 and cp is None and mt is None)or (z['depth']>0 and ((cp is None and h.strict(mt))or (mt is None and h.strict(cp))))),'exact recorded sample telemetry')
   rawpos.append((b.fen(en_passant='legal'),z,chess.popcount(b.occupied),b.turn,sha(h.canonical(b))))
  b.push(m)
  if ply+1>=10:dig.update(h.canonical(b));np+=1
 if scout and accept and len(ms)==n:accepted_scout()
 need(st['searches_sampled']==len(samples)and st['searches_fast']==len(ms)-n-(len(samples)if bias else 0)and st['nodes_sampled']==sum(z['actual_nodes']for z in samples),'old recorded search count/node coupling')
 if accept:need(reason!='ply-limit'or len(ms)==300,'native ply-limit below cap')
 result=b.result(claim_draw=True)if accept else'OPENING_ONLY';automatic=b.result(claim_draw=False)if accept else'OPENING_ONLY';realized=g.realized_result(b)if accept else'OPENING_ONLY'
 prospective=accept and result=='1/2-1/2'and realized=='*';native_result='*'if reason=='ply-limit'else ('1-0'if not b.turn else'0-1')if reason=='checkmate'else'OPENING_ONLY'if not accept else'1/2-1/2'
 # Archived Python result independent of native over; distinguish discrepancy instead of silently rewriting.
 counts=collections.Counter();cand=[]
 if scout:counts['opening_accepted'if accept else'opening_rejected']+=1
 if accept:
  counts['games_'+result]+=1
  if result=='*':counts['unresolved_games_excluded']+=1
  else:
   for fen,z,pieces,turn,key in rawpos:
    counts['sampled_terminal_games']+=1
    if z['cp']is None or z['depth']<2 or abs(z['cp'])>1000:counts['excluded_mate_or_extreme_or_incomplete']+=1;continue
    if z['actual_nodes']!=pol['teacher_nodes']:counts['excluded_nonexact_nodes']+=1;continue
    split=('devval'if seed%8==0 else'train_candidate')if pol['split']=='INDEX_MOD8'else ('devval'if hashlib.sha256(f'GEN17-DEV-SPLIT-V1:{seed}'.encode()).digest()[0]<32 else'train_candidate')
    cand.append(dict(fen=fen,game_id=f'GEN17-SELF-NNUE-{seed}',ply=z['ply'],teacher_cp_stm=z['cp'],actual_nodes=z['actual_nodes'],depth=z['depth'],bestmove=z['bestmove'],game_result_white=result,outcome_stm=.5 if result=='1/2-1/2'else float((result=='1-0')==turn),phase='opening'if z['ply']<24 else'endgame'if pieces<=12 else'middlegame',split=split,pieces=pieces,stm='white'if turn else'black',network_symmetry_sha256=key))
 row=dict(seed=seed,plies=len(ms),opening_plies=n,gameplay_plies=len(ms)-n,samples=len(samples),post_ply9_paths=np,ordered_25B_paths_sha256=dig.hexdigest(),result=result,automatic_result=automatic,realized_result=realized,prospective_claim_endpoint=prospective,native_result=native_result,native_python_result_mismatch=native_result!=result,termination=reason,nodes_sampled=st['nodes_sampled'],nodes_fast=st['nodes_fast'],nodes_scout=st.get('nodes_scout',0),scout_accepted=accept,teacher_game_move_disagreements=diff)
 return row,cand,counts
def prove(f,s,x,rr,report,guard):
 base=x['directory'];lo=x['seed_start'];N=x['attempts'];W=x['workers'];pol=s['semantics']
 def get(n):z=rr[base+'/'+n];return f.read(z['path'],z['sha256'],z['bytes'])
 jobs=parse(get('jobs.json'));need(type(jobs)is list and len(jobs)==N and [z[0]for z in jobs]==list(range(lo,lo+N)),'exact job seed order')
 for seed,ms in jobs:guard();need(h.strict(seed)and ms==g.opening(seed),'exact seeded 11/12 jobs')
 need(len({tuple(m)for _,m in jobs})>=N*.95,'original opening diversity')
 jobmap=dict(jobs);games={};ledgers={};all_candidates={};counts=collections.Counter();wl=[]
 for w in range(W):
  name=f'worker{w}.jsonl';rows=h.lines(get(name));order=g.worker_order(jobs,lo,w,W)if pol['worker_order']=='LENGTH_FAMILY_SEEDED_SHUFFLE_STRIPE'else [j[0]for j in jobs if len(j[1])==11+w%2][w//2::W//2];need([z['index']for z in rows]==order,'exact worker stripe order');wr=[]
  for a in rows:
   seed=a['index'];need(seed not in games,'duplicate worker game');z,c,cc=verify_game(a,seed,jobmap[seed],pol,guard);games[seed]=a;ledgers[seed]=z;all_candidates[seed]=c;counts.update(cc);wr.append(z)
  wl.append({**rr[base+'/'+name],'rows':len(wr),'plies':sum(z['plies']for z in wr),'samples':sum(z['samples']for z in wr),'accepted':sum(z['scout_accepted']for z in wr),'opening_rejected':sum(not z['scout_accepted']for z in wr),'prospective_claim_endpoints':sum(z['prospective_claim_endpoint']for z in wr),'native_python_result_mismatches':sum(z['native_python_result_mismatch']for z in wr),'ordered_seed_sha256':sha(canon([z['seed']for z in wr])),'ordered_game_ledger_sha256':sha(canon(wr))})
 need(set(games)==set(jobmap),'worker exact full attempt coverage');complete=h.lines(get('games-complete.jsonl'));want=[dict(seed=i,result=ledgers[i]['result'],moves=games[i]['moves'],termination=games[i]['over'])for i in sorted(games)if ledgers[i]['scout_accepted']and ledgers[i]['result']!='*'];need(h.identical(complete,want)and len(complete)==x['complete'],'exact archive Python-terminal subset')
 cr=[]
 for a in complete:
  guard();i=a['seed'];b=chess.Board();dig=hashlib.sha256();np=0
  for ply,u in enumerate(a['moves']):
   guard();need(not b.is_game_over(claim_draw=False),'complete move after automatic terminal');b.push(h.legal_move(b,u))
   if ply+1>=10:dig.update(h.canonical(b));np+=1
  need(b.result(claim_draw=True)==a['result'] and dig.hexdigest()==ledgers[i]['ordered_25B_paths_sha256'] and np==ledgers[i]['post_ply9_paths'],'duplicate complete exact separately legal replay');cr.append(dict(seed=i,plies=len(a['moves']),post_ply9_paths=np,ordered_25B_paths_sha256=dig.hexdigest()))
 cand=[z for seed in sorted(games)for z in all_candidates[seed]];retained=h.lines(get('retained.jsonl'));excluded=h.lines(get('excluded.jsonl'));need(all(z['reason']in pol['excluded_reasons']for z in excluded),'old source exclusion reason');counts.update(g.linked_rows(cand,retained,excluded));need(dict(counts)==report['counts'] and len(retained)==x['retained']and len(excluded)==x['expected_excluded']and len(cand)==len(retained)+len(excluded),'exact archived sample disposition')
 raw=[ledgers[i]for i in sorted(ledgers)];sample=sum(z['nodes_sampled']for z in raw);fast=sum(z['nodes_fast']for z in raw);scout=sum(z['nodes_scout']for z in raw)
 need(sample+fast+scout==report['all_actual_nodes']and sum(z['nodes_sampled']for z in raw if z['scout_accepted']and z['result']!='*')==report['sample_nodes_terminal_games'],'archived node totals')
 if pol['report_separate_teacher_game_node_fields']:need(sample==report['all_teacher_actual_nodes']and fast==report['all_game_actual_nodes'],'separate reported node totals')
 if pol['scout']:need(scout==report['all_scout_actual_nodes'],'reported scout nodes')
 for k,fun in [('split_counts',lambda z:z['split']),('phase',lambda z:z['phase']),('side',lambda z:z['stm']),('material_piece_count_bins4',lambda z:str(z['pieces']//4*4)),('abs_cp_bins100',lambda z:str(abs(z['teacher_cp_stm'])//100*100))]:need(dict(collections.Counter(fun(z)for z in retained))==report[k],'retained report '+k)
 return dict(directory=base,report_sha256=x['report_ref']['sha256'],container_sha256=x['container_sha256'],container_paths=x['container_paths'],file_refs_sha256=x['file_refs_sha256'],actual_worker_attempts_replayed=len(raw),actual_gameplay_accepted=sum(z['scout_accepted']for z in raw),actual_accepted_with_gameplay=sum(z['scout_accepted']and z['gameplay_plies']>0 for z in raw),actual_gameplay_plies=sum(z['gameplay_plies']for z in raw),actual_opening_only_rejected=sum(not z['scout_accepted']for z in raw),actual_gameplay_unresolved=sum(z['result']=='*'for z in raw),actual_complete_paths_replayed=len(cr),actual_planned_openings_regenerated=N,worker_path_plies=sum(z['plies']for z in raw),complete_duplicate_path_plies=sum(z['plies']for z in cr),worker_sample_rows=sum(z['samples']for z in raw),terminal_sample_rows=counts['sampled_terminal_games'],teacher_game_move_disagreements=sum(z['teacher_game_move_disagreements']for z in raw),prospective_claim_endpoints=sum(z['prospective_claim_endpoint']for z in raw),native_python_result_mismatches=sum(z['native_python_result_mismatch']for z in raw),native_reason_counts=dict(collections.Counter(z['termination']for z in raw)),reported_teacher_nodes=sample,reported_game_nodes=fast,reported_scout_nodes=scout,retained_rows_linked=len(retained),excluded_rows_linked=len(excluded),report_counts=dict(counts),raw_game_ledger_sha256=sha(canon(raw)),complete_game_ledger_sha256=sha(canon(cr)),worker_ledgers=wl)
def run(root,leasepath,lease_sha,out):
 need(leasepath.is_file()and not leasepath.is_symlink()and leasepath.stat().st_size<=65536,'lease file');raw=leasepath.read_bytes();doc=parse(raw);need(h.issha(lease_sha)and sha(raw)==lease_sha and raw==canon(doc),'external exact lease SHA');lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=now()<hi and 0<(hi-lo).total_seconds()<=900,'current bounded distinct class lease');self_sha=sha(P(__file__).read_bytes())
 i=doc.get('class_index');need(h.strict(i)and 1<=i<=7,'exact class')
 # Metadata only before typed grant comparison; all raw accesses below.
 planraw=(root/PLAN_REL).read_bytes();classesraw=(root/g.CLASS_REL).read_bytes();need(sha(planraw)==PLAN_SHA and sha(classesraw)==g.CLASS_SHA,'exact metadata pins');plan=parse(planraw);classes=parse(classesraw);s,x=select(plan,classes,i);src=source_pins(s)
 expected=dict(schema='RAM_AG04_GEN17_OLD_CLASS_FIRST_SHARD_PROOF_LEASE_V1',scope=scope(i),source_run=RUN,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),verifier_sha256=self_sha,reviewed_realized_helpers_sha256=CORE_SHA,reviewed_representative_helper_sha256=g.REP_SHA,reviewed_early_helper_sha256=g.v.HELPER_SHA,plan_sha256=PLAN_SHA,class_plan_sha256=g.CLASS_SHA,class_index=i,class_sha256=s['class_sha256'],first_gate_shard_sha256=s['first_gate_shard_sha256'],source_semantics_sha256=sha(canon(s['semantics'])),source_pins=src,python_claim_draw_true_archived=True,native_reason_separate=True,archived_disposition_only=True,cpu=doc.get('cpu'),max_cpu_threads=1,max_receipt_bytes=g.MAX_OUT,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=g.FLOOR,minimum_available_memory_bytes=1024**3,output_path=str(out.absolute()),exclusive=True,no_other_heavy_jobs=True,old_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(h.identical(doc,expected) and type(doc['lease_id'])is str and doc['lease_id'].startswith('DOT-') and h.strict(doc['cpu'])and doc['cpu']in os.sched_getaffinity(0),'exact typed distinct class lease');os.sched_setaffinity(0,{doc['cpu']});resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));start=time.monotonic();deadline=start+(hi-now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();need(now()<hi and t<deadline,'absolute old class deadline')
  if t-last[0]>=1:
   fs=os.statvfs(root);mem=next(int(z.split()[1])*1024 for z in P('/proc/meminfo').read_text().splitlines()if z.startswith('MemAvailable:'));need(fs.f_bavail*fs.f_frsize>=g.FLOOR+g.MAX_OUT and mem>=1024**3,'live disk/memory floor');last[0]=t
 need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'fresh compact receipt');f=h.Files(root,guard);ch=P(chess.__file__).resolve().parent;need(ch==root/'gen17-night/deps/chess'and chess.__version__=='1.11.2'and {z.name:sha(z.read_bytes())for z in ch.glob('*.py')}==h.CHESS,'exact reviewed chess package')
 need(f.read(PLAN_REL,PLAN_SHA)==planraw and f.read(g.CLASS_REL,g.CLASS_SHA)==classesraw,'exact metadata reread')
 rr,r=preflight(f,plan,s,x);z=prove(f,s,x,rr,r,guard);need(all(z[k]==x[v]for k,v in [('actual_worker_attempts_replayed','attempts'),('actual_gameplay_accepted','accepted'),('actual_opening_only_rejected','opening_rejected'),('actual_gameplay_unresolved','unresolved'),('actual_complete_paths_replayed','complete'),('terminal_sample_rows','terminal_sample_rows'),('retained_rows_linked','retained'),('excluded_rows_linked','expected_excluded')]),'exact selected shard totals');f.close();need(leasepath.read_bytes()==raw,'lease drift')
 receipt=dict(schema='AG04_GEN17_OLD_CLASS_FIRST_SHARD_PREFIX_RECEIPT_V1',scope=scope(i),status='SCOPED_OLD_PREFIX_PROOF_REVIEW_PENDING',source_run=RUN,verifier_sha256=self_sha,reviewed_realized_helpers_sha256=CORE_SHA,reviewed_representative_helper_sha256=g.REP_SHA,reviewed_early_helper_sha256=g.v.HELPER_SHA,plan_sha256=PLAN_SHA,class_plan_sha256=g.CLASS_SHA,class_index=i,class_sha256=s['class_sha256'],first_gate_shard_sha256=s['first_gate_shard_sha256'],source_semantics_sha256=sha(canon(s['semantics'])),source_pins=src,root_lease_sha256=lease_sha,actual_shards_replayed=1,actual_worker_paths_replayed=len(z['worker_ledgers']),shard=z,shard_sha256=sha(canon(z)),python_claim_draw_true_archived=True,native_reason_separate=True,archived_disposition_only=True,old_teacher_game_feedback_bias_retained=s['semantics']['sample_is_played_move'],opening_only_rejects_not_full_gameplay=True,no_alias_dedupe_authorized=True,all_scoped_full_histories_legal=True,teacher_recomputed=False,scout_search_recomputed=False,prior_holdout_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 b=canon(receipt);need(len(b)<=g.MAX_OUT,'compact old first receipt cap');print(h.finish_receipt(f,leasepath,raw,out,b,root,guard),flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--lease',type=P,required=True);a.add_argument('--lease-sha256',required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args();run(x.root.resolve(strict=True),x.lease,x.lease_sha256,x.out)
