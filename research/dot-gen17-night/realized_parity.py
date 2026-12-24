#!/usr/bin/env python3
import json, subprocess, hashlib, pathlib, random, sys
import chess,numpy as np
P=pathlib.Path(__file__).resolve().parent;N=P.parent/'gen17-recovery/gen13-c0.bnn';sys.path.insert(0,str(P.parent/'kaggle-partial-holdout'));import holdout_manifest as hm
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
books=['e4 e5 Nf3 Nc6 Bb5 a6','e4 e5 Nf3 Nc6 Bc4 Nf6','e4 c5 Nf3 d6 d4 cxd4','e4 c6 d4 d5 Nc3 dxe4','e4 e6 d4 d5 Nc3 Nf6','d4 d5 c4 e6 Nc3 Nf6','d4 Nf6 c4 g6 Nc3 Bg7','d4 Nf6 c4 e6 Nc3 Bb4','c4 e5 Nc3 Nf6 g3 d5','Nf3 d5 g3 c5 Bg2 Nc6','d4 d5 Nf3 Nf6 e3 e6','c4 c5 Nf3 Nf6 Nc3 Nc6']
jobs=[]
for seed in range(244549100,244549148):
 rng=random.Random(seed);board=chess.Board();moves=[]
 for san in books[seed%12].split():m=board.parse_san(san);moves.append(m.uci());board.push(m)
 for _ in range(5+(seed//12)%2):
  choices=sorted(board.legal_moves,key=lambda x:x.uci());good=[m for m in choices if not board.is_capture(m) and not board.gives_check(m) and board.piece_type_at(m.from_square) in (chess.PAWN,chess.KNIGHT,chess.BISHOP)];m=rng.choice(good or choices);moves.append(m.uci());board.push(m)
 jobs.append((seed,moves))
res={}
for arm in ('selfplay_equalgame_scout_realized','selfplay_equalgame_scout_realized_noteacher'):
 rows=[]
 for length in (11,12):
  data=''.join(str(k)+' '+' '.join(m)+'\n' for k,m in jobs if len(m)==length)
  args=['--eval-file',str(N),'--hash','16','--nodes','40000','--fast-nodes','2500','--random-plies',str(length),'--max-plies','300','--sample-every','5']
  rows.extend(json.loads(l) for l in subprocess.check_output([str(P/arm),*args],input=data,text=True).splitlines())
 res[arm]={x['index']:x for x in rows};assert len(rows)==len(jobs)
A,B=res.values(); assert A.keys()==B.keys(); accepted=0; terminal=0; censored=0; paths=[]
for i,t in A.items():
 c=B[i];s=t['stats'];u=c['stats'];assert not c['samples'] and u['nodes_sampled']==0
 assert (t['moves'],t['over'],s['nodes_fast'],s['nodes_scout'],s['scout_cp'])==(c['moves'],c['over'],u['nodes_fast'],u['nodes_scout'],u['scout_cp'])
 b=chess.Board(); paths.append(b.fen(en_passant='legal'))
 for m in t['moves']:b.push_uci(m);paths.append(b.fen(en_passant='legal'))
 if not s['scout_accepted']: assert t['over']=='opening_rejected' and not t['samples'] and s['nodes_fast']==0;continue
 accepted+=1;assert t['over'] not in ('threefold-next','50claim')
 actual=b.result(claim_draw=False)
 if actual!='*' or b.is_repetition(3) or b.is_fifty_moves():terminal+=1;assert t['over']!='ply-limit'
 else:assert t['over']=='ply-limit' and len(t['moves'])==300;censored+=1
assert accepted>0
boards=[hm.fen_board(*x.split()[:2]) for x in paths];bs=np.array([v[0] for v in boards],np.uint8);ss=np.array([v[1] for v in boards],np.uint8);ks=[hm.keys25(x,y).tobytes() for x,y in hm.variants(bs,ss)];keys=sorted({hashlib.sha256(min(k[25*i:25*i+25] for k in ks)).hexdigest() for i in range(len(paths))});kp=P/'realized-parity-tech-keys.txt';kp.write_text('\n'.join(keys)+'\n')
raw=P/'realized-parity-raw.json';raw.write_text(json.dumps(res,sort_keys=True));out=P/'realized-parity-receipt.json';r={'status':'TECHNICAL_PASS','attempted':len(A),'accepted':accepted,'terminal':terminal,'censored':censored,'teacher_on_off_identical':len(A),'prospective_claims':0,'raw_sha256':sha(raw),'keys_count':len(keys),'keys_sha256':sha(kp),'source_sha256':sha(P/'selfplay_equalgame_scout_realized.cpp'),'binary_sha256':sha(P/'selfplay_equalgame_scout_realized'),'control_sha256':sha(P/'selfplay_equalgame_scout_realized_noteacher'),'game_budget':2500,'teacher_budget':40000,'scout_nodes':sum(x['stats']['nodes_scout'] for x in A.values()),'seed_range':[244549100,244549147],'training_authorized':False};out.write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
