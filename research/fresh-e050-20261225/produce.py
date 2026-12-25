"""E050 entirely new games, no historical training data. Matched independent 2500/20000-node labels.
New pilot expressly authorized #8073358449; actual data/test contract required before optimizer steps.
"""
from pathlib import Path
import collections,json,hashlib,numpy as np,chess,sys,csv,subprocess,concurrent.futures,random,time,os,tarfile
P=Path(__file__).resolve().parent;B=P.parents[1];S=B/'gen17-night'
sys.path.insert(0,str(B/'bt-feature-audit/h512-ab-match'));from opening_keys import digest
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
def js(r):return json.dumps(r,sort_keys=True,separators=(',',':'))+'\n'
def atomic(p,s):t=p.with_suffix(p.suffix+'.tmp');t.write_text(s);os.replace(t,p)
def seq(rs):h=hashlib.sha256();[h.update(js(x).encode())for x in rs];return h.hexdigest()
net=B/'gen17-recovery/gen13-c0.bnn';selfplay=S/'selfplay_equalgame_scout_realized_noteacher';teacher=S/'deep_teacher_history'
pins={net:'134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96',selfplay:'d86341dc967c8f95a1456eff9b616e7911c482f93ba4f85925d90c6354404920',selfplay.with_suffix('.cpp'):'ccc4a5ccbd82bc8aba98d6682d668bf9d6546b59d514fa1b0e9a3d0054403517',teacher:'4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c',teacher.with_suffix('.cpp'):'13a05a8a66de699523c39cc671a3bfe3d2a92819ea3cf65ef5c31fcf9105410e',S/'realized-parity-receipt.json':'6168316e945afa34dfc98b0c00e79de849d3b814abf1b146557b387f02c44000'}
for p,h in pins.items():assert sha(p)==h
panel=json.load((P/'OPENINGS-PLAN.json').open());test=set()
for arm in ('node-screen','time-confirm'):
 f=P/f'{arm}-openings.jsonl';assert sha(f)==panel['opening_sha256'][arm]
 for line in f.open():test.update(json.loads(line)['suffix_keys'])
assert len(test)==1152
known=panel['known_lists'];arr=[]
for f,h in known.items():p=B/f;assert sha(p)==h;arr.append(np.fromfile(p,'<u8'))
union=np.unique(np.concatenate(arr));assert len(union)==panel['known_digest_union_keys']
# Available earlier data membership, prior technical and exact prior panels/path keys (as digests, no labels reused).
prior=set()
for f,h in panel['prior_source_hashes'].items():
 p=B/f;assert sha(p)==h
 if p.suffix=='.jsonl':
  for l in p.open():
   q=json.loads(l)
   if 'network_symmetry_sha256'in q:prior.add(q['network_symmetry_sha256'])
   if 'suffix_keys'in q:prior.update(q['suffix_keys'])
 elif p.suffix=='.tsv':
  for l in p.open():
   try:prior.add(digest(chess.Board(l.split('\t')[0])))
   except ValueError:pass
 elif p.suffix=='.pgn':
  import chess.pgn
  with p.open()as f:
   while True:
    pg=chess.pgn.read_game(f)
    if pg is None:break
    assert not pg.errors;b=pg.board();prior.add(digest(b))
    for m in pg.mainline_moves():assert b.is_legal(m);b.push(m);prior.add(digest(b))
assert len(prior)==panel['local_prior_keys']
def excluded(k):
 v=np.uint64(int.from_bytes(bytes.fromhex(k)[:8],'little'));i=np.searchsorted(union,v)
 return k in prior or k in test or (i<len(union)and union[i]==v)
book=['e4 e5 Nf3 Nc6 Bb5 a6','e4 e5 Nf3 Nc6 Bc4 Nf6','e4 c5 Nf3 d6 d4 cxd4','e4 c6 d4 d5 Nc3 dxe4','e4 e6 d4 d5 Nc3 Nf6','d4 d5 c4 e6 Nc3 Nf6','d4 Nf6 c4 g6 Nc3 Bg7','d4 Nf6 c4 e6 Nc3 Bb4','c4 e5 Nc3 Nf6 g3 d5','Nf3 d5 g3 c5 Bg2 Nc6','d4 d5 Nf3 Nf6 e3 e6','c4 c5 Nf3 Nf6 Nc3 Nc6']
seed0=2600150000;attempts=3600;workers=6
# Unique new namespace; predeclared cap. No labels chosen using scores. Control and teacher search both use full actual history.
contract=dict(status='FRESH_RESEARCH_CONTRACT_V1',owner_authorization='#8073358449',run_id='DOT-E050-FRESH-20261225T1824Z',scope='independent newly generated games only; not E045, normbig, old V10-gated data, or substitute source. Available digest exclusions and fresh test panel. Unknown historical overlaps explicitly unverified; no official rating/Champion/production claim.',seed0=seed0,attempted_games=attempts,workers=workers,game_nodes=2500,scout_nodes=20000,teacher_nodes=[2500,20000],label_profile='fresh Search(16) Gen13 PawnHist1 ContHist1 CaptHist1 BadCaptOrder2 IIR1 TTEval2 Razor1 LmrAdapt1 LmrHist1 HistPrune1 FutLmr1 Singular1 for both arms',split='sha256(FRESH-E050-SPLIT:game_id)[0]<52 devval; otherwise train, no crossing',max_per_game=4,min_ply_separation=12,goal_rows={'train':3072,'validation':512},minimum_rows={'train':2048,'validation':256},phases='piece-count<=12 endgame <=24 middlegame else opening; phase/STM balance target, actual reported',wdl=255,wdl_lambda=0,cp_clip=1000,known_exclusion_union_count=len(union),known_exclusion_union_sha256=hashlib.sha256(union.astype('<u8').tobytes()).hexdigest(),local_prior_keys=len(prior),test_suffix_keys=1152,pre_registered_test_plan_sha256=sha(P/'OPENINGS-PLAN.json'),raw_source_hashes={str(p.relative_to(B)):h for p,h in pins.items()},unknown_historical_overlap=panel['missing'],global_historical_clearance=False,production_gate_approved=False,champion_approved=False)
atomic(P/'FRESH-CONTRACT.json',js(contract))
jobs=[];seen_open=set()
for index in range(seed0,seed0+attempts):
 rng=random.Random(index);fam=book[(index-seed0)%len(book)]
 for retry in range(500):
  b=chess.Board();moves=[]
  for san in fam.split():m=b.parse_san(san);b.push(m);moves.append(m.uci())
  for _ in range(12-len(moves)):
   choices=sorted(b.legal_moves,key=lambda m:m.uci());good=[m for m in choices if not b.is_capture(m) and not b.gives_check(m) and b.piece_type_at(m.from_square)in(chess.PAWN,chess.KNIGHT,chess.BISHOP)]
   if not choices:break
   m=rng.choice(good or choices);b.push(m);moves.append(m.uci())
  if len(moves)!=12 or b.is_game_over()or b.is_check():continue
  k=digest(b)
  if excluded(k)or k in seen_open:continue
  seen_open.add(k);jobs.append(dict(index=index,opening=moves,opening_key=k));break
 else:raise RuntimeError('unable to freeze new opening')
assert len(jobs)==attempts
atomic(P/'JOBS.jsonl',''.join(js(j)for j in jobs))
game_cmd=[str(selfplay),'--eval-file',str(net),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5']
def games_worker(i):
 d=P/f'gworker{i}';d.mkdir();subset=jobs[i::workers];inp=d/'INPUT.txt';atomic(inp,''.join(str(j['index'])+' '+' '.join(j['opening'])+'\n'for j in subset));t=time.monotonic()
 with inp.open('rb') as f,(d/'RAW.jsonl').open('wb')as o,(d/'STDERR.log').open('wb')as e:r=subprocess.run(game_cmd,stdin=f,stdout=o,stderr=e)
 assert r.returncode==0
 raw=list(map(json.loads,(d/'RAW.jsonl').open()));assert len(raw)==len(subset)and [q['index']for q in raw]==[q['index']for q in subset]
 receipt=dict(worker=i,rows=len(subset),cmd=game_cmd,producer_sha256=sha(selfplay),source_sha256=sha(selfplay.with_suffix('.cpp')),network_sha256=sha(net),input_sha256=sha(inp),raw_sha256=sha(d/'RAW.jsonl'),exit=r.returncode,wall_s=time.monotonic()-t)
 atomic(d/'RECEIPT.json',js(receipt));print('selfplay worker',i,len(raw),receipt['wall_s'],flush=True);return receipt,raw
t0=time.monotonic()
with concurrent.futures.ThreadPoolExecutor(max_workers=workers)as x:ret=list(x.map(games_worker,range(workers)))
raw=sorted([q for rec,rs in ret for q in rs],key=lambda q:q['index']);assert [q['index']for q in raw]==list(range(seed0,seed0+attempts))
counts=collections.Counter();results={};pool=collections.defaultdict(list);game_nodes=0;scout_nodes=0
for j,q in zip(jobs,raw):
 assert j['index']==q['index'] and q['moves'][:12]==j['opening'] and not q['samples'] and q['stats']['nodes_sampled']==q['stats']['searches_sampled']==0 and q['stats']['nodes_are_real']
 game_nodes+=q['stats']['nodes_fast'];scout_nodes+=q['stats']['nodes_scout'];assert q['stats']['nodes_fast']<=2500*q['stats']['searches_fast']
 b=chess.Board();positions=[];test_hit=False
 for ply,u in enumerate(q['moves']):
  m=chess.Move.from_uci(u);assert b.is_legal(m);b.push(m)
  if ply+1>=10 and digest(b)in test:test_hit=True
  if ply+1>=16 and ply+1<len(q['moves']) and (ply+1-16)%3==0:
   if not b.is_check() and not b.is_game_over() and not b.is_repetition(3):
    key=digest(b)
    if not excluded(key):
     phase='endgame'if len(b.piece_map())<=12 else ('middlegame'if len(b.piece_map())<=24 else 'opening')
     positions.append(dict(game_id=f'FRESH-E050-{q["index"]}',index=q['index'],ply=ply+1,true_fen=b.fen(en_passant='fen'),history_moves=q['moves'][:ply+1],canonical_sha256=key,phase=phase,stm='white'if b.turn else 'black'))
    else:counts['known_candidate_excluded']+=1
 if q['over']=='opening_rejected':
  assert not q['stats']['scout_accepted'] and q['stats']['nodes_fast']==0;counts['opening_rejected']+=1;continue
 assert q['stats']['scout_accepted']and q['stats']['nodes_scout']==20000 and abs(q['stats']['scout_cp'])<=100
 result=b.result(claim_draw=False)
 if result=='*'and(b.is_repetition(3)or b.is_fifty_moves()):result='1/2-1/2'
 assert (result=='*')==(q['over']=='ply-limit')and q['over']not in ('threefold-next','50claim')
 if result=='*':counts['censored_games']+=1;continue
 if test_hit:counts['test_overlap_whole_game_excluded']+=1;continue
 counts['complete_legal_games']+=1
 gid=f'FRESH-E050-{q["index"]}';split='validation'if hashlib.sha256(f'FRESH-E050-SPLIT:{gid}'.encode()).digest()[0]<52 else 'train'
 rec=dict(game_id=gid,index=q['index'],moves=q['moves'],result=result,termination=q['over'],original_game_raw_sha256=hashlib.sha256(js(q).encode()).hexdigest(),split=split)
 results[gid]=rec
 for r in positions:
  r['split']=split;r['game_sha256']=hashlib.sha256(js(rec).encode()).hexdigest();r['selection_priority']=hashlib.sha256(('E050-ROW:'+gid+':'+r['canonical_sha256']).encode()).hexdigest()
  pool[split,r['phase'],r['stm']].append(r)
atomic(P/'COMPLETE-GAMES.jsonl',''.join(js(g)for g in results.values()))
chosen=[];used_keys=set();game_ply=collections.defaultdict(list);phase=collections.Counter();goals={'train':3072,'validation':512}
for sp,goal in goals.items():
 weights={(ph,c):(.25 if ph=='middlegame'else .125)for ph in ('opening','middlegame','endgame')for c in ('white','black')}
 queues={st:iter(sorted(pool[sp,*st],key=lambda q:q['selection_priority']))for st in weights};picked=0
 while queues and picked<goal:
  st=max(queues,key=lambda k:weights[k]*(picked+1)-phase[sp,*k])
  try:q=next(queues[st])
  except StopIteration:del queues[st];continue
  if q['canonical_sha256']in used_keys or len(game_ply[q['game_id']])>=4 or any(abs(q['ply']-v)<12 for v in game_ply[q['game_id']]):continue
  q['id']=len(chosen);chosen.append(q);used_keys.add(q['canonical_sha256']);game_ply[q['game_id']].append(q['ply']);phase[sp,*st]+=1;picked+=1
 print('selected',sp,picked,'goal',goal,flush=True)
 counts['selected_'+sp]=picked
assert counts['selected_train']>=2048 and counts['selected_validation']>=256 and len(used_keys)==len(chosen)
atomic(P/'FROZEN-ROWS.jsonl',''.join(js(r)for r in chosen))
# Matched teacher labels on exact same true-state input, both fresh TT16 and same profile. Raw output and nodes hashed.
def label_worker(i):
 d=P/f'lworker{i}';d.mkdir();data=chosen[i::workers];inp=d/'INPUT.txt'
 atomic(inp,''.join(str(q['id'])+' '+' '.join(q['history_moves'])+'\n'for q in data));out={}
 for budget in (2500,20000):
  t=time.monotonic();f=d/f'RAW-{budget}.tsv';cmd=[str(teacher),str(net),str(budget)]
  with inp.open('rb')as a,f.open('wb')as o,(d/f'STDERR-{budget}.log').open('wb')as e:st=subprocess.run(cmd,stdin=a,stdout=o,stderr=e)
  assert st.returncode==0;z=list(csv.DictReader(f.open(),delimiter='\t'));assert len(z)==len(data)and [int(x['position'])for x in z]==[q['id']for q in data]
  rec=dict(worker=i,budget=budget,input_sha256=sha(inp),input_binding_sha256=seq(data),raw_sha256=sha(f),producer_sha256=sha(teacher),source_sha256=sha(teacher.with_suffix('.cpp')),net_sha256=sha(net),rows=len(z),actual_nodes=sum(int(x['actual_nodes'])for x in z),exit=st.returncode,wall_s=time.monotonic()-t)
  atomic(d/f'RECEIPT-{budget}.json',js(rec));out[budget]=(rec,z)
 print('label worker',i,len(data),flush=True);return data,out
with concurrent.futures.ThreadPoolExecutor(max_workers=workers)as x:lab=list(x.map(label_worker,range(workers)))
accepted=[];receipt=[];rejected=collections.Counter()
for data,arms in lab:
 for budget,(rec,z)in arms.items():receipt.append(rec)
 for q,a,b in zip(data,arms[2500][1],arms[20000][1]):
  br=chess.Board(q['true_fen']);legal={x.uci()for x in br.legal_moves}
  for z,n in [(a,2500),(b,20000)]:assert 0<int(z['actual_nodes'])<=n and z['bestmove']in legal and int(z['depth'])>=1
  if int(a['actual_nodes'])!=2500 or int(b['actual_nodes'])!=20000 or int(a['depth'])<2 or int(b['depth'])<2:rejected['nonexact_or_depth']+=1;continue
  ac=int(a['score']);bc=int(b['score'])
  if abs(ac)>=31872 or abs(bc)>=31872:rejected['mate']+=1;continue
  accepted.append(dict(q,label2500=ac,label20000=bc,best2500=a['bestmove'],best20000=b['bestmove'],actual2500=2500,actual20000=20000,wdl=255))
accepted.sort(key=lambda q:q['id']);split=collections.Counter(q['split']for q in accepted);assert split['train']>=2048 and split['validation']>=256
assert len({q['canonical_sha256']for q in accepted})==len(accepted)
atomic(P/'MATCHED-ROWS.jsonl',''.join(js(q)for q in accepted))
report=dict(status='FRESH_DATA_TECHNICAL_READY_INDEPENDENT_GATE_PENDING',training_authorized=False,production_training_started=False,run_id=contract['run_id'],contract_sha256=sha(P/'FRESH-CONTRACT.json'),job_sha256=sha(P/'JOBS.jsonl'),complete_games_sha256=sha(P/'COMPLETE-GAMES.jsonl'),frozen_sha256=sha(P/'FROZEN-ROWS.jsonl'),matched_sha256=sha(P/'MATCHED-ROWS.jsonl'),games_attempted=attempts,counts=dict(counts),matched_split=dict(split),matched_phase_color=dict(collections.Counter(q['split']+'/'+q['phase']+'/'+q['stm']for q in accepted)),matched_rejected=dict(rejected),actual_game_nodes=game_nodes,actual_scout_nodes=scout_nodes,actual_teacher_nodes=sum(r['actual_nodes']for r in receipt),game_receipts=[r for r,z in ret],label_receipts=receipt,elapsed_s=time.monotonic()-t0,unknown_historical_overlap=contract['unknown_historical_overlap'])
atomic(P/'DATA-REPORT.json',js(report));print('FRESH DATA DONE',report['matched_split'],report['actual_game_nodes'],report['actual_teacher_nodes'],report['elapsed_s'],flush=True)
