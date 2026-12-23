#!/usr/bin/env python3
"""CPU-only matched original vs uniform40k candidates; no training authority."""
import collections as co,concurrent.futures as cf,hashlib,json,os,random,shutil,struct,subprocess,sys,tarfile,tempfile,time
from pathlib import Path
C='723c1744992f3df3c0a618033aadab7ba8546b12'
SOURCE='495ca7fac9427c15b4e44b779d6ef79635c1e402cf2813097b1b18d992e55855'
ENGINE='81a3447776aee0b1e0bba18cc981d71ff0cc5a92aec5f750544e85c08a975ded'
NATIVE='e7f44b16e293ec4d8854d9accbc9cfd3b9374a13786d9a6e70e971569730dcd2'
BASE='c7b48b0e8a8f3c603d077d14f2e8227ffbe39c9db2100fb251259d12a1a3ba1d'
EXPORT='92a5941900be9a36b1200d5e280429a0c84e3832176a321b452f2495f57fb0ef'
ORIGINAL='27d6e0f635a9ce100c30e725f95d55b25167223f8e4adc8d98e010ffaa19c79f'
PILOT='309a21fa3168efd10a637d0a9f589c2045312e13b46c2a2ca6d24e846413a56a'
ARMS={'pack-common10k':'f24a9d879337a6541189672911d1fe681747f9d83ceeb620b688642127061bbf','pack-random40k':'62cc1d94f8dd3cbc5660f614bdd00efcdfddef33961fdb890fa310be8f89daba','pack-adaptive40k':'23cd252827d24e1f0c7d7fe698aed45fce8b814a1874587aa02fda1431a4519d'}
SEED=2026122411;NTRAIN=40000;NVAL=4000;VAL_GAMES=1000;VAL_INDEX_OFFSET=1000000;MAX_PER_GAME=6
def need(ok,msg):
 if not ok:raise RuntimeError(msg)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_text())
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def rows(p,x):
 with p.open('w') as f:
  for v in x:f.write(json.dumps(v,sort_keys=True,separators=(',',':'))+'\n')
def select(pool,n,seed,eligible):
 """Seeded randomized round-robin by game, cap 6, phase/score accounting.
 No new teacher outcomes are available. Within game ranks are shuffled.
 """
 rng=random.Random(seed);g=co.defaultdict(list)
 def stratum(r):return (r.get('phase','unknown'),min(3,abs(r.get('score_cp',0))//250))
 target=co.Counter(stratum(r) for r in pool);actual=co.Counter()
 for r in pool:g[r['game_index']].append(r)
 order=sorted(g);rng.shuffle(order)
 for x in g.values():rng.shuffle(x)
 chosen=[]
 for _ in range(MAX_PER_GAME):
  for gi in order:
   while g[gi]:
    # Prioritize the most underrepresented phase/score stratum relative
    # to its source frequency, with deterministic shuffled tie-breaking.
    j=min(range(len(g[gi])),key=lambda j:actual[stratum(g[gi][j])]/target[stratum(g[gi][j])])
    r=g[gi].pop(j)
    if eligible(r):chosen.append(r);actual[stratum(r)]+=1;break
   if len(chosen)>=n:return chosen
 return chosen
def make_record(rec,cp):return rec[:24]+struct.pack('<h',cp)+rec[26:]
def main(probe_source):
 import chess,chess.engine
 start=time.monotonic();deadline=start+1900
 need(not Path('/dev/nvidia0').exists(),'CPU only')
 root=Path('/kaggle/input')
 def locate(name):
  p=list(root.rglob(name));need(len(p)==1,'attach exact '+name);return p[0].parent
 old=locate('CANDIDATE_REPORT.json');rel=locate('RELABEL_REPORT.json');pilot=locate('PILOT_REPORT.json')
 o=read(old/'CANDIDATE_REPORT.json');r=read(rel/'RELABEL_REPORT.json');c=read(rel/'CORRECTION_REPORT.json');p=read(pilot/'PILOT_REPORT.json')
 need(o['source_commit']==r['source_commit']==p['source_commit']==C,'source receipt mismatch')
 need(o['pack_sha256']==ORIGINAL and p['pack_manifest_sha256']==PILOT and c['corrected_pack_manifest_sha256']==BASE and c['corrected_export_manifest_sha256']==EXPORT and r['train_authorization'] is False,'candidate receipt mismatch')
 need(r['input_report_sha256']==sha(old/'CANDIDATE_REPORT.json') and r['correction_report_sha256']==sha(rel/'CORRECTION_REPORT.json') and {a['path']:a['manifest_sha256'] for a in r['packs']}==ARMS,'mismatched relabel receipt')
 need(sha(old/'blackthink')==ENGINE==r['teacher_binary_sha256'] and sha(old/'bt_selfplay')==NATIVE,'teacher binary mismatch')
 reserve=old/'sealed-reserve-lines.uci';need(sha(reserve)==o['reserve_sha256'],'reserve hash mismatch')
 sources=sorted({x.parent for x in root.rglob('SOURCE_MANIFEST.json') if sha(x)==SOURCE},key=str)
 src=None
 for x in sources:
  m=read(x/'SOURCE_MANIFEST.json')
  if m['ref']==C and all((x/f).is_file() and sha(x/f)==h for f,h in m['sha256'].items()):src=x;break
 need(src is not None,'source integrity mismatch')
 sys.path.insert(0,str(src/'tools'));import nnue_data as nd,nnue_pack as pk
 def keys(b):return {pk.network_key(pk.pack_board(q,0,255,0)) for q in (b,b.mirror(),b.transform(chess.flip_horizontal),b.mirror().transform(chess.flip_horizontal))}
 def scan(path,h):
  need(sha(path/'manifest.json')==h,'pack manifest differs');pk.verify_pack(path);kk=set()
  for f in read(path/'manifest.json')['files']:
   data=(path/f['file']).read_bytes();kk.update(pk.network_key(data[i:i+32]) for i in range(0,len(data),32))
  return kk
 original_keys=scan(old/'pack-10k',ORIGINAL);pilot_keys=scan(pilot/'pack',PILOT)
 base=rel/'pack-corrected-base';base_keys=scan(base,BASE);bm=read(base/'manifest.json')
 need(bm['rows']=={'train':197613,'validation':22489} and base_keys.issubset(original_keys),'corrected base receipt mismatch')
 for name,h in ARMS.items():need(scan(rel/name,h)==base_keys,'changed relabel membership')
 protected=set()
 for line in reserve.read_text().splitlines():
  b=chess.Board();protected.update(keys(b))
  for move in line.split():b.push_uci(move);protected.update(keys(b))
 arc=old/'train-games.tar.gz';need(sha(arc)==o['archives']['train-games.tar.gz'],'source game archive mismatch')
 with tarfile.open(arc,'r:gz') as t:
  native_prov=json.load(t.extractfile('train_games/native.json'));orig_cfg=json.load(t.extractfile('train_games/config.json'))
 need(native_prov['uci_engine_sha256']==ENGINE and native_prov['native_sha256']==NATIVE and orig_cfg['engine_sha256']==ENGINE and orig_cfg['source_commit']==C and orig_cfg['nodes']==4000 and orig_cfg['fast_nodes']==1000 and orig_cfg['random_plies']==10 and orig_cfg['sample_every']==3 and orig_cfg['hash_mb']==16 and orig_cfg['max_plies']==300,'original provenance mismatch')
 workers=min(4,len(os.sched_getaffinity(0)));need(workers>=1,'workers')
 out=Path('/kaggle/working/BT-UNIFORM-MATCHED');need(not out.exists(),'refusing overwrite');out.mkdir()
 write(out/'STATUS.json',{'status':'PREPARING_QUARANTINED','train_authorization':False,'historical_holdout':'PENDING'})
 with tempfile.TemporaryDirectory(prefix='BT-uniform-',dir='/kaggle/temp') as tmp:
  tmp=Path(tmp);engine=tmp/'blackthink';native=tmp/'bt_selfplay';probe=tmp/'node_probe'
  for name,target in [('blackthink',engine),('bt_selfplay',native)]:shutil.copyfile(old/name,target);target.chmod(0o700)
  cpp=tmp/'node_probe.cpp';cpp.write_text(probe_source)
  core=['position','movegen','eval','search','see','tt','nnue','sha256','evaluator']
  subprocess.run(['g++','-std=c++20','-O3','-DNDEBUG','-pthread','-I',str(src/'src'),*[str(src/'src'/f'{x}.cpp') for x in core],str(cpp),'-o',str(probe)],check=True,timeout=100,capture_output=True)
  def generate(path,n,seed):
   t=time.monotonic()
   cmd=[sys.executable,str(src/'tools'/'nnue_datagen_native.py'),'--engine',str(engine),'--native',str(native),'--source-commit',C,'--out',str(path),'--games',str(n),'--workers',str(workers),'--chunk','50','--seed',str(seed),'--nodes','4000','--fast-nodes','1000','--random-plies','10','--sample-every','3','--max-plies','300']
   subprocess.run(cmd,check=True,timeout=min(450,max(1,deadline-time.monotonic())),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   cfg=read(path/'config.json')
   need(all(cfg[k]==orig_cfg[k] for k in ('nodes','fast_nodes','hash_mb','random_plies','sample_every','max_plies','source_commit','engine_sha256')),'generation protocol changed')
   return cfg,time.monotonic()-t
  # Reconstruct both reference source populations, exclude ALL sample-position
  # symmetry keys, never use their outcomes or export their games/positions.
  prior=[]
  for seed in (2026122391,2026122397):
   path=tmp/f'prior-{seed}';cfg,wall=generate(path,1200,seed);before=len(protected);counts=co.Counter();prior_population=set()
   for gi in range(1200):
    need(time.monotonic()<deadline,'prior reconstruction time budget')
    rec=nd.validate_game(read(nd.game_path(path,gi)),cfg);sampled={x['ply'] for x in rec['samples']};b=chess.Board()
    stats=read(path/'stats'/nd.game_path(path,gi).name);counts['native_games' if stats.get('nodes_are_real') else 'fallback_games']+=1
    for k in ('nodes_sampled','nodes_fast','searches_sampled','searches_fast'):counts[('native_' if stats.get('nodes_are_real') else 'fallback_reported_')+k]+=stats.get(k,0)
    for ply,m in enumerate(rec['moves']):
     if ply in sampled:prior_population.update(keys(b));counts['sampled_positions']+=1
     b.push_uci(m)
   need(counts['native_games']==1198 and counts['fallback_games']==2,'prior native/fallback receipt mismatch')
   if seed==2026122391:need(counts['sampled_positions']==44630 and len(prior_population)==177692,'V1 source population receipt mismatch')
   else:
    expected={'native_nodes_fast':85800751,'native_nodes_sampled':173360433,'native_searches_fast':86519,'native_searches_sampled':43846}
    need(all(counts[k]==v for k,v in expected.items()),'V2 native true-node receipt mismatch')
   # Reconstruct the prior selection with original RNG and membership rule;
   # only moves/keys are inspected, never old reference search outcomes.
   old_rng=random.Random(seed+1);old_order=list(range(1200));old_rng.shuffle(old_order);old_seen=set();old_n=0;old_ex=co.Counter()
   for gi in old_order:
    if old_n>=1024:break
    rec=read(nd.game_path(path,gi));opts=list(rec['samples']);old_rng.shuffle(opts)
    for xx in opts:
     b=chess.Board()
     for mv in rec['moves'][:xx['ply']]:b.push_uci(mv)
     k=keys(b)
     if any(k&x for x in (protected,original_keys,pilot_keys)):old_ex['prior_network_symmetry']+=1;continue
     if k&old_seen:old_ex['new_reference_symmetry']+=1;continue
     old_seen.update(k);old_n+=1;break
   need(old_n==1024 and old_ex['prior_network_symmetry']==(2 if seed==2026122391 else 5) and old_seen.issubset(prior_population),'prior selection aggregate mismatch')
   protected.update(prior_population)
   prior.append({'seed':seed,'games':1200,'counts':dict(counts),'population_keys':len(prior_population),'reconstructed_selected':old_n,'selection_exclusions':dict(old_ex),'new_protected_keys':len(protected)-before,'wall_s':wall,'aggregate_receipt':'verified V1 387038594 / V2 387054095; membership digest not available'})
   shutil.rmtree(path)
  # Rebuild exact corrected export membership and original labels; never
  # use base validation rows as training or new development validation.
  pool=[];seen=set();replayed=co.Counter();exclude=co.Counter()
  with tarfile.open(rel/'corrected-export.tar.gz','r:gz') as t:
   raw=t.extractfile('corrected-export/manifest.json').read();need(digest(raw)==EXPORT and bm['source_manifest_sha256']==EXPORT,'corrected export manifest mismatch');em=json.loads(raw)
   for f in sorted(em['files'],key=lambda x:0 if x['file'].startswith('validation-') else 1):
    need(time.monotonic()<deadline,'source replay time budget')
    name=f['file'];split=name.split('-')[0];data=t.extractfile('corrected-export/'+name).read();need(digest(data)==f['sha256'],'source export shard hash mismatch')
    shard=Path(name).stem+'.btd';packed=(base/shard).read_bytes();pos=0
    for line in data.splitlines():
     row=json.loads(line);b=chess.Board(row['fen']);need(b.is_valid() and nd.position_id(b)==row['position_id'],'source position ID mismatch')
     rec=pk.pack_board(b,row['score_cp'],pk.wdl_of(row['result_stm']),row['game_index']);k=pk.network_key(rec)
     if k in seen:continue
     seen.add(k);need(packed[pos:pos+32]==rec,'source export/base byte mismatch');off=pos;pos+=32;replayed[split]+=1
     if split!='train':continue
     row.update(rec=rec,key=k,shard=shard,offset=off)
     pool.append(row)
    need(pos==len(packed),'source packed row count mismatch')
  need(dict(replayed)==bm['rows'],'base replay incomplete')
  chosen_keys=set()
  def choose_train(row):
   k=keys(chess.Board(row['fen']))
   if k&protected:exclude['train_prior_reference_symmetry']+=1;return False
   if k&chosen_keys:exclude['train_new_symmetry_duplicate']+=1;return False
   chosen_keys.update(k);return True
  selected=select(pool,NTRAIN,SEED+1,choose_train);need(len(selected)==NTRAIN,'insufficient predeclared train candidates')
  # Validate original source histories only for selected games; archive hash fixed.
  chosen_games={x['game_index'] for x in selected};gamecache={}
  # Sequential gzip stream avoids seeking/decompressing the entire archive
  # for every game. Only selected game records loaded.
  with tarfile.open(arc,'r|gz') as t:
   for member in t:
    need(time.monotonic()<deadline,'source game replay time budget')
    if not member.isfile() or not member.name.startswith('train_games/games/') or not member.name.endswith('.json'):continue
    stem=Path(member.name).stem
    if not stem.isdigit():continue
    gi=int(stem)
    if gi not in chosen_games:continue
    data=t.extractfile(member).read()
    need(digest(data)==em['games'][gi]['sha256'],'source game hash mismatch')
    rr=nd.validate_game(json.loads(data),orig_cfg);gamecache[gi]=rr
  need(set(gamecache)==chosen_games,'missing selected source game')
  for x in selected:
   moves=gamecache[x['game_index']]['moves'][:x['ply']];b=chess.Board()
   for m in moves:b.push_uci(m)
   need(b.fen()==x['fen'] and nd.position_id(b)==x['position_id'] and not b.is_check(),'train history mismatch')
   x['board']=b
  del pool,gamecache
  # Fresh 200k validation cohort, separate game seed and disjoint from all
  # accessible old packs/reserves/reference reconstructions and train keys.
  vg=tmp/'val-games';vcfg,vwall=generate(vg,VAL_GAMES,SEED+2);vp=[];vraw={}
  for gi in range(VAL_GAMES):
   need(time.monotonic()<deadline,'validation generation replay time budget')
   path=nd.game_path(vg,gi);record=nd.validate_game(read(path),vcfg);vraw[gi]=record
   for x in record['samples']:
    b=chess.Board(x['fen']);move=b.parse_uci(x['bestmove'])
    if b.is_check() or b.is_capture(move) or move.promotion or x['mate'] is not None or x['score_cp'] is None or abs(x['score_cp'])>1000:continue
    vp.append({**x,'game_index':gi+VAL_INDEX_OFFSET,'source_game_index':gi,'phase':nd.phase(b),'result_stm':nd.result_stm(record['result'],b.turn)})
  valkeys=set()
  def choose_val(x):
   k=keys(chess.Board(x['fen']))
   if any(k&x for x in (protected,original_keys,pilot_keys,chosen_keys,valkeys)):exclude['val_known_or_new_symmetry']+=1;return False
   valkeys.update(k);return True
  vsel=select(vp,NVAL,SEED+3,choose_val);need(len(vsel)==NVAL,'insufficient independent validation candidates')
  for x in vsel:
   gi=x['source_game_index'];b=chess.Board()
   for m in vraw[gi]['moves'][:x['ply']]:b.push_uci(m)
   need(b.fen()==x['fen'] and nd.position_id(b)==x['position_id'],'validation history mismatch');x['board']=b
   x['rec']=pk.pack_board(b,x['score_cp'],pk.wdl_of(x['result_stm']),x['game_index']);x['key']=pk.network_key(x['rec'])
  del vp
  selected.sort(key=lambda x:(x['shard'],x['offset']));vsel.sort(key=lambda x:(x['game_index'],x['ply']))
  membership=[{'split':split,'position_id':x['position_id'],'game_index':x['game_index'],'ply':x['ply'],'network_key_sha256':digest(x['key']),'phase':x['phase']} for split,ls in [('train',selected),('validation',vsel)] for x in ls]
  rows(out/'PREDECLARED_CANDIDATES.jsonl',membership)
  def batch(items,cap):
   t0=time.monotonic();groups=[list(range(len(items)))[k::workers] for k in range(workers)]
   def worker(ids):
    idset=set(ids)
    inp=''.join(f"{i} {cap} {' '.join(m.uci() for m in items[i]['board'].move_stack)}\n" for i in ids)
    pr=subprocess.run([str(probe)],input=inp,text=True,capture_output=True,check=True,timeout=min(1000,max(1,deadline-time.monotonic())))
    labels={}
    for line in pr.stdout.splitlines():
     i,n,d,score,mv,pv,sec=line.split();i,n,d,score,pv=map(int,(i,n,d,score,pv));b=items[i]['board']
     need(i in idset and i not in labels and 0<n<=cap+1000000,'probe node result mismatch')
     move=chess.Move.from_uci(mv);reason=None
     if d<1 or pv!=1 or move not in b.legal_moves:reason='invalid_depth_or_move'
     elif b.is_check():reason='check'
     elif b.is_capture(move) or move.promotion:reason='tactical_bestmove'
     elif abs(score)>=31872:reason='mate'
     elif abs(score)>1000:reason='large_score'
     labels[i]={'reason':reason,'cp':score if reason is None else None,'actual_nodes':n,'depth':d,'seconds':float(sec),'move':mv}
    need(set(labels)==set(ids),'probe incomplete');return labels
   with cf.ThreadPoolExecutor(max_workers=workers) as pool:
    labels={i:v for x in pool.map(worker,groups) for i,v in x.items()}
   cost={'requests':len(labels),'actual_nodes':sum(x['actual_nodes'] for x in labels.values()),'nominal_nodes':cap*len(labels),'wall_s':time.monotonic()-t0,'worker_s':sum(x['seconds'] for x in labels.values()),'overcap':sum(x['actual_nodes']>cap for x in labels.values()),'status_counts':dict(co.Counter(x['reason'] or 'accepted' for x in labels.values()))}
   return labels,cost
  # Compare direct probe with exact archived UCI on 8 public technical fixtures
  # selected from current candidates, never old reference positions.
  smoke,sm= batch(selected[:8],10000)
  with chess.engine.SimpleEngine.popen_uci(str(engine),timeout=15) as en:
   en.configure({'Threads':1,'Hash':16})
   for i,x in smoke.items():
    b=selected[i]['board'];play=en.play(b,chess.engine.Limit(nodes=10000),game=object(),info=chess.engine.INFO_ALL)
    need(play.move and play.move.uci()==x['move'],'probe vs archived UCI bestmove mismatch')
    if x['cp'] is not None:need(play.info['score'].pov(b.turn).score()==x['cp'] and not play.info.get('lowerbound') and not play.info.get('upperbound'),'probe vs archived UCI score mismatch')
  tr,tc=batch(selected,40000);write(out/'TRAIN_LABEL_COST.json',tc)
  rows(out/'TRAIN_LABEL_RESULTS.jsonl',({'position_id':selected[i]['position_id'],'game_index':selected[i]['game_index'],'ply':selected[i]['ply'],**v} for i,v in sorted(tr.items())))
  vl,vc=batch(vsel,200000);write(out/'VALIDATION_LABEL_COST.json',vc)
  rows(out/'VALIDATION_LABEL_RESULTS.jsonl',({'position_id':vsel[i]['position_id'],'game_index':vsel[i]['game_index'],'ply':vsel[i]['ply'],**v} for i,v in sorted(vl.items())))
  A=out/'pack-original';B=out/'pack-uniform40k';A.mkdir();B.mkdir();ledger=[];excluded=[];va=[];kept=co.defaultdict(list)
  for split,items,labels,cap in [('train',selected,tr,40000),('validation',vsel,vl,200000)]:
   for i,row in enumerate(items):
    lab=labels[i];h=digest(row['key'])
    if lab['reason'] is not None:
     excluded.append({'split':split,'network_key_sha256':h,'position_id':row['position_id'],'game_index':row['game_index'],'reason':lab['reason'],'actual_nodes':lab['actual_nodes']});continue
    ar=row['rec'] if split=='train' else make_record(row['rec'],lab['cp']);br=make_record(row['rec'],lab['cp'])
    name=row['shard'] if split=='train' else f"validation-{row['game_index']%4:04d}.btd"
    kept[(split,name)].append((ar,br))
    led={'network_key_sha256':h,'position_id':row['position_id'],'game_index':row['game_index'],'ply':row['ply'],'source_split':split,'teacher_binary_sha256':ENGINE,'node_cap':cap,'actual_nodes':lab['actual_nodes'],'depth':lab['depth'],'score_cp':lab['cp'],'status':'accepted_exact_cp','bound':'exact','mate':None,'bestmove_legal':True,'bestmove_quiet':True,'in_check':False,'history_replayed':True,'repetition_preserved':True,'bestmove':lab['move'],'phase':row['phase']}
    ledger.append(led)
    if split=='validation':
     gi=row['source_game_index'];gp=nd.game_path(vg,gi)
     va.append({'position_id':row['position_id'],'game_index':row['game_index'],'source_game_index':gi,'ply':row['ply'],'fen':row['fen'],'score_cp':lab['cp'],'result_stm':row['result_stm'],'network_key_sha256':h,'source_game_sha256':sha(gp),'bestmove':lab['move'],'history_uci':[m.uci() for m in row['board'].move_stack]})
  rows(out/'MATCHED_LABEL_LEDGER.jsonl',ledger);rows(out/'EXCLUDED_LABELS.jsonl',excluded);rows(out/'VALIDATION_SOURCE.jsonl',va)
  gids=sorted({v['source_game_index'] for v in va})
  with tarfile.open(out/'VALIDATION_GAMES.tar.gz','w:gz') as t:
   t.add(vg/'config.json',arcname='validation-games/config.json');t.add(vg/'native.json',arcname='validation-games/native.json')
   for gi in gids:t.add(nd.game_path(vg,gi),arcname=f'validation-games/games/{gi:09d}.json')
  vm={'schema':'BT-INDEPENDENT-VALIDATION-SOURCE-1','train_authorization':False,'source_commit':C,'teacher_binary_sha256':ENGINE,'native_teacher_sha256':NATIVE,'seed':SEED+2,'game_index_offset':VAL_INDEX_OFFSET,'generation_games':VAL_GAMES,'retained_games':len(gids),'rows':len(va),'label_depth':200000,'source_rows_sha256':sha(out/'VALIDATION_SOURCE.jsonl'),'source_games_sha256':sha(out/'VALIDATION_GAMES.tar.gz'),'prior_reference_reconstruction':prior,'known_reference_overlap':0,'historical_holdout':'PENDING'}
  write(out/'VALIDATION_SOURCE_MANIFEST.json',vm)
  combined={'schema':'BT-MATCHED-QUARANTINED-SOURCE-1','train_authorization':False,'base_pack_manifest_sha256':BASE,'base_export_manifest_sha256':EXPORT,'validation_source_manifest_sha256':sha(out/'VALIDATION_SOURCE_MANIFEST.json'),'ledger_sha256':sha(out/'MATCHED_LABEL_LEDGER.jsonl'),'selection_sha256':sha(out/'PREDECLARED_CANDIDATES.jsonl'),'excluded_sha256':sha(out/'EXCLUDED_LABELS.jsonl'),'source_commit':C,'teacher_binary_sha256':ENGINE}
  write(out/'MATCHED_SOURCE_MANIFEST.json',combined)
  counts=co.Counter()
  for idx,path in enumerate((A,B)):
   files=[];side_black=0
   for (split,name),rr in sorted(kept.items()):
    data=b''.join(x[idx] for x in rr);(path/name).write_bytes(data)
    side_black+=sum(data[i+27] for i in range(0,len(data),32))
    files.append({'file':name,'split':split,'rows':len(rr),'source_rows':len(rr),'sha256':sha(path/name)})
    if idx==0:counts[split]+=len(rr)
   manifest={'schema':1,'format':'BTDATA1','record_bytes':32,'label_source':'original_train_deep_validation' if idx==0 else 'uniform40k_train_deep_validation','source_manifest_sha256':sha(out/'MATCHED_SOURCE_MANIFEST.json'),'teacher_manifest_sha256':sha(out/'MATCHED_LABEL_LEDGER.jsonl'),'packer_sha256':sha(Path(__file__)),'files':files,'dropped':{'teacher_mate':0,'network_duplicate':0},'dedup':'network','rows':dict(counts),'stm_black_fraction':side_black/sum(counts.values()),'train_authorization':False}
   write(path/'manifest.json',manifest);need(pk.verify_pack(path)['rows']==dict(counts),'pack verify mismatch')
  for key,rr in kept.items():
   for ar,br in rr:need(ar==br if key[0]=='validation' else ar[:24]==br[:24] and ar[26:]==br[26:],'pair mutation')
  report={'status':'TECHNICAL_CANDIDATES_QUARANTINED','train_authorization':False,'historical_holdout':'PENDING','source_commit':C,'source_manifest_sha256':SOURCE,'base_manifest_sha256':BASE,'base_export_manifest_sha256':EXPORT,'teacher_binary_sha256':ENGINE,'native_teacher_sha256':NATIVE,'probe_source_sha256':sha(cpp),'probe_binary_sha256':sha(probe),'probe_uci_smoke':8,'prior_reference_reconstruction':prior,'new_validation_seed':SEED+2,'new_validation_gen_wall_s':vwall,'selection_seed':SEED,'candidate_counts':{'train':NTRAIN,'validation':NVAL},'row_counts':dict(counts),'selected_phase_counts':{k:dict(co.Counter(x['phase'] for x in ls)) for k,ls in [('train',selected),('validation',vsel)]},'accepted_phase_counts':{k:dict(co.Counter(x['phase'] for x in ledger if x['source_split']==k)) for k in ('train','validation')},'min_rows_met':counts['train']>=32768 and counts['validation']>=2048,'preselection_exclusions':dict(exclude),'train_label_cost':tc,'validation_label_cost':vc,'train_label_results_sha256':sha(out/'TRAIN_LABEL_RESULTS.jsonl'),'validation_label_results_sha256':sha(out/'VALIDATION_LABEL_RESULTS.jsonl'),'matched_ledger_sha256':sha(out/'MATCHED_LABEL_LEDGER.jsonl'),'exclusion_sha256':sha(out/'EXCLUDED_LABELS.jsonl'),'matched_source_manifest_sha256':sha(out/'MATCHED_SOURCE_MANIFEST.json'),'validation_source_manifest_sha256':sha(out/'VALIDATION_SOURCE_MANIFEST.json'),'pack_A_sha256':sha(A/'manifest.json'),'pack_B_sha256':sha(B/'manifest.json'),'known_overlap_selected':0,'elapsed_s':time.monotonic()-start,'limitations':['Historical inventory absent; not training approved.','Prior V1/V2 source population and selection reconstructed deterministically solely for exclusion, aggregate receipts matched; original individual membership fingerprint unavailable, fallback reproducibility caveat.','Original vs uniform labels use same classical teacher but original used warm game TT. Not an Elo or true label correctness claim.','Quarantined private validation provenance is not training nor old reference data.']}
  write(out/'STATUS.json',report);print(json.dumps(report,indent=2,sort_keys=True),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]).read_text())
