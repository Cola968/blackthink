#!/usr/bin/env python3
"""Independent first GEN17 report-backed shard legal path/sample identity proof only."""
import argparse,collections as C,datetime as dt,hashlib,os,pathlib,random,resource,time
import verify_early_prefix as e
P=pathlib.Path;chess=e.chess;req=e.req;sha=e.sha;canon=e.canon
RUN=e.RUN;SCOPE='AG04_GEN17_FIRST_REPORT_SHARD_PREFIX_V1';BASE='gen17-night/shard-244501000-480-20000';LEDGER=e.LEDGER;LO=244501000;N=480
PRODUCER='aff4ac7908f4892d345e1cf32a7e8a183819434f743022a0fb25ec8759371aba'
HELPER='01da3d13a989b483577511ff6a5e8a1ad275cd5c83aeffb6d477ed213df9d88f'
PIN={'OUTER-B1-B5-INTEGRATED-LEDGER.json':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','REPORT-BACKED-ZIP-ROLE-COMPONENT.json':'53c476692c6a94f1a7f7d1e94f63cf5c150ab5933f43f7b02c2beae22982a5b6','E113-ZIP1-ACTUAL.json':'00f3b8a71d78ff475767b2395cbc8eaf5512055f0a801b73362dce4eb868160b','E113-ZIP1-AG07-ACTUAL.json':'ed6190baaf4c982c8d2dce5799fd648fb972bbc8d68062e66a115e3d52143ca8'}
SRC={'gen17-night/produce.py':'e61860cec26144c7f137fcf3dc0cf0db58cd29387b63917d14a9f6b0b889c59f','gen17-recovery/selfplay_gen17.cpp':'7b76b9b58eeb68ca540e27d4d7bdd5e7e8ec28b60983bc7dc833022c045d7958','kaggle-partial-holdout/holdout_manifest.py':'b81ee86465ecf594fd617dab031ebb3bd64784f7a672a741fe6824f867db42be','bt-feature-audit/asp-kaggle-source/opening_keys.py':e.SRC['bt-feature-audit/asp-kaggle-source/opening_keys.py']}
REPORT='4f763ddecc77534706e3abae0ab68dc1388dae300494473a5c2297d763ca794d';CONTAINER='4ec1a0cd8205e0dbf8710cc65c1ba15770f607711ccb45193794decb392ccf3e'
NAMES={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(4)]};STDERR={f'worker{i}.stderr'for i in range(4)}
BOOK=('e4 e5 Nf3 Nc6 Bb5 a6','e4 e5 Nf3 Nc6 Bc4 Nf6','e4 c5 Nf3 d6 d4 cxd4','e4 c6 d4 d5 Nc3 dxe4','e4 e6 d4 d5 Nc3 Nf6','d4 d5 c4 e6 Nc3 Nf6','d4 Nf6 c4 g6 Nc3 Bg7','d4 Nf6 c4 e6 Nc3 Bb4','c4 e5 Nc3 Nf6 g3 d5','Nf3 d5 g3 c5 Bg2 Nc6','d4 d5 Nf3 Nf6 e3 e6','c4 c5 Nf3 Nf6 Nc3 Nc6')
def opening(i):
 b=chess.Board();out=[];r=random.Random(i)
 for token in BOOK[i%12].split():
  m=b.parse_san(token);out.append(m.uci());b.push(m)
 for _ in range(6):
  legal=sorted(b.legal_moves,key=chess.Move.uci);preferred=[m for m in legal if b.piece_type_at(m.from_square) in (1,2,3) and not b.is_capture(m) and not b.gives_check(m)]
  m=r.choice(preferred or legal);out.append(m.uci());b.push(m)
 return out
def move(b,u):
 m=chess.Move.from_uci(u);req(m.uci()==u and m in b.legal_moves,'legal UCI');return m
def replay(ms,guard):
 b=chess.Board();h=hashlib.sha256();n=0
 for j,u in enumerate(ms):
  guard();req(not b.is_game_over(claim_draw=False),'automatic terminal');b.push(move(b,u))
  if j>=9:h.update(e.canonical25(b));n+=1
 return b.result(claim_draw=True),h.hexdigest(),n
def game(g,seed,job,guard):
 req(set(g)=={'engine','index','moves','over','samples','stats'}and type(g['index'])is int and g['index']==seed and g['engine'].lower().startswith('blackthink') and g['over']in {'checkmate','stalemate','insufficient','75','50','50claim','threefold','threefold-next','ply-limit'},'worker identity')
 ms=g['moves'];ss=g['samples'];req(type(ms)is list and 12<=len(ms)<=300 and ms[:12]==job and type(ss)is list,'raw path bound')
 req([x['ply']for x in ss]==list(range(12,len(ms),5)) and all(type(x['ply'])is int and set(x)=={'ply','cp','mate','bestmove','actual_nodes','depth'}for x in ss),'sample schedule')
 b=chess.Board();samples={x['ply']:x for x in ss};h=hashlib.sha256();n=0;data=[]
 for j,u in enumerate(ms):
  guard();req(not b.is_game_over(claim_draw=False),'automatic terminal');m=move(b,u)
  if j in samples:
   x=samples[j];req(x['bestmove']==u and type(x['actual_nodes'])is int and x['actual_nodes']>0 and type(x['depth'])is int and x['depth']>=0,'old biased sampled move/telemetry')
   cp,mt=x['cp'],x['mate'];req((x['depth']==0 and cp is None and mt is None)or (x['depth']>0 and ((cp is None and type(mt)is int)or(mt is None and type(cp)is int))),'sample CP/mate type')
   data.append((x,b.fen(en_passant='legal'),int(b.occupied).bit_count(),b.turn,sha(e.canonical25(b))))
  b.push(m)
  if j>=9:h.update(e.canonical25(b));n+=1
 result=b.result(claim_draw=True);req((result=='*')==(g['over']=='ply-limit') and (result!='*'or len(ms)==300),'terminal native/Python identity')
 t=g['stats'];req(set(t)=={'nodes_sampled','nodes_fast','searches_sampled','searches_fast','seconds_sampled','seconds_fast','game_seconds','nodes_are_real'}and t['nodes_are_real']is True and all(type(t[k])is int and t[k]>=0 for k in ('nodes_sampled','nodes_fast','searches_sampled','searches_fast')) and t['searches_sampled']==len(ss) and t['searches_fast']==len(ms)-12-len(ss)and t['nodes_sampled']==sum(x['actual_nodes']for x in ss),'actual node linkage')
 for k in ('seconds_sampled','seconds_fast','game_seconds'):req(type(t[k])in (int,float)and t[k]>=0,'nonnegative telemetry')
 counts=C.Counter({'games_'+result:1});cand=[]
 if result=='*':counts['unresolved_games_excluded']+=1
 else:
  for x,fen,pieces,turn,key in data:
   counts['sampled_terminal_games']+=1
   if x['cp']is None or x['depth']<2 or abs(x['cp'])>1000:counts['excluded_mate_or_extreme_or_incomplete']+=1;continue
   if x['actual_nodes']!=20000:counts['excluded_nonexact_nodes']+=1;continue
   cand.append(dict(fen=fen,game_id=f'GEN17-SELF-NNUE-{seed}',ply=x['ply'],teacher_cp_stm=x['cp'],actual_nodes=x['actual_nodes'],depth=x['depth'],bestmove=x['bestmove'],game_result_white=result,outcome_stm=.5 if result=='1/2-1/2'else float((result=='1-0')==turn),phase='opening'if x['ply']<24 else'endgame'if pieces<=12 else'middlegame',split='devval'if seed%8==0 else'train_candidate',pieces=pieces,stm='white'if turn else'black',network_symmetry_sha256=key))
 return dict(seed=seed,plies=len(ms),samples=len(ss),post_ply9_paths=n,ordered_25B_paths_sha256=h.hexdigest(),result=result,termination=g['over'],nodes_sampled=t['nodes_sampled'],nodes_fast=t['nodes_fast']),cand,counts
def link(candidates,retained,excluded):
 def k(x):return x['game_id'],x['ply']
 rr={k(x):x for x in retained};ee={k(x):x for x in excluded};req(len(rr)==len(retained)and len(ee)==len(excluded)and not(rr.keys()&ee.keys()),'distinct row IDs')
 future_r=[];future_e=[];keys=set();counts=C.Counter()
 for x in candidates:
  q=k(x);req(q in rr or q in ee,'missing source disposition')
  if q in rr:
   req(canon(x)==canon(rr[q]) and x['network_symmetry_sha256']not in keys,'exact retained source identity');keys.add(x['network_symmetry_sha256']);future_r.append(x)
  else:
   y=ee[q];req(set(y)=={'game_id','ply','network_symmetry_sha256','reason'}and y['network_symmetry_sha256']==x['network_symmetry_sha256']and y['reason']in ('historical_AB','canonical_duplicate_prior_or_current'),'exact excluded row reason identity');future_e.append(y);counts['excluded_'+y['reason']]+=1
 req(canon(future_r)==canon(retained)and canon(future_e)==canon(excluded),'ordered source row coverage');return counts
def main():
 a=argparse.ArgumentParser()
 for k in ('root','producer','producer-lease','producer-receipt','verification-lease','verification-lease-sha256','out'):a.add_argument('--'+k,required=True)
 q=a.parse_args();root=P(q.root).resolve()
 def read(n):
  f=root/n;req(f.resolve()==f and f.is_file()and f.stat().st_size<=2*2**20,'bounded pinned control');return f.read_bytes()
 req(sha(read(q.producer))==PRODUCER and sha(P(e.__file__).read_bytes())==HELPER,'exact producer/independent replay helper')
 pb=read(q.producer_receipt);plb=read(q.producer_lease);lb=read(q.verification_lease);req(sha(lb)==q.verification_lease_sha256,'exact external lease SHA');p=e.decode(pb);pl=e.decode(plb);l=e.decode(lb);lo=dt.datetime.fromisoformat(l['issued_utc']);hi=dt.datetime.fromisoformat(l['expires_utc']);req(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=e.now()<hi and 0<(hi-lo).total_seconds()<=600,'current verifier lease')
 selfsha=sha(P(__file__).read_bytes());expected=dict(schema='RAM_AG07_GEN17_FIRST_REPORT_SHARD_TERMINAL_VERIFICATION_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=l['lease_id'],issued_utc=l['issued_utc'],expires_utc=l['expires_utc'],verifier_sha256=selfsha,independent_replay_helper_sha256=HELPER,producer_sha256=PRODUCER,producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),producer_exit=0,no_active_gen17_prefix_process=True,exclusive=True,no_other_heavy_jobs=True,max_cpu_threads=1,max_receipt_bytes=65536,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=3017867264,minimum_available_memory_bytes=1024**3,independent_representative_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 req(canon(l)==canon(expected) and type(l['lease_id'])is str and l['lease_id'].startswith('DOT-') and len(os.sched_getaffinity(0))==1,'exact root lease/CPU')
 resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));resource.setrlimit(resource.RLIMIT_CPU,(600,601));start=time.monotonic();deadline=start+(hi-e.now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();req(e.now()<hi and t<deadline,'absolute deadline')
  if t-last[0]>=1:
   st=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));req(st.f_bavail*st.f_frsize>=3017867264+65536 and mem>=1024**3,'live memory/storage');last[0]=t
 f=e.Reader(root,guard)
 req(p['schema']=='AG04_GEN17_FIRST_REPORT_SHARD_PREFIX_RECEIPT_V1' and p['scope']==SCOPE and p['source_run']==RUN and p['status']=='SCOPED_REPORT_SHARD_PREFIX_REVIEW_PENDING' and p['root_lease_sha256']==sha(plb) and p['verifier_sha256']==PRODUCER==pl['verifier_sha256'] and p['prior_receipt_pins']==PIN==pl['prior_receipt_pins'] and p['source_pins']==SRC==pl['source_pins'] and p['report_sha256']==REPORT and p['container_sha256']==CONTAINER,'exact actual producer')
 for k in ('teacher_recomputed','prior_holdout_selection_recomputed','candidate_wholepath_intersection_completed','all_prior_coverage_complete','source_generation_authorized','labels_authorized','training_authorized','global_historical_clearance'):req(p[k]is False,'producer scope '+k)
 for k in ('no_alias_dedupe_authorized','all_scoped_full_histories_legal','all_scoped_sample_source_identities_linked','old_teacher_game_feedback_bias_retained'):req(p[k]is True,'producer scope '+k)
 docs={n:e.decode(f.read(LEDGER+'/'+n,h))for n,h in PIN.items()};o=docs['OUTER-B1-B5-INTEGRATED-LEDGER.json'];req(o['all_scoped_b1_b5_byte_digests_independently_verified']is True and o['files_sha256']==sha(canon(o['files'])),'integrated exact byte ledger')
 rr={x['path']:{k:x[k]for k in ('path','sha256','bytes')}for x in o['files']if x['path'].startswith(BASE+'/')};req(set(rr)=={BASE+'/'+n for n in NAMES}and sum(x['bytes']for x in rr.values())==5579529,'first local exact9 refs')
 req(sorted(x['path']for x in o['files']if x['path'].startswith('gen17-night/shard-')and x['path'].endswith('/REPORT.json'))[0]==BASE+'/REPORT.json','first report shard')
 zg=docs['E113-ZIP1-ACTUAL.json'];zi=docs['E113-ZIP1-AG07-ACTUAL.json'];role=docs['REPORT-BACKED-ZIP-ROLE-COMPONENT.json'];gp=[x for x in role['proved_groups']if x['container_sha256']==CONTAINER]
 req(len(gp)==1 and gp[0]['paths']==zg['all_container_path_refs_retained']==zi['all_container_path_refs_retained']==p['all_container_path_refs_retained'] and zi['exact_member_row_equality']is True and zi['member_rows_sha256']==zg['member_rows_sha256']==gp[0]['member_rows_sha256']==sha(canon(zg['member_rows'])),'exact actual ZIP1 proof')
 req({x['expected_ref']['path']:x['expected_ref']for x in zg['member_rows']if x['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'}==rr,'exact nine local alias refs')
 for n,h in SRC.items():f.read(n,h)
 for n,h in e.CHESS.items():f.read('gen17-night/deps/chess/'+n,h)
 req(P(chess.__file__).resolve().parent==root/'gen17-night/deps/chess' and chess.__version__=='1.11.2','exact chess dependency')
 def get(n):x=rr[BASE+'/'+n];return f.read(x['path'],x['sha256'],x['bytes'])
 report=e.decode(get('REPORT.json'));req(rr[BASE+'/REPORT.json']['sha256']==REPORT and report['training_authorized']is False and report['seeds']==[LO,LO+N-1]and report['games_attempted']==N and report['workers']==4 and report['valid_complete_games']==475 and report['eligible_local_candidates']==8571 and report['producer_sha256']==SRC['gen17-night/produce.py']and report['engine_source_sha256']==SRC['gen17-recovery/selfplay_gen17.cpp'],'exact report provenance')
 req(set(report['files'])==(NAMES-{'REPORT.json'})|STDERR and all(report['files'][n]==rr[BASE+'/'+n]['sha256']for n in NAMES-{'REPORT.json'}) and {x.name for x in (root/BASE).iterdir()}==NAMES|STDERR,'exact report file membership')
 for n in STDERR:req(f.read(BASE+'/'+n,sha(b''),0)==b'' and report['files'][n]==sha(b''),'empty exact stderr')
 jobs=e.decode(get('jobs.json'));req(len(jobs)==N and [x[0]for x in jobs]==list(range(LO,LO+N)),'all opening seeds')
 for i,ms in jobs:guard();req(type(i)is int and ms==opening(i),'exact independent opening regeneration')
 req(len({tuple(m)for _,m in jobs})>=N*.95,'opening diversity');jm=dict(jobs);games={};led={};cand={};counts=C.Counter()
 for w in range(4):
  rs=e.rows(get(f'worker{w}.jsonl'));req([x['index']for x in rs]==list(range(LO+w,LO+N,4)),'worker exact seed slice')
  for g in rs:
   i=g['index'];req(i not in games,'duplicate worker game');z,cc,t=game(g,i,jm[i],guard);games[i]=g;led[i]=z;cand[i]=cc;counts.update(t)
 req(set(games)==set(jm),'exact worker membership');complete=e.rows(get('games-complete.jsonl'));want=[dict(seed=i,result=led[i]['result'],moves=games[i]['moves'],termination=games[i]['over'])for i in sorted(games)if led[i]['result']!='*'];req(canon(complete)==canon(want)and len(complete)==475,'exact complete duplicate subset')
 cl=[]
 for x in complete:
  result,digest,n=replay(x['moves'],guard);i=x['seed'];req(result==x['result'] and digest==led[i]['ordered_25B_paths_sha256'] and n==led[i]['post_ply9_paths'],'independently replay complete duplicate')
  cl.append(dict(seed=i,plies=len(x['moves']),post_ply9_paths=n,ordered_25B_paths_sha256=digest))
 rl=[led[i]for i in sorted(led)];candidate=[x for i in sorted(cand)for x in cand[i]];retained=e.rows(get('retained.jsonl'));excluded=e.rows(get('excluded.jsonl'));counts.update(link(candidate,retained,excluded))
 req(dict(counts)==report['counts']==p['report_counts'] and len(retained)==8571 and len(excluded)==71 and sum(x['nodes_sampled']+x['nodes_fast']for x in rl)==report['all_actual_nodes']and sum(x['nodes_sampled']for x in rl if x['result']!='*')==report['sample_nodes_terminal_games'],'exact report aggregate row/node counts')
 for k,fn in [('split_counts',lambda x:x['split']),('phase',lambda x:x['phase']),('side',lambda x:x['stm']),('material_piece_count_bins4',lambda x:str(x['pieces']//4*4)),('abs_cp_bins100',lambda x:str(abs(x['teacher_cp_stm'])//100*100))]:req(dict(C.Counter(fn(x)for x in retained))==report[k],'retained report cell')
 req(rl==p['raw_game_ledger'] and sha(canon(rl))==p['raw_game_ledger_sha256'] and cl==p['complete_game_ledger'] and sha(canon(cl))==p['complete_game_ledger_sha256'],'exact independent raw/complete ledger equality')
 req(p['file_refs']==[rr[x]for x in sorted(rr)] and (p['actual_worker_games_replayed'],p['actual_complete_paths_replayed'],p['actual_planned_openings_regenerated'],p['retained_rows_linked'],p['excluded_rows_linked'])==(480,475,480,8571,71),'producer exact totals')
 def terminal():
  f.terminal();req(read(q.producer_receipt)==pb and read(q.producer_lease)==plb and read(q.verification_lease)==lb,'exact control drift');guard()
 terminal();out=P(q.out);req(out.parent.resolve().is_relative_to(root)and not out.exists(),'fresh scoped output')
 receipt=dict(schema='AG07_GEN17_FIRST_REPORT_SHARD_TERMINAL_INDEPENDENT_V1',scope=SCOPE,source_run=RUN,agent='AG07',status='SCOPED_REPORT_SHARD_PREFIX_INDEPENDENT_REVIEW_PENDING',producer_receipt_sha256=sha(pb),producer_lease_sha256=sha(plb),verification_lease_sha256=sha(lb),exclusive_verification_lease=l['lease_id'],verifier_sha256=selfsha,raw_game_ledger_sha256=sha(canon(rl)),complete_game_ledger_sha256=sha(canon(cl)),actual_worker_games_replayed=480,actual_complete_paths_replayed=475,actual_planned_openings_regenerated=480,worker_path_plies=sum(x['plies']for x in rl),complete_duplicate_path_plies=sum(x['plies']for x in cl),worker_sample_rows=sum(x['samples']for x in rl),retained_rows_linked=8571,excluded_rows_linked=71,exact_independent_raw_and_complete_ledger_equality=True,all_scoped_sample_source_identities_linked=True,old_teacher_game_feedback_bias_retained=True,no_alias_dedupe_authorized=True,teacher_recomputed=False,prior_holdout_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,global_historical_clearance=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,wall_s=time.monotonic()-start)
 bb=canon(receipt);req(len(bb)<=65536,'receipt cap');guard()
 with out.open('xb')as o:o.write(bb);o.flush();os.fsync(o.fileno())
 req(out.read_bytes()==bb,'readback');terminal();print(sha(bb))
if __name__=='__main__':main()
