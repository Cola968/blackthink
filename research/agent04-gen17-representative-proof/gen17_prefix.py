#!/usr/bin/env python3
"""One fixed earliest byte-proven GEN17 local shard, independent source identity/history proof ONLY."""
import argparse,collections,datetime as dt,hashlib,importlib.util,math,os,pathlib,random,resource,time
P=pathlib.Path;sha=lambda b:hashlib.sha256(b).hexdigest();HELPER_SHA='903d6a83a14f64b05df2648507a2f702d30bd47ab893196c7337bef8642505f1'
HELPER=P(__file__).resolve().parent.parent/'agent04-early-prefix-proof/early_prefix.py'
if sha(HELPER.read_bytes())!=HELPER_SHA:raise ValueError('reviewed helper SHA mismatch')
spec=importlib.util.spec_from_file_location('AG04_early_replay_helper',HELPER);h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
chess=h.chess;need=h.need;canon=h.canon;parse=h.parse;now=h.now
RUN='AG05-V3-DIFF-QUARANTINE-DEVREF-20261225';SCOPE='AG04_GEN17_FIRST_REPORT_SHARD_PREFIX_V1';BASE='gen17-night/shard-244501000-480-20000';LEDGER='day25-expansion/agent05-quarantine-outer-inventory';LO=244501000;N=480;W=4
PIN={'OUTER-B1-B5-INTEGRATED-LEDGER.json':'369da42574df712f3f0106a1a01dfb87f7460c8840e6d6fccf6374a4c8c44b09','REPORT-BACKED-ZIP-ROLE-COMPONENT.json':'53c476692c6a94f1a7f7d1e94f63cf5c150ab5933f43f7b02c2beae22982a5b6','E113-ZIP1-ACTUAL.json':'00f3b8a71d78ff475767b2395cbc8eaf5512055f0a801b73362dce4eb868160b','E113-ZIP1-AG07-ACTUAL.json':'ed6190baaf4c982c8d2dce5799fd648fb972bbc8d68062e66a115e3d52143ca8'}
SRC={'gen17-night/produce.py':'e61860cec26144c7f137fcf3dc0cf0db58cd29387b63917d14a9f6b0b889c59f','gen17-recovery/selfplay_gen17.cpp':'7b76b9b58eeb68ca540e27d4d7bdd5e7e8ec28b60983bc7dc833022c045d7958','kaggle-partial-holdout/holdout_manifest.py':'b81ee86465ecf594fd617dab031ebb3bd64784f7a672a741fe6824f867db42be','bt-feature-audit/asp-kaggle-source/opening_keys.py':h.SRC['bt-feature-audit/asp-kaggle-source/opening_keys.py']}
REPORT_SHA='4f763ddecc77534706e3abae0ab68dc1388dae300494473a5c2297d763ca794d';CONTAINER='4ec1a0cd8205e0dbf8710cc65c1ba15770f607711ccb45193794decb392ccf3e'
NAMES={'REPORT.json','jobs.json','games-complete.jsonl','retained.jsonl','excluded.jsonl',*[f'worker{i}.jsonl'for i in range(W)]};STDERR={f'worker{i}.stderr'for i in range(W)}
BOOK=['e4 e5 Nf3 Nc6 Bb5 a6','e4 e5 Nf3 Nc6 Bc4 Nf6','e4 c5 Nf3 d6 d4 cxd4','e4 c6 d4 d5 Nc3 dxe4','e4 e6 d4 d5 Nc3 Nf6','d4 d5 c4 e6 Nc3 Nf6','d4 Nf6 c4 g6 Nc3 Bg7','d4 Nf6 c4 e6 Nc3 Bb4','c4 e5 Nc3 Nf6 g3 d5','Nf3 d5 g3 c5 Bg2 Nc6','d4 d5 Nf3 Nf6 e3 e6','c4 c5 Nf3 Nf6 Nc3 Nc6']
MAX_OUT=2**20;FLOOR=3017867264
SAMPLE={'ply','cp','mate','bestmove','actual_nodes','depth'}
STATS={'nodes_sampled','nodes_fast','searches_sampled','searches_fast','seconds_sampled','seconds_fast','game_seconds','nodes_are_real'}
OVER={'checkmate','stalemate','insufficient','75','50','50claim','threefold','threefold-next','ply-limit'}

def preflight(f):
 docs={k:parse(f.read(LEDGER+'/'+k,v))for k,v in PIN.items()};info=docs['OUTER-B1-B5-INTEGRATED-LEDGER.json'];need(info['all_scoped_b1_b5_byte_digests_independently_verified']is True and info['files_sha256']==sha(canon(info['files'])),'integrated exact byte ledger')
 rr={p:x for p,x in h.refs(info['files']).items()if p.startswith(BASE+'/')};need(set(rr)=={BASE+'/'+n for n in NAMES} and sum(x['bytes']for x in rr.values())==5579529,'first local original shard exact9 refs')
 # Deterministic first report descriptor in immutable complete GEN17 metadata; no other raw shard opened.
 all_reports=sorted(x['path']for x in info['files']if x['path'].startswith('gen17-night/shard-')and x['path'].endswith('/REPORT.json'));need(len(all_reports)==432 and all_reports[0]==BASE+'/REPORT.json','deterministic earliest original report-backed shard')
 comp=docs['REPORT-BACKED-ZIP-ROLE-COMPONENT.json'];need(comp['proved_groups_sha256']==sha(canon(comp['proved_groups']))and comp['actual_group_count']==432 and comp['actual_legal_replay']is False,'prior archive role component');gp=[x for x in comp['proved_groups']if x['container_sha256']==CONTAINER];need(len(gp)==1 and gp[0]['proof_pair']==1 and len(gp[0]['paths'])==3,'exact first earlier proven container group')
 p=docs['E113-ZIP1-ACTUAL.json'];i=docs['E113-ZIP1-AG07-ACTUAL.json'];need(p['container_sha256']==CONTAINER and p['all_container_path_refs_retained']==i['all_container_path_refs_retained']==gp[0]['paths'] and p['all_members_exact_classified']is True and i['exact_member_row_equality']is True and i['bindings']['producer_receipt_sha256']==PIN['E113-ZIP1-ACTUAL.json'] and p['member_rows_sha256']==i['member_rows_sha256']==gp[0]['member_rows_sha256']==sha(canon(p['member_rows'])),'exact archive proof pair')
 alias={x['expected_ref']['path']:x['expected_ref']for x in p['member_rows']if x['role']=='PRODUCER_MEMBER_MATCHES_INDEPENDENT_LOCAL_REF'};need(alias==rr,'exact nine archive member local aliases')
 source={n:f.read(n,s)for n,s in SRC.items()};report=parse(f.read(BASE+'/REPORT.json',REPORT_SHA,rr[BASE+'/REPORT.json']['bytes']));need(report['producer_sha256']==SRC['gen17-night/produce.py']and report['engine_source_sha256']==SRC['gen17-recovery/selfplay_gen17.cpp']and report['network_sha256']=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'and report['engine_sha256']=='2e5bed5bffffe0067402f72d6468bf0b2ba93ff73eae4ba89b5148b8a16f9c09'and report['training_authorized']is False and report['seeds']==[LO,LO+N-1]and report['workers']==W and report['games_attempted']==N and report['valid_complete_games']==475 and report['eligible_local_candidates']==8571,'exact prior source/report provenance')
 cfg=report['config'];need(cfg[0]=='--eval-file'and cfg[1].endswith('/gen17-recovery/gen13-c0.bnn')and cfg[2:]==['--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5'],'exact original biased-source config')
 need(set(report['files'])==(NAMES-{'REPORT.json'})|STDERR and all(report['files'][n]==rr[BASE+'/'+n]['sha256']for n in NAMES-{'REPORT.json'})and all(report['files'][n]==sha(b'')for n in STDERR),'exact report file digest links');d=f.root/BASE;need({x.name for x in d.iterdir()}==NAMES|STDERR,'exact original shard file set')
 for n in NAMES:need(f.path(BASE+'/'+n).stat().st_size==rr[BASE+'/'+n]['bytes'],'exact local file size')
 for n in STDERR:need(f.read(BASE+'/'+n,sha(b''),0)==b'','stderr nonempty unexpected')
 return rr,report,gp[0]

def opening(seed):
 b=chess.Board();ms=[];rng=random.Random(seed)
 for san in BOOK[seed%len(BOOK)].split():m=b.parse_san(san);ms.append(m.uci());b.push(m)
 for _ in range(6):
  choices=sorted(b.legal_moves,key=lambda m:m.uci());good=[m for m in choices if not b.is_capture(m)and not b.gives_check(m)and b.piece_type_at(m.from_square)in (chess.PAWN,chess.KNIGHT,chess.BISHOP)];m=rng.choice(good or choices);ms.append(m.uci());b.push(m)
 return ms

def verify_game(g,seed,job,guard):
 need(set(g)=={'engine','index','moves','over','samples','stats'}and type(g['engine'])is str and g['engine'].lower().startswith('blackthink')and h.strict(g['index'])and g['index']==seed and g['over']in OVER,'exact worker schema/id/source reason')
 ms=g['moves'];samples=g['samples'];need(type(ms)is list and 12<=len(ms)<=300 and ms[:12]==job and type(samples)is list,'original seed prefix/ply cap');need(all(set(x)==SAMPLE and h.strict(x['ply'])for x in samples)and [s['ply']for s in samples]==list(range(12,len(ms),5)),'exact sampled ply schedule')
 by={s['ply']:s for s in samples};b=chess.Board();raw_positions=[];digest=hashlib.sha256();path_count=0
 for ply,u in enumerate(ms):
  guard();need(not b.is_game_over(claim_draw=False),'move after automatic terminal');m=h.legal_move(b,u)
  if ply in by:
   s=by[ply];need(u==s['bestmove']and h.strict(s['actual_nodes'])and s['actual_nodes']>0 and h.strict(s['depth'])and s['depth']>=0,'original biased sampled game move/source telemetry');cp,mt=s['cp'],s['mate'];need((s['depth']==0 and cp is None and mt is None)or (s['depth']>0 and ((cp is None and h.strict(mt))or (mt is None and h.strict(cp)))),'exact sample score shape');raw_positions.append((b.fen(en_passant='legal'),s,chess.popcount(b.occupied),b.turn,sha(h.canonical(b))))
  b.push(m)
  if ply+1>=10:digest.update(h.canonical(b));path_count+=1
 result=b.result(claim_draw=True);need((result=='*')==(g['over']=='ply-limit'),'native/Python complete-set disagreement');need(result!='*'or len(ms)==300,'unfinished below cap')
 st=g['stats'];need(set(st)==STATS and st['nodes_are_real']is True and all(h.strict(st[k])and st[k]>=0 for k in ('nodes_sampled','nodes_fast','searches_sampled','searches_fast'))and st['searches_sampled']==len(samples)and st['searches_fast']==len(ms)-12-len(samples)and st['nodes_sampled']==sum(s['actual_nodes']for s in samples)and all(type(st[k])in (int,float)and math.isfinite(st[k])and st[k]>=0 for k in ('seconds_sampled','seconds_fast','game_seconds')),'raw actual node/sample telemetry linkage')
 cand=[];counts=collections.Counter();counts['games_'+result]+=1
 if result=='*':counts['unresolved_games_excluded']+=1
 else:
  for fen,s,pieces,turn,key in raw_positions:
   counts['sampled_terminal_games']+=1
   if s['cp'] is None or s['depth']<2 or abs(s['cp'])>1000:counts['excluded_mate_or_extreme_or_incomplete']+=1;continue
   if s['actual_nodes']!=20000:counts['excluded_nonexact_nodes']+=1;continue
   cp=s['cp'];ph='opening'if s['ply']<24 else 'endgame'if pieces<=12 else 'middlegame';wdl=.5 if result=='1/2-1/2'else float((result=='1-0')==turn)
   cand.append(dict(fen=fen,game_id=f'GEN17-SELF-NNUE-{seed}',ply=s['ply'],teacher_cp_stm=cp,actual_nodes=s['actual_nodes'],depth=s['depth'],bestmove=s['bestmove'],game_result_white=result,outcome_stm=wdl,phase=ph,split='devval'if seed%8==0 else'train_candidate',pieces=pieces,stm='white'if turn else'black',network_symmetry_sha256=key))
 return dict(seed=seed,plies=len(ms),samples=len(samples),post_ply9_paths=path_count,ordered_25B_paths_sha256=digest.hexdigest(),result=result,termination=g['over'],nodes_sampled=st['nodes_sampled'],nodes_fast=st['nodes_fast']),cand,counts

def linked_rows(candidate,retained,excluded):
 rr={(x['game_id'],x['ply']):x for x in retained};ee={(x['game_id'],x['ply']):x for x in excluded};need(len(rr)==len(retained)and len(ee)==len(excluded)and not(rr.keys()&ee.keys()),'retained/excluded row identity');seen=set();r_order=[];e_order=[];counts=collections.Counter()
 for x in candidate:
  k=(x['game_id'],x['ply']);need(k in rr or k in ee,'missing eligible sample disposition')
  if k in rr:need(h.identical(x,rr[k]) and x['network_symmetry_sha256']not in seen,'retained exact row/key uniqueness');r_order.append(k);seen.add(x['network_symmetry_sha256'])
  else:
   z=ee[k];need(set(z)=={'game_id','ply','network_symmetry_sha256','reason'}and z['network_symmetry_sha256']==x['network_symmetry_sha256']and z['reason']in ('historical_AB','canonical_duplicate_prior_or_current'),'excluded exact identity/reason provenance');counts['excluded_'+z['reason']]+=1;e_order.append(k)
 need(r_order==list(rr)and e_order==list(ee),'original ordered retained/excluded exact coverage');return counts

def prove(f,rr,report,guard):
 def get(n):x=rr[BASE+'/'+n];return f.read(x['path'],x['sha256'],x['bytes'])
 jobs=parse(get('jobs.json'));need(type(jobs)is list and len(jobs)==N and [x[0]for x in jobs]==list(range(LO,LO+N)),'exact job seed coverage/order')
 for seed,ms in jobs:guard();need(h.strict(seed)and ms==opening(seed),'exact original seeded opening generation')
 need(len({tuple(m)for _,m in jobs})>=N*.95,'original opening diversity predicate');jobmap=dict(jobs);games={};ledgers={};all_candidates={};counts=collections.Counter()
 for w in range(W):
  rows=h.lines(get(f'worker{w}.jsonl'));need([g['index']for g in rows]==list(range(LO+w,LO+N,W)),'exact worker seed slice/order')
  for g in rows:
   seed=g['index'];need(seed not in games,'duplicate worker game seed');z,c,cc=verify_game(g,seed,jobmap[seed],guard);games[seed]=g;ledgers[seed]=z;all_candidates[seed]=c;counts.update(cc)
 need(set(games)==set(jobmap),'worker exact full seed coverage');complete=h.lines(get('games-complete.jsonl'));want=[dict(seed=i,result=ledgers[i]['result'],moves=games[i]['moves'],termination=games[i]['over'])for i in sorted(games)if ledgers[i]['result']!='*'];need(h.identical(complete,want) and len(complete)==475,'complete exact worker terminal subset')
 # Replay every complete physical path separately (duplicate history, never dedupe), compare terminal and ordered path SHA.
 complete_rows=[]
 for a in complete:
  guard();i=a['seed'];b=chess.Board();dig=hashlib.sha256();np=0
  for ply,u in enumerate(a['moves']):
   guard();need(not b.is_game_over(claim_draw=False),'complete move after automatic terminal');b.push(h.legal_move(b,u))
   if ply+1>=10:dig.update(h.canonical(b));np+=1
  need(b.result(claim_draw=True)==a['result'] and dig.hexdigest()==ledgers[i]['ordered_25B_paths_sha256'] and np==ledgers[i]['post_ply9_paths'],'independent complete legal path parity');complete_rows.append(dict(seed=i,plies=len(a['moves']),post_ply9_paths=np,ordered_25B_paths_sha256=dig.hexdigest()))
 candidate=[x for seed in sorted(games)for x in all_candidates[seed]];retained=h.lines(get('retained.jsonl'));excluded=h.lines(get('excluded.jsonl'));counts.update(linked_rows(candidate,retained,excluded));need(dict(counts)==report['counts'] and len(retained)==report['eligible_local_candidates']==8571 and len(excluded)==71 and len(candidate)==len(retained)+len(excluded),'exact producer aggregate/identity counts')
 need(sum(x['nodes_sampled']+x['nodes_fast']for x in ledgers.values())==report['all_actual_nodes']and sum(x['nodes_sampled']for x in ledgers.values()if x['result']!='*')==report['sample_nodes_terminal_games'],'reported actual node ledger linkage')
 for k,fun in [('split_counts',lambda x:x['split']),('phase',lambda x:x['phase']),('side',lambda x:x['stm']),('material_piece_count_bins4',lambda x:str(x['pieces']//4*4)),('abs_cp_bins100',lambda x:str(abs(x['teacher_cp_stm'])//100*100))]:need(dict(collections.Counter(fun(x)for x in retained))==report[k],'retained report '+k)
 return [ledgers[i]for i in sorted(ledgers)],complete_rows,dict(counts),len(retained),len(excluded)

def run(root,leasepath,lease_sha,out):
 need(leasepath.is_file()and not leasepath.is_symlink()and leasepath.stat().st_size<=65536,'lease file');raw=leasepath.read_bytes();doc=parse(raw);need(h.issha(lease_sha)and sha(raw)==lease_sha and raw==canon(doc),'exact external lease SHA');lo=dt.datetime.fromisoformat(doc['issued_utc']);hi=dt.datetime.fromisoformat(doc['expires_utc']);need(lo.utcoffset()==hi.utcoffset()==dt.timedelta(0)and lo<=now()<hi and 0<(hi-lo).total_seconds()<=600,'current separate representative proof lease');self_sha=sha(P(__file__).read_bytes())
 expected=dict(schema='RAM_AG04_GEN17_FIRST_REPORT_SHARD_PROOF_LEASE_V1',scope=SCOPE,source_run=RUN,coordinator='Ram Dotman',lease_id=doc.get('lease_id'),issued_utc=lo.isoformat(),expires_utc=hi.isoformat(),verifier_sha256=self_sha,reviewed_replay_helper_sha256=HELPER_SHA,prior_receipt_pins=PIN,source_pins=SRC,report_sha256=REPORT_SHA,container_sha256=CONTAINER,cpu=doc.get('cpu'),max_cpu_threads=1,max_receipt_bytes=MAX_OUT,max_address_space_bytes=512*2**20,minimum_workspace_free_bytes=FLOOR,minimum_available_memory_bytes=1024**3,output_path=str(out.absolute()),exclusive=True,no_other_heavy_jobs=True,representative_scope_legal_replay_authorized=True,source_generation_authorized=False,candidate_intersection_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,pc_off=True,budget_eur=0)
 need(h.identical(doc,expected) and type(doc['lease_id'])is str and doc['lease_id'].startswith('DOT-') and h.strict(doc['cpu']) and doc['cpu']in os.sched_getaffinity(0),'exact typed root lease');os.sched_setaffinity(0,{doc['cpu']});resource.setrlimit(resource.RLIMIT_AS,(512*2**20,512*2**20));start=time.monotonic();deadline=start+(hi-now()).total_seconds();last=[-1.]
 def guard():
  t=time.monotonic();need(now()<hi and t<deadline,'absolute representative scope deadline')
  if t-last[0]>=1:
   fs=os.statvfs(root);mem=next(int(x.split()[1])*1024 for x in P('/proc/meminfo').read_text().splitlines()if x.startswith('MemAvailable:'));need(fs.f_bavail*fs.f_frsize>=FLOOR+MAX_OUT and mem>=1024**3,'live disk/memory floor');last[0]=t
 need(not out.exists()and not out.is_symlink()and out.parent.resolve().is_relative_to(root),'fresh scoped receipt');f=h.Files(root,guard);ch=P(chess.__file__).resolve().parent;need(ch==root/'gen17-night/deps/chess'and chess.__version__=='1.11.2'and {x.name:sha(x.read_bytes())for x in ch.glob('*.py')}==h.CHESS,'exact reviewed independent chess package')
 rr,report,grp=preflight(f);rows,complete,counts,nr,ne=prove(f,rr,report,guard);f.close();need(leasepath.read_bytes()==raw,'lease drift')
 receipt=dict(schema='AG04_GEN17_FIRST_REPORT_SHARD_PREFIX_RECEIPT_V1',scope=SCOPE,status='SCOPED_REPORT_SHARD_PREFIX_REVIEW_PENDING',source_run=RUN,verifier_sha256=self_sha,reviewed_replay_helper_sha256=HELPER_SHA,root_lease_sha256=lease_sha,prior_receipt_pins=PIN,source_pins=SRC,report_sha256=REPORT_SHA,container_sha256=CONTAINER,all_container_path_refs_retained=grp['paths'],no_alias_dedupe_authorized=True,actual_original_local_shards_replayed=1,actual_worker_paths_replayed=W,actual_worker_games_replayed=len(rows),actual_complete_paths_replayed=len(complete),actual_planned_openings_regenerated=N,all_scoped_full_histories_legal=True,all_scoped_sample_source_identities_linked=True,worker_path_plies=sum(x['plies']for x in rows),complete_duplicate_path_plies=sum(x['plies']for x in complete),worker_sample_rows=sum(x['samples']for x in rows),retained_rows_linked=nr,excluded_rows_linked=ne,report_counts=counts,raw_game_ledger=rows,raw_game_ledger_sha256=sha(canon(rows)),complete_game_ledger=complete,complete_game_ledger_sha256=sha(canon(complete)),file_refs=[rr[k]for k in sorted(rr)],old_teacher_game_feedback_bias_retained=True,teacher_recomputed=False,prior_holdout_selection_recomputed=False,candidate_wholepath_intersection_completed=False,all_prior_coverage_complete=False,source_generation_authorized=False,labels_authorized=False,training_authorized=False,global_historical_clearance=False,wall_s=time.monotonic()-start,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 b=canon(receipt);need(len(b)<=MAX_OUT,'representative receipt cap');print(h.finish_receipt(f,leasepath,raw,out,b,root,guard),flush=True)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--lease',type=P,required=True);a.add_argument('--lease-sha256',required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args();run(x.root.resolve(strict=True),x.lease,x.lease_sha256,x.out)
