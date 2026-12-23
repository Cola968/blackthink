#!/usr/bin/env python3
"""Fresh disjoint reference research, no training or per-position output."""
import concurrent.futures as cf, hashlib,json,math,os,random,shutil,statistics as st,subprocess,sys,tarfile,tempfile,time
from collections import Counter,defaultdict
from pathlib import Path
C='723c1744992f3df3c0a618033aadab7ba8546b12'
SOURCE='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855'
ENGINE='81a3447776aee0b1e0bba18cc981d71ff0cc5a92aec5f750544e85c08a975ded'
NATIVE='e7f44b16e293ec4d8854d9accbc9cfd3b9374a13786d9a6e70e971569730dcd2'
ORIGINAL='27d6e0f635a9ce100c30e725f95d55b25167223f8e4adc8d98e010ffaa19c79f'
BASE='c7b48b0e8a8f3c603d077d14f2e8227ffbe39c9db2100fb251259d12a1a3ba1d'
PILOT='309a21fa3168efd10a637d0a9f589c2045312e13b46c2a2ca6d24e846413a56a'
PACKS={'pack-common10k':'f24a9d879337a6541189672911d1fe681747f9d83ceeb620b688642127061bbf','pack-random40k':'62cc1d94f8dd3cbc5660f614bdd00efcdfddef33961fdb890fa310be8f89daba','pack-adaptive40k':'23cd252827d24e1f0c7d7fe698aed45fce8b814a1874587aa02fda1431a4519d'}
SEED=2026122397; PRIOR_SEED=2026122391; N=1024; GAMES=1200
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text())
def valid(r):return r['status']=='valid'
def cls(r,band=50):
 if not valid(r):return None
 if r['mate'] is not None:return 1 if r['mate']>0 else -1
 return 1 if r['cp']>band else -1 if r['cp']< -band else 0
def strict(r):return valid(r) and r['strict_reason'] is None
def cp_ok(r):return valid(r) and r['cp'] is not None
def budget(a,scout,phase):
 # Fixed quantile tiers: 1/16 deep 200k, 3/16 40k, 5/16 10k, 7/16 scout only.
 # Rank uses shallow/original disagreement, not reference or deeper labels.
 def priority(i):
  x,y=a[i],scout[i]
  return (0 if cp_ok(x) and cp_ok(y) else 2000)+ (abs(x['cp']-y['cp']) if cp_ok(x) and cp_ok(y) else 0)+ (75 if x['move']!=y['move'] else 0) + (100 if cls(x)!=cls(y) else 0)
 order=sorted(a,key=lambda i:(-priority(i),i));n=len(order)
 d={i:(200000 if j<n//16 else 40000 if j<n//4 else 10000 if j<9*n//16 else 2500) for j,i in enumerate(order)}
 rng=random.Random(SEED+2);e={};groups=defaultdict(list)
 for i in sorted(a):groups[phase[i]].append(i)
 for ph,ids in sorted(groups.items()):
  caps=[d[i] for i in ids];rng.shuffle(caps);e.update(zip(ids,caps))
 need(Counter(d.values())==Counter(e.values()),'tier count mismatch')
 return d,e
def random_plan(caps):
 rng=random.Random(SEED+11)
 primary=[(i,caps[i]) for i in sorted(caps) if caps[i]>2500];rng.shuffle(primary)
 reserve=[(i,10000) for i in sorted(caps) if caps[i]==2500];rng.shuffle(reserve)
 return primary+reserve
def next_wave(plan,cursor,remaining):
 # Reserve nominal caps, then charge actual SearchResult.nodes. A truncated
 # last request is real work on a preordered position, never artificial padding.
 wave={};reserved=0;truncated=0
 while cursor<len(plan) and remaining-reserved>2500:
  i,cap=plan[cursor];cap2=min(cap,remaining-reserved)
  if cap2<=2500:break
  wave[i]=cap2;cursor+=1;reserved+=cap2
  truncated+=cap2<cap
 return wave,cursor,truncated
def actual_matched_random(plan,scout,sc,target,batch):
 budget=target-sc['actual_nodes'];need(budget>0,'nonpositive upgrade budget')
 total=0;cursor=0;truncated=0;updates={};costs=[]
 for _ in range(len(plan)):
  remaining=budget-total
  if remaining<=2500 or cursor>=len(plan):break
  wave,cursor,cut=next_wave(plan,cursor,remaining)
  if not wave:break
  new,receipt=batch(wave)
  need(set(new)==set(wave) and not set(new)&set(updates),'random wave invalid/duplicate')
  updates.update(new);costs.append(receipt);total+=receipt['actual_nodes'];truncated+=cut
 realized=sc['actual_nodes']+total
 return {**scout,**updates}, {'actual_nodes':realized,'nominal_nodes':sc['nominal_nodes']+sum(x['nominal_nodes'] for x in costs),'worker_s':sc['worker_s']+sum(x['worker_s'] for x in costs),'wall_s':sc['wall_s']+sum(x['wall_s'] for x in costs),'target_actual_nodes':target,'actual_upgrade_nodes':total,'upgraded_positions':len(updates),'retained_scout_positions':len(scout)-len(updates),'truncated_real_requests':truncated,'waves':len(costs),'wave_receipts':costs,'stop_remaining_nodes':target-realized,'matched_within_0_5_percent':abs(target-realized)/target<=0.005,'shared_scout':sc,'cap_counts_realized':dict(Counter(v['cap'] for v in updates.values()))}
def stats(ids,r,t):
 if not ids:return {'n':0}
 errors=[t[i]['cp']-r[i]['cp'] for i in ids]
 return {'n':len(ids),'mae_cp':st.mean(map(abs,errors)),'rmse_cp':math.sqrt(st.mean(x*x for x in errors)),'median_abs_cp':st.median(map(abs,errors)),'bias_cp':st.mean(errors)}
def diff_ci(ids,r,d,e):
 if not ids:return None
 vals=[abs(d[i]['cp']-r[i]['cp'])-abs(e[i]['cp']-r[i]['cp']) for i in ids]
 rng=random.Random(SEED+3);boot=sorted(st.mean(rng.choices(vals,k=len(vals))) for _ in range(1000))
 return {'n':len(ids),'mean_delta_mae_cp_D_minus_E':st.mean(vals),'bootstrap95':[boot[25],boot[974]],'unit':'one position per independently seeded game; descriptive'}
def metrics(ref,arms,d,e,ph):
 ids=set(ref);need(all(set(x)==ids for x in arms.values()),'IDs mismatch')
 common=sorted(i for i in ids if cp_ok(ref[i]) and all(cp_ok(x[i]) for x in arms.values()))
 common_strict=sorted(i for i in common if strict(ref[i]) and all(strict(x[i]) for x in arms.values()))
 common_de=sorted(i for i in ids if cp_ok(ref[i]) and cp_ok(arms['D'][i]) and cp_ok(arms['E'][i]))
 out={}
 for name,x in arms.items():
  cp_pair=sorted(i for i in ids if cp_ok(ref[i]) and cp_ok(x[i]))
  class_pair=[i for i in ids if valid(ref[i]) and valid(x[i])]
  strict_pair=sorted(i for i in cp_pair if strict(ref[i]) and strict(x[i]))
  out[name]={'valid':sum(map(valid,x.values())),'strict_valid':sum(map(strict,x.values())),'invalid_reasons':dict(Counter(v['status'] for v in x.values())),'strict_filter_reasons':dict(Counter(v['strict_reason'] or 'accepted' for v in x.values())),'cp_pair':stats(cp_pair,ref,x),'common_cp':stats(common,ref,x),'strict_cp_pair':stats(strict_pair,ref,x),'common_strict_cp':stats(common_strict,ref,x),'class_pair_n':len(class_pair),'class50_disagree':sum(cls(x[i])!=cls(ref[i]) for i in class_pair),'sign_disagree':sum(cls(x[i],0)!=cls(ref[i],0) for i in class_pair),'bestmove_disagree':sum(x[i]['move']!=ref[i]['move'] for i in class_pair),'mate_reference_recovered_same_sign':sum(ref[i]['mate'] is not None and x[i]['mate'] is not None and cls(x[i])==cls(ref[i]) for i in class_pair)}
 return {'ref_valid':sum(map(valid,ref.values())),'ref_strict_valid':sum(map(strict,ref.values())),'ref_status':dict(Counter(v['status'] for v in ref.values())),'ref_strict_reasons':dict(Counter(v['strict_reason'] or 'accepted' for v in ref.values())),'ref_mates':sum(v['mate'] is not None for v in ref.values()),'phase_counts':dict(Counter(ph.values())),'strict_ref_by_phase':{p:sum(strict(ref[i]) for i in ids if ph[i]==p) for p in set(ph.values())},'common_cp_n':len(common),'common_strict_n':len(common_strict),'arms':out,'adaptive_minus_random':diff_ci(common_de,ref,arms['D'],arms['E']),'adaptive_minus_random_excluding_either_200k':diff_ci([i for i in common_de if d[i]<200000 and e[i]<200000],ref,arms['D'],arms['E'])}
def main(probe_source):
 import chess,chess.engine
 start=time.monotonic(); deadline=start+1000
 need(not Path('/dev/nvidia0').exists(),'CPU only')
 root=Path('/kaggle/input')
 def locate(name):
  p=list(root.rglob(name));need(len(p)==1,'attach exact '+name);return p[0].parent
 old=locate('CANDIDATE_REPORT.json');rel=locate('RELABEL_REPORT.json');pilot=locate('PILOT_REPORT.json')
 o=read(old/'CANDIDATE_REPORT.json');r=read(rel/'RELABEL_REPORT.json');c=read(rel/'CORRECTION_REPORT.json');p=read(pilot/'PILOT_REPORT.json')
 need(o['source_commit']==r['source_commit']==p['source_commit']==C,'commit mismatch')
 need(o['pack_sha256']==ORIGINAL and r['original_pack_manifest_sha256']==ORIGINAL and p['pack_manifest_sha256']==PILOT,'input identity')
 need(r['correction_report_sha256']==sha(rel/'CORRECTION_REPORT.json') and r['input_report_sha256']==sha(old/'CANDIDATE_REPORT.json'),'receipt mismatch')
 need(c['corrected_pack_manifest_sha256']==BASE and r['train_authorization'] is False and c['train_authorization'] is False,'correction mismatch')
 need({x['path']:x['manifest_sha256'] for x in r['packs']}==PACKS,'arm receipt mismatch')
 need(sha(old/'blackthink')==ENGINE==r['teacher_binary_sha256'],'classical binary differs')
 reserve=old/'sealed-reserve-lines.uci';need(sha(reserve)==o['reserve_sha256'],'reserve mismatch')
 sources=sorted({x.parent for x in root.rglob('SOURCE_MANIFEST.json') if sha(x)==SOURCE},key=str)
 src=None
 for x in sources:
  m=read(x/'SOURCE_MANIFEST.json')
  if m['ref']==C and all((x/f).is_file() and sha(x/f)==h for f,h in m['sha256'].items()):src=x;break
 need(src is not None,'source integrity mismatch')
 sys.path.insert(0,str(src/'tools'));import nnue_data as nd,nnue_pack as pk
 # Confirm exact original native binary using the original game archive's provenance.
 arc=old/'train-games.tar.gz';need(sha(arc)==o['archives']['train-games.tar.gz'],'game archive mismatch')
 with tarfile.open(arc,'r:gz') as t:
  native_prov=json.load(t.extractfile('train_games/native.json'));orig_cfg=json.load(t.extractfile('train_games/config.json'))
 need(native_prov['uci_engine_sha256']==ENGINE and sha(old/'bt_selfplay')==native_prov['native_sha256']==NATIVE,'native binary mismatch')
 need(orig_cfg['engine_sha256']==ENGINE and orig_cfg['source_commit']==C and orig_cfg['nodes']==4000 and orig_cfg['fast_nodes']==1000 and orig_cfg['random_plies']==10 and orig_cfg['sample_every']==3 and orig_cfg['hash_mb']==16 and orig_cfg['max_plies']==300 and orig_cfg.get('eval_file_sha256') is None,'original selfplay config mismatch')
 forbidden=set()
 def keys(b):return {pk.network_key(pk.pack_board(q,0,255,0)) for q in (b,b.mirror(),b.transform(chess.flip_horizontal),b.mirror().transform(chess.flip_horizontal))}
 def scan(path,h):
  need(sha(path/'manifest.json')==h,'candidate manifest mismatch')
  pk.verify_pack(path);m=read(path/'manifest.json')
  kk=set()
  for f in m['files']:
   data=(path/f['file']).read_bytes();kk.update(pk.network_key(data[i:i+32]) for i in range(0,len(data),32))
  return kk
 forbidden.update(scan(old/'pack-10k',ORIGINAL));forbidden.update(scan(pilot/'pack',PILOT))
 corrected=scan(rel/'pack-corrected-base',BASE);need(corrected.issubset(forbidden),'corrected membership changed')
 for name,h in PACKS.items():need(scan(rel/name,h)==corrected,'relabel membership changed')
 for line in reserve.read_text().splitlines():
  b=chess.Board();forbidden.update(keys(b))
  for move in line.split():b.push_uci(move);forbidden.update(keys(b))
 # Previous reserve rejection categories audited without looking at any individual reference position.
 prev_path=rel/'REFERENCE_ONLY'/'REFERENCE_ONLY_200000.jsonl';need(sha(prev_path)==r['measurements']['reference200k']['sha256'],'prior reference hash mismatch')
 prev=[json.loads(line) for line in prev_path.read_text().splitlines()]
 prior={'n':len(prev),'strict_reasons':dict(Counter(v['rejected'] or 'accepted' for v in prev)),'note':'previous reserve preselected noncheck positions; accepted subset conditions on deep move/score. 67/128 common-support count, if reported, is distinct from 200k-alone coverage.'}
 workers=min(4,len(os.sched_getaffinity(0)));need(workers>=1,'workers')
 with tempfile.TemporaryDirectory(prefix='BT-adaptive-ref-',dir='/kaggle/temp') as tmp:
  tmp=Path(tmp);engine=tmp/'blackthink';native=tmp/'bt_selfplay';probe=tmp/'node_probe'
  for name,target in [('blackthink',engine),('bt_selfplay',native)]:shutil.copyfile(old/name,target);target.chmod(0o700)
  cpp=tmp/'node_probe.cpp';cpp.write_text(probe_source);probe_source_hash=sha(cpp)
  core=['position','movegen','eval','search','see','tt','nnue','sha256','evaluator']
  subprocess.run(['g++','-std=c++20','-O3','-DNDEBUG','-pthread','-I',str(src/'src'),*[str(src/'src'/f'{x}.cpp') for x in core],str(cpp),'-o',str(probe)],check=True,timeout=100,capture_output=True)
  # Generate only fresh evaluation games, no export/pack; all files remain in disposable temp.
  def generate(target,seed):
   t0=time.monotonic()
   cmd=[sys.executable,str(src/'tools'/'nnue_datagen_native.py'),'--engine',str(engine),'--native',str(native),'--source-commit',C,'--out',str(target),'--games',str(GAMES),'--workers',str(workers),'--chunk','50','--seed',str(seed),'--nodes','4000','--fast-nodes','1000','--random-plies','10','--sample-every','3','--max-plies','300']
   subprocess.run(cmd,check=True,timeout=min(400,max(1,deadline-time.monotonic())),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   return time.monotonic()-t0
  # Regenerate prior V1 source games solely for disjointness. No prior 200k
  # reference outcomes read, no prior scores used. Exclude every sampled ply
  # from that deterministic source, a superset of the V1 selected corpus.
  prior_games=tmp/'v1-reconstructed-games';prior_s=generate(prior_games,PRIOR_SEED)
  prior_cfg=read(prior_games/'config.json')
  need(all(prior_cfg[k]==orig_cfg[k] for k in ('nodes','fast_nodes','hash_mb','random_plies','sample_every','max_plies','source_commit','engine_sha256')),'prior regeneration protocol mismatch')
  prior_keys=set();prior_count=0;prior_game_stats=Counter()
  for gi in range(GAMES):
   rec=nd.validate_game(read(nd.game_path(prior_games,gi)),prior_cfg)
   by_ply={x['ply'] for x in rec['samples']};b=chess.Board()
   for ply,move in enumerate(rec['moves']):
    if ply in by_ply:prior_keys.update(keys(b));prior_count+=1
    b.push_uci(move)
   prior_game_stats['games_validated']+=1
   st0=read(prior_games/'stats'/nd.game_path(prior_games,gi).name)
   for k in ('nodes_sampled','nodes_fast','searches_sampled','searches_fast'):prior_game_stats[('native_' if st0.get('nodes_are_real') else 'fallback_reported_')+k]+=st0.get(k,0)
   prior_game_stats['native_games' if st0.get('nodes_are_real') else 'fallback_games']+=1
  need(prior_count>=N,'prior regenerated samples insufficient')
  # Validate the V1 selection replay against its observed aggregate receipt
  # (1200 games: 1198 native, 2 fallback; 2 prior overlap exclusions).
  need(prior_game_stats['native_games']==1198 and prior_game_stats['fallback_games']==2,'V1 native/fallback receipt mismatch')
  rng1=random.Random(PRIOR_SEED+1);order1=list(range(GAMES));rng1.shuffle(order1);seen1=set();selected1=0;prior_excluded=Counter()
  for gi in order1:
   if selected1>=N:break
   rec=read(nd.game_path(prior_games,gi));opts=list(rec['samples']);rng1.shuffle(opts)
   for sample in opts:
    b=chess.Board()
    for mv in rec['moves'][:sample['ply']]:b.push_uci(mv)
    k=keys(b)
    if k&forbidden:prior_excluded['prior_network_symmetry']+=1;continue
    if k&seen1:prior_excluded['new_reference_symmetry']+=1;continue
    seen1.update(k);selected1+=1;break
  need(selected1==N and prior_excluded['prior_network_symmetry']==2 and seen1.issubset(prior_keys),'V1 sample reconstruction receipt mismatch')
  forbidden.update(prior_keys)
  games=tmp/'reference-games';gen_s=generate(games,SEED);cfg=read(games/'config.json')
  need(all(cfg[k]==orig_cfg[k] for k in ('nodes','fast_nodes','hash_mb','random_plies','sample_every','max_plies','source_commit','engine_sha256')),'fresh original protocol differs')
  rng=random.Random(SEED+1);order=list(range(GAMES));rng.shuffle(order)
  items={};a={};ph={};seen=set();excluded=Counter();gen_stats=Counter()
  def make_label(b,move,cp,mate,status):
   strict_reason=None
   if status!='valid':strict_reason=status
   elif b.is_check():strict_reason='check'
   elif b.is_capture(move) or move.promotion:strict_reason='tactical_bestmove'
   elif mate is not None:strict_reason='mate'
   elif abs(cp)>1000:strict_reason='large_score'
   return {'status':status,'cp':cp if status=='valid' else None,'mate':mate if status=='valid' else None,'move':move.uci() if move else None,'strict_reason':strict_reason}
  for gi in order:
   record=nd.validate_game(read(nd.game_path(games,gi)),cfg)
   gen_stats['games_validated']+=1
   s=read(games/'stats'/nd.game_path(games,gi).name)
   for k in ('nodes_sampled','nodes_fast','searches_sampled','searches_fast'):gen_stats[('native_' if s.get('nodes_are_real') else 'fallback_reported_')+k]+=s.get(k,0)
   gen_stats['native_games' if s.get('nodes_are_real') else 'fallback_games']+=1
   if len(items)>=N:continue
   opts=list(record['samples']);rng.shuffle(opts)
   for sample in opts:
    b=chess.Board()
    for move in record['moves'][:sample['ply']]:b.push_uci(move)
    need(b.fen()==sample['fen'] and nd.position_id(b)==sample['position_id'] and not b.is_game_over(),'fresh history mismatch')
    k=keys(b)
    if k&forbidden:excluded['prior_network_symmetry']+=1;continue
    if k&seen:excluded['new_reference_symmetry']+=1;continue
    seen.update(k);i=len(items);items[i]=b;ph[i]=nd.phase(b)
    move=b.parse_uci(sample['bestmove']);status='valid' if (sample['score_cp'] is not None) != (sample['mate'] is not None) else 'missing_original_score'
    a[i]=make_label(b,move,sample['score_cp'],sample['mate'],status);break
  need(len(items)==N and not any(keys(b)&prior_keys for b in items.values()),'fresh disjoint sample target not met')
  # Probe from full game histories; fresh Search for every position/budget, actual nodes returned.
  def batch(assign):
   t0=time.monotonic();need(t0<deadline,'budget')
   groups=[list(sorted(assign))[k::workers] for k in range(workers)]
   def worker(ids):
    if not ids:return {}
    inp=''.join(f"{i} {assign[i]} {' '.join(m.uci() for m in items[i].move_stack)}\n" for i in ids)
    pr=subprocess.run([str(probe)],input=inp,text=True,capture_output=True,check=True,timeout=min(240,max(1,deadline-time.monotonic())))
    out={}
    for line in pr.stdout.splitlines():
     i,n,depth,score,mv,pv,sec=line.split();i,n,depth,score,pv=map(int,(i,n,depth,score,pv));b=items[i]
     need(i in ids and i not in out and 0<n<=assign[i]+1000000,'unexpected node result')
     move=chess.Move.from_uci(mv);status='valid' if depth>0 and pv==1 and move in b.legal_moves else 'invalid_depth_pv_or_move'
     mate=(1 if score>0 else -1) if abs(score)>=31872 else None
     label=make_label(b,move,score if mate is None else None,mate,status);label.update(nodes=n,cap=assign[i],search_seconds=float(sec));out[i]=label
    need(set(out)==set(ids),'probe count mismatch');return out
   with cf.ThreadPoolExecutor(max_workers=workers) as pool:
    out={i:v for d in pool.map(worker,groups) for i,v in d.items()}
   return out,{'requests':len(out),'actual_nodes':sum(v['nodes'] for v in out.values()),'nominal_nodes':sum(assign.values()),'over_cap_count':sum(v['nodes']>v['cap'] for v in out.values()),'max_over_cap_nodes':max([0]+[v['nodes']-v['cap'] for v in out.values()]),'worker_s':sum(v['search_seconds'] for v in out.values()),'wall_s':time.monotonic()-t0}
  # Crosscheck direct Search against the exact archived UCI executable on first 8 unseen positions.
  smoke,sm= batch({i:10000 for i in range(8)})
  with chess.engine.SimpleEngine.popen_uci(str(engine),timeout=15) as en:
   en.configure({'Threads':1,'Hash':16})
   for i,x in smoke.items():
    b=items[i];play=en.play(b,chess.engine.Limit(nodes=10000),game=object(),info=chess.engine.INFO_ALL)
    sc=play.info.get('score');need(sc is not None and play.move and not play.info.get('lowerbound') and not play.info.get('upperbound'),'UCI smoke invalid')
    pov=sc.pov(b.turn);need(x['move']==play.move.uci() and (pov.score()==x['cp'] if x['mate'] is None else (pov.mate() is not None and (1 if pov.mate()>0 else -1)==x['mate'])),'direct-vs-original UCI search mismatch')
  scout,sc=batch({i:2500 for i in items})
  d,e=budget(a,scout,ph)
  # Freeze assignment digest before reference search; no individual positions/assignments exported.
  plan=random_plan(e)
  assignment_sha=hashlib.sha256(json.dumps([sorted(d.items()),plan]).encode()).hexdigest()
  def arm(caps):
   updates,cost=batch({i:n for i,n in caps.items() if n>2500})
   labels={**scout,**updates}
   return labels,{'actual_nodes':sc['actual_nodes']+cost['actual_nodes'],'nominal_nodes':sc['nominal_nodes']+cost['nominal_nodes'],'worker_s':sc['worker_s']+cost['worker_s'],'wall_s':sc['wall_s']+cost['wall_s'],'shared_scout':sc,'upgrade':cost}
  D,dc=arm(d);E,ec=actual_matched_random(plan,scout,sc,dc["actual_nodes"],batch)
  e_real={i:int(v["cap"]) for i,v in E.items()}
  B,bc=batch({i:10000 for i in items});C40,cc=batch({i:40000 for i in items})
  # 200k reference is evaluated after allocation/arms frozen; same teacher, not ground truth.
  ref,rc=batch({i:200000 for i in items})
  met=metrics(ref,{'A':a,'B':B,'C':C40,'D':D,'E':E},d,e_real,ph)
  result={'status':'ACTUAL_MATCHED_FRESH_REFERENCE_ONLY' if ec['matched_within_0_5_percent'] else 'DESCRIPTIVE_BUDGET_GATE_FAILED','source_commit':C,'source_manifest_sha256':SOURCE,'original_teacher_sha256':ENGINE,'native_teacher_sha256':sha(native),'probe_source_sha256':probe_source_hash,'probe_binary_sha256':sha(probe),'probe_uci_smoke':8,'original_pack':ORIGINAL,'corrected_base':BASE,'pilot_pack':PILOT,'verified_relabel_packs':PACKS,'reserve_sha256':sha(reserve),'new_seed':SEED,'prior_reconstruction':{'seed':PRIOR_SEED,'games':GAMES,'sampled_positions':prior_count,'reconstructed_v1_selected':selected1,'v1_reconstructed_exclusion_counts':dict(prior_excluded),'verified_aggregate_receipt':'1198 native, 2 fallback, 2 prior overlap exclusions','network_symmetry_keys':len(prior_keys),'generation_stats':dict(prior_game_stats),'wall_s':prior_s,'selected_overlap':sum(bool(keys(b)&prior_keys) for b in items.values()),'limitation':'Deterministic original generator reconstruction; V1 original position list was not exported. Exclusion covers all reconstructed sampled positions, a superset of reconstructed selected V1 sample. Aggregate V1 receipt matched; original individual ID hash absent and two fallback games are a reproducibility caveat. No original V1 reference labels queried.'},'generation_games':GAMES,'generation_wall_s':gen_s,'generation_stats':dict(gen_stats),'sample_one_per_game':N,'prior_overlap_zero_selected':True,'excluded_drawn_candidates':dict(excluded),'prior_reference_filter_diagnostics':prior,'fixed_assignment_digest':assignment_sha,'adaptive_caps':dict(Counter(d.values())),'random_precommitted_caps':dict(Counter(e.values())),'random_final_caps':dict(Counter(e_real.values())),'equal_actual_budget_gate':ec['matched_within_0_5_percent'],'equal_actual_budget_tolerance':0.005,'cost':{'A':{'nominal_label_nodes':N*4000,'actual_per_sample_nodes':None,'note':'Original native sampled-ply labels, unchanged TT/game context, actual native generation aggregate only; fallback counts are completed-iteration reports, not exact.'},'B':bc,'C':cc,'D':dc,'E':ec,'reference_200k':rc,'scout_reuse':'charged full scout to D and E; actual total nodes from SearchResult, includes aborted iteration'},'D_minus_E_actual_nodes':dc['actual_nodes']-ec['actual_nodes'],'D_minus_E_relative_cost':(dc['actual_nodes']-ec['actual_nodes'])/ec['actual_nodes'],'metrics':met,'elapsed_s':time.monotonic()-start,'train_authorization':False,'legacy_holdout_check':'not examined; no historical coverage claim','limitations':['Fresh evaluation corpus, one sampled position/game, no reference rows exported. No train/tune use.','A generated with same 4000/1000 native selfplay pipeline and warm game search state, while B-E/reference are fresh per-position Search; A comparisons include protocol difference.','Same teacher 200k approximates score stability, not truth/stronger engine/Elo. D/E 200k evaluations are same cap as reference; common subset below 200k separately reported.','Strict admission preferentially removes checks, captures, promotions, mate and large scores. Report full valid CP/class plus restricted metrics and coverage; ±50cp is not calibrated WDL.','Random plan is frozen before D search; phase-matched nominal tier order shuffled, additional preordered scout-only 10k reserve jobs; truncate last real request to remaining actual budget, retain scouts for unallocated. E receives only D total cost, not D labels. Realized tier mix may differ; no fake padding. Gate requires <=0.5% actual total mismatch.','Previous 128-reference diagnostics reflect previous selection, not this new corpus.']}
 output=Path('/kaggle/working/BT-ADAPTIVE-ACTUAL-MATCH.json');need(not output.exists(),'refusing overwrite');output.write_text(json.dumps(result,indent=2,sort_keys=True));print(json.dumps(result,indent=2,sort_keys=True),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]).read_text())
