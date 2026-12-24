#!/usr/bin/env python3
"""Fresh reserved legal games for static disagreement teacher-budget diagnostic. No train labels."""
import collections,concurrent.futures,hashlib,json,pathlib,random,subprocess,sys
import chess,numpy as np
P=pathlib.Path(__file__).resolve().parent;R=P.parent/'gen17-recovery';H=P.parent/'kaggle-partial-holdout';sys.path.insert(0,str(H));import holdout_manifest as hm
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
N=R/'gen13-c0.bnn';E=P/'selfplay_equalgame_scout_realized_noteacher'
assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
proof=json.loads((P/'realized-parity-receipt.json').read_text());assert sha(E)==proof['control_sha256']
held=np.unique(np.concatenate([np.fromfile(H/'tierA-positions.u64','<u8'),np.fromfile(H/'tierB-positions.u64','<u8'),np.fromfile(P/'claude-exclusions/union.u64','<u8')]))
def key(fen):
 b,stm=hm.fen_board(*fen.split()[:2]);return hashlib.sha256(min(hm.keys25(x,y).tobytes() for x,y in hm.variants(b.reshape(1,64),np.array([stm],np.uint8)))).hexdigest()
def hit(k):
 d=int.from_bytes(bytes.fromhex(k)[:8],'little');j=np.searchsorted(held,np.uint64(d));return j<len(held) and int(held[j])==d
seen=set()
for f in P.glob('shard-*/retained.jsonl'):
 if (f.parent/'REPORT.json').exists():
  report=json.loads((f.parent/'REPORT.json').read_text());assert sha(f)==report['files']['retained.jsonl'];seen.update(json.loads(l)['network_symmetry_sha256'] for l in f.open())
for n in ('teacher-compare-tech-keys.txt','realized-parity-tech-keys.txt'):seen.update((P/n).read_text().splitlines())
for f in (P.parent/'bt-feature-audit/dot-40k-candidate-01-partial-filtered/filtered-candidate.jsonl',R/'gen17-partial-filtered-quarantine.jsonl'):
 for line in f.open():
  row=json.loads(line);seen.add(row.get('network_symmetry_sha256') or key(row['fen']))
seen.update(key(x['fen']) for x in json.loads((R/'teacher_smoke.json').read_text())['results'][0]['rows'])
for g in json.loads((P/'equalgame-parity-paths.json').read_text()):
 b=chess.Board()
 for move in g['moves']:seen.add(key(b.fen(en_passant='legal')));b.push_uci(move)
 seen.add(key(b.fen(en_passant='legal')))
books=['e4 e5 Nf3 Nc6 Bb5 a6','e4 e5 Nf3 Nc6 Bc4 Nf6','e4 c5 Nf3 d6 d4 cxd4','e4 c6 d4 d5 Nc3 dxe4','e4 e6 d4 d5 Nc3 Nf6','d4 d5 c4 e6 Nc3 Nf6','d4 Nf6 c4 g6 Nc3 Bg7','d4 Nf6 c4 e6 Nc3 Bb4','c4 e5 Nc3 Nf6 g3 d5','Nf3 d5 g3 c5 Bg2 Nc6','d4 d5 Nf3 Nf6 e3 e6','c4 c5 Nf3 Nf6 Nc3 Nc6']
seed0=244610000;jobs=[]
for seed in range(seed0,seed0+120):
 rng=random.Random(seed);board=chess.Board();moves=[]
 for san in books[seed%12].split():m=board.parse_san(san);moves.append(m.uci());board.push(m)
 for _ in range(5+(seed//12)%2):
  choices=sorted(board.legal_moves,key=lambda x:x.uci());good=[m for m in choices if not board.is_capture(m) and not board.gives_check(m) and board.piece_type_at(m.from_square) in (chess.PAWN,chess.KNIGHT,chess.BISHOP)];m=rng.choice(good or choices);moves.append(m.uci());board.push(m)
 jobs.append((seed,moves))
def run(length):
 data=''.join(str(k)+' '+' '.join(m)+'\n' for k,m in jobs if len(m)==length)
 args=['--eval-file',str(N),'--hash','16','--nodes','40000','--fast-nodes','2500','--random-plies',str(length),'--max-plies','300','--sample-every','5']
 rows=[json.loads(l) for l in subprocess.check_output([str(E),*args],input=data,text=True).splitlines()];return rows
with concurrent.futures.ThreadPoolExecutor(2) as pool:raw=sum(pool.map(run,(11,12)),[])
assert sorted(g['index'] for g in raw)==list(range(seed0,seed0+120))
allpaths=set();candidates=[];accepted=0
for g in sorted(raw,key=lambda g:g['index']):
 assert not g['samples'] and g['stats']['nodes_sampled']==0
 b=chess.Board();eligible=[]
 for ply,m in enumerate(g['moves']):
  f=b.fen(en_passant='legal');k=key(f);allpaths.add(k)
  if g['stats']['scout_accepted'] and ply>=15 and ply%5==2 and k not in seen and not hit(k):
   eligible.append({'fen':f,'key':k,'game':g['index'],'ply':ply,'phase':'opening' if ply<24 else 'endgame' if chess.popcount(b.occupied)<=12 else 'middlegame'})
  b.push_uci(m)
 allpaths.add(key(b.fen(en_passant='legal')))
 if g['stats']['scout_accepted']:accepted+=1
 for x in sorted(eligible,key=lambda v:hashlib.sha256(('GEN17-STATIC-TECH-V1:'+v['key']).encode()).hexdigest()):
  if x['key'] in seen:continue
  if sum(z['game']==x['game'] for z in candidates)>=4:break
  candidates.append(x);seen.add(x['key'])
selected=sorted(candidates,key=lambda v:hashlib.sha256(('GEN17-STATIC-TECH-SELECT:'+v['key']).encode()).hexdigest())[:128]
assert len(selected)>=96 and len({x['key'] for x in selected})==len(selected)
dest=P/'static-tech-fresh-20261225';dest.mkdir(exist_ok=False);(dest/'games.json').write_text(json.dumps(raw,sort_keys=True));(dest/'fens.json').write_text(json.dumps(selected,sort_keys=True));(dest/'full-path-keys.txt').write_text('\n'.join(sorted(allpaths))+'\n')
receipt={'status':'TECHNICAL_ONLY_PERMANENT_EXCLUSION','training_authorized':False,'seed_range':[seed0,seed0+119],'proposals':len(raw),'accepted_games':accepted,'selected':len(selected),'selected_games':len({x['game'] for x in selected}),'phase':dict(collections.Counter(x['phase'] for x in selected)),'full_path_key_count':len(allpaths),'full_path_keys_sha256':sha(dest/'full-path-keys.txt'),'selected_sha256':sha(dest/'fens.json'),'raw_sha256':sha(dest/'games.json'),'driver_sha256':sha(E),'network_sha256':sha(N),'known_existing_rows_and_frozen_holdouts_excluded':True,'latest_external_paths_unavailable':True}
(dest/'RESERVE.json').write_text(json.dumps(receipt,sort_keys=True,indent=2));print(json.dumps(receipt))
