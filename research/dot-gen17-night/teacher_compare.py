import pathlib,sys,subprocess,concurrent.futures,collections,random,json,hashlib,time,numpy as np,chess
P=pathlib.Path(__file__).resolve().parent
R=P.parent/'gen17-recovery'
H=P.parent/'kaggle-partial-holdout'
sys.path.insert(0,str(H));import holdout_manifest as hm
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
books=['e4 e5 Nf3 Nc6 Bb5 a6','e4 e5 Nf3 Nc6 Bc4 Nf6','e4 c5 Nf3 d6 d4 cxd4','e4 c6 d4 d5 Nc3 dxe4','e4 e6 d4 d5 Nc3 Nf6','d4 d5 c4 e6 Nc3 Nf6','d4 Nf6 c4 g6 Nc3 Bg7','d4 Nf6 c4 e6 Nc3 Bb4','c4 e5 Nc3 Nf6 g3 d5','Nf3 d5 g3 c5 Bg2 Nc6','d4 d5 Nf3 Nf6 e3 e6','c4 c5 Nf3 Nf6 Nc3 Nc6']
seen=set()
for f in P.glob('shard-*/retained.jsonl'):
 for line in f.open():seen.add(json.loads(line)['network_symmetry_sha256'])
held=np.union1d(np.fromfile(H/'tierA-positions.u64','<u8'),np.fromfile(H/'tierB-positions.u64','<u8'))
def key(fen):
 b,stm=hm.fen_board(*fen.split()[:2]);return hashlib.sha256(min(hm.keys25(x,y).tobytes() for x,y in hm.variants(b.reshape(1,64),np.array([stm],np.uint8)))).hexdigest()
def okay(k):
 if k in seen:return False
 d=int.from_bytes(bytes.fromhex(k)[:8],'little');i=np.searchsorted(held,np.uint64(d));return i==len(held) or int(held[i])!=d
jobs=[]
for seed in range(244549000,244549048):
 r=random.Random(seed);b=chess.Board();moves=[]
 for san in books[seed%12].split():
  m=b.parse_san(san);b.push(m);moves.append(m.uci())
 for _ in range(6):
  legal=sorted(b.legal_moves,key=lambda m:m.uci());good=[m for m in legal if not b.is_capture(m) and not b.gives_check(m) and b.piece_type_at(m.from_square) in (chess.PAWN,chess.KNIGHT,chess.BISHOP)];m=r.choice(good or legal);b.push(m);moves.append(m.uci())
 jobs.append((seed,moves))
cmd=[str(P/'selfplay_equalgame_noteacher'),'--eval-file',str(R/'gen13-c0.bnn'),'--hash','16','--nodes','20000','--fast-nodes','2500','--random-plies','12','--max-plies','300','--sample-every','5']
data=''.join(str(k)+' '+' '.join(m)+'\n' for k,m in jobs)
games=[json.loads(l) for l in subprocess.check_output(cmd,input=data,text=True).splitlines()];assert len(games)==48
(P/'teacher-compare-games.json').write_text(json.dumps(games))
pool=collections.defaultdict(list);paths=[]
for g in games:
 b=chess.Board()
 for ply,m in enumerate(g['moves']):
  fen=b.fen(en_passant='legal'); k=key(fen);paths.append(k)
  if ply>=12 and ply%5==2 and okay(k) and not b.is_game_over():
   phase='open' if ply<24 else 'end' if chess.popcount(b.occupied)<=12 else 'mid';pool[phase].append(fen);seen.add(k)
  b.push_uci(m)
 paths.append(key(b.fen(en_passant='legal')))
(P/'teacher-compare-tech-keys.txt').write_text('\n'.join(sorted(set(paths)))+'\n')
rng=random.Random(244549999);fens=[]
for phase in ('open','mid','end'):
 n=min(48,len(pool[phase]));fens.extend(rng.sample(pool[phase],n))
assert len(fens)>=100
F=P/'teacher-compare-fens.txt';F.write_text('\n'.join(fens)+'\n')
def evaluate(net,budget,fens_path,count):
 def work(i):
  s=subprocess.check_output([str(P/'teacher_compare'),str(fens_path),str(budget),str(i),'4',str(net)],text=True)
  return [line.split('\t') for line in s.strip().splitlines()[1:]]
 start=time.monotonic()
 with concurrent.futures.ThreadPoolExecutor(4) as pool:r=sum(pool.map(work,range(4)),[])
 r.sort(key=lambda x:int(x[0]));assert [int(x[0]) for x in r]==list(range(count))
 return {'elapsed':time.monotonic()-start,'rows':[{'idx':int(i),'actual_nodes':int(n),'depth':int(d),'bestmove':b,'score':int(s),'ns':int(t)} for i,n,d,b,s,t in r]}
nets={'Gen13':R/'gen13-c0.bnn','N7A':R/'n7a-mirror-seed1.bnn'}
reports={}
for name,net in nets.items():
 for nodes in (10000,20000,40000):reports[name+str(nodes)]=evaluate(net,nodes,F,len(fens))
def cmp(a,b):
 z=[(x,y) for x,y in zip(a['rows'],b['rows']) if abs(x['score'])<10000 and abs(y['score'])<10000]
 d=[abs(x['score']-y['score']) for x,y in z]
 return {'nonmate_pairs':len(z),'mae_cp':float(np.mean(d)),'median_abs_cp':float(np.median(d)),'bestmove_disagreement':sum(x['bestmove']!=y['bestmove'] for x,y in z),'sign_opposition':sum(x['score']*y['score']<0 for x,y in z)}
comparisons={name+str(a)+'vs'+str(b):cmp(reports[name+str(a)],reports[name+str(b)]) for name in nets for a,b in [(10000,20000),(20000,40000)]}
comparisons.update({'net'+str(b):cmp(reports['Gen13'+str(b)],reports['N7A'+str(b)]) for b in (10000,20000,40000)})
hard=sorted(range(len(fens)),key=lambda i:abs(reports['Gen1340000']['rows'][i]['score']-reports['N7A40000']['rows'][i]['score']),reverse=True)[:32]
hf=P/'teacher-compare-hard-fens.txt';hf.write_text('\n'.join(fens[i] for i in hard)+'\n')
for name,net in nets.items():reports[name+'hard80000']=evaluate(net,80000,hf,len(hard))
comparisons['hard_net80k']=cmp(reports['Gen13hard80000'],reports['N7Ahard80000'])
report={'status':'TECHNICAL_ONLY_NOT_TRAIN_OR_BENCHMARK','unique_fens':len(fens),'fresh_selfplay_games':len(games),'source_nets':{k:sha(v) for k,v in nets.items()},'fens_sha256':sha(F),'technical_full_path_keys_sha256':sha(P/'teacher-compare-tech-keys.txt'),'hard_indices_from_40k_disagreement':hard,'comparisons':comparisons,'actual_total_nodes':sum(x['actual_nodes'] for r in reports.values() for x in r['rows']),'reports':reports}
(P/'teacher-compare-report.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='reports'}))
