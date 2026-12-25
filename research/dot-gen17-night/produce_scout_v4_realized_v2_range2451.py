import argparse, concurrent.futures,collections,hashlib,json,pathlib,random,subprocess,time,resource,sys,os
import chess,numpy as np
P=pathlib.Path(__file__).resolve().parent
R=P.parent/'gen17-recovery'
H=P.parent/'kaggle-partial-holdout'
sys.path.insert(0,str(H))
import holdout_manifest as hm
a=argparse.ArgumentParser()
a.add_argument('--seed',type=int,required=True);a.add_argument('--games',type=int,required=True);a.add_argument('--workers',type=int,required=True);a.add_argument('--nodes',type=int,default=20000)
args=a.parse_args(); assert args.seed>=245100000 and args.seed+args.games<=245400000 and args.workers in (4,6,8) and args.nodes in (20000,40000)
D=P/f'shard-{args.seed}-{args.games}-{args.nodes}'; D.mkdir(exist_ok=False)
E=P/'selfplay_equalgame_scout_realized';N=R/'gen13-c0.bnn'
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
pins={N:'134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96',E:'ef25cb8b0b184db19437f38871e0df24a0fb028f8b6c7a3e972e0d3bf4b946fb',H/'holdout_manifest.py':'b81ee86465ecf594fd617dab031ebb3bd64784f7a672a741fe6824f867db42be',H/'tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',H/'tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8'}
for p,h in pins.items():assert sha(p)==h,(p,h)
held=np.union1d(np.fromfile(H/'tierA-positions.u64','<u8'),np.fromfile(H/'tierB-positions.u64','<u8'));assert len(held)==2469111
def key(fen):
 b,stm=hm.fen_board(*fen.split()[:2]);return hashlib.sha256(min(hm.keys25(x,y).tobytes() for x,y in hm.variants(b.reshape(1,64),np.array([stm],np.uint8)))).hexdigest()
def keys(rows):
 boards=[hm.fen_board(*x['fen'].split()[:2]) for x in rows]; b=np.array([v[0] for v in boards],np.uint8); s=np.array([v[1] for v in boards],np.uint8)
 raw=[hm.keys25(x,y).tobytes() for x,y in hm.variants(b,s)];return [hashlib.sha256(min(k[25*i:25*i+25] for k in raw)).hexdigest() for i in range(len(rows))]
prior=P.parent/'bt-feature-audit/dot-40k-candidate-01-partial-filtered/filtered-candidate.jsonl'
prior_rows=[json.loads(l) for l in prior.read_text().splitlines()];assert len(prior_rows)==14126
prior_keys=keys(prior_rows);assert all(x['network_symmetry_sha256']==k for x,k in zip(prior_rows,prior_keys));seen=set(prior_keys)
initial=[json.loads(l) for l in (R/'gen17-partial-filtered-quarantine.jsonl').read_text().splitlines()];assert len(initial)==1148
tech=json.loads((R/'teacher_smoke.json').read_text())['results'][0]['rows']
seen.update(keys(initial));seen.update(keys(tech))
for f in sorted(P.glob('shard-*/retained.jsonl')):
 if f.parent==D:continue
 assert (f.parent/'REPORT.json').exists()
 old=json.loads((f.parent/'REPORT.json').read_text()); assert sha(f)==old['files']['retained.jsonl']
 for line in f.open():seen.add(json.loads(line)['network_symmetry_sha256'])
parity_path=[]
for game in json.loads((P/'equalgame-parity-paths.json').read_text()):
 b=chess.Board()
 for move in game['moves']:
  parity_path.append({'fen':b.fen(en_passant='legal')});b.push_uci(move)
 parity_path.append({'fen':b.fen(en_passant='legal')})
seen.update(keys(parity_path))
tech_compare=P/'teacher-compare-tech-keys.txt'
assert sha(tech_compare)=='f75a4a1748a0a9fc071f27719ad7a249d6e69acdd9f8c3acdb9141b88daddb6f'
seen.update(tech_compare.read_text().splitlines())
realized=json.loads((P/'realized-parity-receipt.json').read_text());assert realized['status']=='TECHNICAL_PASS' and realized['binary_sha256']==sha(E) and realized['accepted']>0 and realized['prospective_claims']==0
realized_keys=P/'realized-parity-tech-keys.txt';assert sha(realized_keys)==realized['keys_sha256'];seen.update(realized_keys.read_text().splitlines())
static_reserve=P/'static-tech-fresh-20261225/full-path-keys.txt'
assert sha(static_reserve)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50'
static_keys=static_reserve.read_text().splitlines();assert len(static_keys)==6023 and len(set(static_keys))==6023
seen.update(static_keys)
C=P/'claude-exclusions/union.u64';assert sha(C)=='81960cd5bc05c95cb37183fcc403d585d2bf406d259c2b09481aed8ed4164453';claude=np.fromfile(C,'<u8');assert len(claude)==213946 and np.all(claude[1:]>claude[:-1])
seen_before=len(seen)
book=['e4 e5 Nf3 Nc6 Bb5 a6','e4 e5 Nf3 Nc6 Bc4 Nf6','e4 c5 Nf3 d6 d4 cxd4','e4 c6 d4 d5 Nc3 dxe4','e4 e6 d4 d5 Nc3 Nf6','d4 d5 c4 e6 Nc3 Nf6','d4 Nf6 c4 g6 Nc3 Bg7','d4 Nf6 c4 e6 Nc3 Bb4','c4 e5 Nc3 Nf6 g3 d5','Nf3 d5 g3 c5 Bg2 Nc6','d4 d5 Nf3 Nf6 e3 e6','c4 c5 Nf3 Nf6 Nc3 Nc6']
jobs=[]
for seed in range(args.seed,args.seed+args.games):
 rng=random.Random(seed);board=chess.Board();moves=[]
 for san in book[seed%len(book)].split():move=board.parse_san(san);moves.append(move.uci());board.push(move)
 for _ in range(5 + (seed//12)%2):
  choices=sorted(board.legal_moves,key=lambda x:x.uci());good=[m for m in choices if not board.is_capture(m) and not board.gives_check(m) and board.piece_type_at(m.from_square) in (chess.PAWN,chess.KNIGHT,chess.BISHOP)];move=rng.choice(good or choices);moves.append(move.uci());board.push(move)
 jobs.append((seed,moves))
assert len({tuple(m) for _,m in jobs}) >= len(jobs)*.95
(D/'jobs.json').write_text(json.dumps(jobs))
cmd=[str(E),'--eval-file',str(N),'--hash','16','--nodes',str(args.nodes),'--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5']
assert args.workers%2==0
def run(i):
 # Each of the 12 families independently alternates 11/12 starting plies.
 length=11+i%2; subset=[j for j in jobs if len(j[1])==length]
 random.Random(args.seed+length+991).shuffle(subset)
 jobs_i=subset[i//2::args.workers//2];data=''.join(str(k)+' '+' '.join(m)+'\n' for k,m in jobs_i)
 with (D/f'worker{i}.jsonl').open('w') as f:
  cmd_i=cmd.copy();cmd_i[cmd_i.index('--random-plies')+1]=str(length)
  p=subprocess.run(cmd_i,input=data,text=True,stdout=f,stderr=subprocess.PIPE,timeout=1800,check=True)
  (D/f'worker{i}.stderr').write_text(p.stderr)
 rows=[json.loads(line) for line in (D/f'worker{i}.jsonl').open()];assert len(rows)==len(jobs_i); return rows
start=time.monotonic(); cpu0=resource.getrusage(resource.RUSAGE_CHILDREN)
with concurrent.futures.ThreadPoolExecutor(args.workers) as pool: raw=sum(pool.map(run,range(args.workers)),[])
elapsed=time.monotonic()-start;cpu1=resource.getrusage(resource.RUSAGE_CHILDREN);cpu_used=cpu1.ru_utime+cpu1.ru_stime-cpu0.ru_utime-cpu0.ru_stime
assert sorted(x['index'] for x in raw)==list(range(args.seed,args.seed+args.games))
counts=collections.Counter();phase=collections.Counter();side=collections.Counter();material=collections.Counter();evaldist=collections.Counter(); games=[];cand=[];nodes=0
for game in sorted(raw,key=lambda g:g['index']):
 b=chess.Board();samples={s['ply']:s for s in game['samples']};positions=[]
 for ply,move in enumerate(game['moves']):
  if ply in samples:
   s=samples[ply]; assert chess.Move.from_uci(s['bestmove']) in b.legal_moves;positions.append((b.fen(en_passant='legal'),s,chess.popcount(b.occupied),b.turn))
  m=chess.Move.from_uci(move);assert m in b.legal_moves; b.push(m)
 if game['over']=='opening_rejected':
  assert not game['stats']['scout_accepted'] and game['stats']['nodes_fast']==0 and not game['samples']
  counts['opening_rejected']+=1;continue
 assert game['stats']['scout_accepted'] and game['stats']['nodes_scout']==20000 and abs(game['stats']['scout_cp'])<=100
 counts['opening_accepted']+=1
 result=b.result(claim_draw=False)
 if result=='*' and (b.is_repetition(3) or b.is_fifty_moves()):result='1/2-1/2'
 assert game['over'] not in ('threefold-next','50claim')
 assert (result=='*')==(game['over']=='ply-limit')
 counts['games_'+result]+=1
 if result=='*':counts['unresolved_games_excluded']+=1;continue
 games.append({'seed':game['index'],'result':result,'moves':game['moves'],'termination':game['over']})
 for fen,s,pieces,turn in positions:
  counts['sampled_terminal_games']+=1;nodes+=s['actual_nodes']
  if s['cp'] is None or s['depth']<2 or abs(s['cp'])>1000:counts['excluded_mate_or_extreme_or_incomplete']+=1;continue
  if s['actual_nodes']!=args.nodes:counts['excluded_nonexact_nodes']+=1;continue
  cp=s['cp']; ph='opening' if s['ply']<24 else ('endgame' if pieces<=12 else 'middlegame')
  wdl=0.5 if result=='1/2-1/2' else float((result=='1-0')==turn)
  split='devval' if hashlib.sha256(f'GEN17-DEV-SPLIT-V1:{game["index"]}'.encode()).digest()[0]<32 else 'train_candidate'
  cand.append({'fen':fen,'game_id':f'GEN17-SELF-NNUE-{game["index"]}','ply':s['ply'],'teacher_cp_stm':cp,'actual_nodes':s['actual_nodes'],'depth':s['depth'],'bestmove':s['bestmove'],'game_result_white':result,'outcome_stm':wdl,'phase':ph,'split':split,'pieces':pieces,'stm':'white' if turn else 'black'})
rows=[];exclusions=[]
for x,k in zip(cand,keys(cand)):
 d=int.from_bytes(bytes.fromhex(k)[:8],'little');j=np.searchsorted(held,np.uint64(d));hit=j<len(held) and int(held[j])==d
 j2=np.searchsorted(claude,np.uint64(d));hit2=j2<len(claude) and int(claude[j2])==d
 reason='historical_AB' if hit else 'claude_frozen_union' if hit2 else 'canonical_duplicate_prior_or_current' if k in seen else None
 if reason:counts['excluded_'+reason]+=1;exclusions.append({'game_id':x['game_id'],'ply':x['ply'],'network_symmetry_sha256':k,'reason':reason});continue
 seen.add(k);x['network_symmetry_sha256']=k; rows.append(x);phase[x['phase']]+=1;side[x['stm']]+=1;material[str(x['pieces']//4*4)]+=1;evaldist[str(abs(x['teacher_cp_stm'])//100*100)]+=1
assert len(rows)+len(exclusions)==len(cand)
for name,records in [('retained.jsonl',rows),('games-complete.jsonl',games),('excluded.jsonl',exclusions)]:
 with (D/name).open('w') as f:
  for x in records:f.write(json.dumps(x,separators=(',',':'))+'\n')
files={x.name:sha(x) for x in D.iterdir() if x.is_file()}
report={'status':'PARTIAL_FILTERED_QUARANTINE_ONLY','training_authorized':False,'remaining_gate':'All newer external/local holdout and full crosscloud overlap checks pending','known_historical_union':len(held),'seen_prior_canonical_keys':seen_before,'games_attempted':len(raw),'valid_complete_games':len(games),'counts':dict(counts),'eligible_local_candidates':len(rows),'split_counts':dict(collections.Counter(x['split'] for x in rows)),'phase':dict(phase),'side':dict(side),'material_piece_count_bins4':dict(material),'abs_cp_bins100':dict(evaldist),'all_actual_nodes':sum(g['stats']['nodes_sampled']+g['stats']['nodes_fast']+g['stats']['nodes_scout'] for g in raw),'all_teacher_actual_nodes':sum(g['stats']['nodes_sampled'] for g in raw),'all_game_actual_nodes':sum(g['stats']['nodes_fast'] for g in raw),'all_scout_actual_nodes':sum(g['stats']['nodes_scout'] for g in raw),'used_parity_paths_sha256':sha(P/'equalgame-parity-paths.json'),'sample_nodes_terminal_games':nodes,'selfplay_wall_seconds':elapsed,'end_to_end_wall_seconds':time.monotonic()-start,'cpu_seconds':cpu_used,'observed_effective_cpu_cores':cpu_used/elapsed,'child_maxrss_kb_not_aggregate':cpu1.ru_maxrss,'positions_per_second_accepted_local':len(rows)/elapsed,'workers':args.workers,'config':cmd[1:],'random_plies_balanced':[11,12],'balanced_start_rule':'11 + (seed//12)%2, each opening family alternating; first high node ply independently balanced','network_sha256':sha(N),'engine_sha256':sha(E),'engine_source_sha256':sha(P/'selfplay_equalgame_scout_realized.cpp'),'production_method':'equal-game scout-constrained, realized claims only, separate teacher 20k/40k labels, game 2500 all plies','realized_parity_receipt_sha256':sha(P/'realized-parity-receipt.json'),'realized_parity_tech_keys_sha256':sha(realized_keys),'claude_frozen_union_sha256':sha(C),'static_technical_reserve_sha256':sha(static_reserve),'scout_policy':'own Gen13 20k exact actual, depth>=2, abs(cp)<=100, not in check, legal move available; reject before any gameplay; scout nodes charged including rejects','producer_sha256':sha(pathlib.Path(__file__)),'seeds':[args.seed,args.seed+args.games-1],'files':files}
(D/'REPORT.json').write_text(json.dumps(report,indent=2)); print(json.dumps({k:v for k,v in report.items() if k!='files'},indent=2),flush=True)
