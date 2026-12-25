"""Frozen synthetic theoretical KPK diagnostic, not training material or real distribution."""
import collections,concurrent.futures,hashlib,json,pathlib,random,struct,subprocess
import chess,numpy as np
P=pathlib.Path(__file__).resolve().parent; S=P.parent/'gen17-night';N=P.parent/'gen17-recovery/gen13-c0.bnn';E=S/'teacher_compare'; T=(P/'table.bin').read_bytes();sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
assert sha(P/'REPORT.json')=='69afc524c6e35392766a967981a1499de886c008e77d5d0caab037dc52d78887';assert sha(P/'table.bin')=='fbfefcfc97cef31eef95c331ddcadc54a9bc163173842482344946348ae0efe2';assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
def idx(side,w,b,p):return (((side*64+w)*64+b)*48+p-8)
def board(i):
 p=i%48+8;i//=48;b=i%64;i//=64;w=i%64;s=i//64;q=chess.Board(None);q.set_piece_at(p,chess.Piece(chess.PAWN,chess.WHITE));q.set_piece_at(w,chess.Piece(chess.KING,chess.WHITE));q.set_piece_at(b,chess.Piece(chess.KING,chess.BLACK));q.turn=not s;return q
def canon(q):
 cand=[]
 for mask,swap in ((0,False),(56,True),(7,False),(63,True)):
  items=sorted((s^mask,p.piece_type-1+6*int((not p.color)^swap)) for s,p in q.piece_map().items());occ=sum(1<<s for s,c in items);n=[c for s,c in items]+[0]*(32-len(items));cand.append(struct.pack('<Q',occ)+bytes(n[i]|n[i+1]<<4 for i in range(0,32,2))+bytes([int((not q.turn)^swap)]))
 return hashlib.sha256(min(cand)).hexdigest()
def move_value(q,m):
 z=q.copy(stack=False);z.push(m)
 if m.promotion:
  if m.promotion not in (chess.ROOK,chess.QUEEN):return 0
  return int(z.is_checkmate() or (not z.is_stalemate() and not any(z.is_capture(x) for x in z.legal_moves)))
 if len(z.piece_map())==2:return 0
 v=T[idx(int(not z.turn),z.king(True),z.king(False),next(iter(z.pieces(chess.PAWN,True))))];assert v in (0,1);return v
u=np.fromfile(S/'day25-crosscloud/claude-known-union-v2.u64','<u8'); known=set();manifest=json.loads((S/'GEN17-NIGHT-CUMULATIVE-V60.json').read_text());audit=json.loads((S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json').read_text());
# Exclude ALL known retained KPK and any three-piece canonical keys from actual audited own data, never produce train rows.
for s in manifest['shards']:
 if s['name'] not in audit['shards']:continue
 f=S/s['name']/'retained.jsonl';assert sha(f)==s['retained_sha256']==audit['shards'][s['name']]['rows_sha256']
 for l in f.open():
  if '"pieces":3,' in l:known.add(json.loads(l)['network_symmetry_sha256'])
known.update((S/'static-tech-fresh-20261225/full-path-keys.txt').read_text().splitlines())
# Uniform sample within WDL/side, using one representative from mirror pair and stable RNG. Not representative of practical KPK.
rng=random.Random(202612255700);ids=list(range(len(T)));rng.shuffle(ids);quota={(win,side):128 for win in (0,1) for side in (0,1)};cnt=collections.Counter();rows=[];seen=set()
for i in ids:
 if T[i]==2:continue
 side=i//(64*64*48);k=(T[i],side)
 if cnt[k]>=quota[k]:continue
 b=board(i);p=next(iter(b.pieces(chess.PAWN,True)))
 if chess.square_file(p)>3 or b.is_game_over():continue
 h=canon(b);v=int.from_bytes(bytes.fromhex(h)[:8],'little');j=np.searchsorted(u,np.uint64(v))
 if h in known or h in seen or (j<len(u) and u[j]==v):continue
 rows.append({'idx':len(rows),'table_idx':i,'fen':b.fen(),'oracle':T[i],'pawn_to_move':bool(b.turn),'key':h});seen.add(h);cnt[k]+=1
 if cnt==quota:break
assert cnt==quota and len(rows)==512
f=P/'SYNTHETIC-COHORT.jsonl';f.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows)); fens=P/'SYNTHETIC-FENS.txt';fens.write_text(''.join(r['fen']+'\n' for r in rows));design={'status':'TECHNICAL_SYNTHETIC_KPK_ONLY','training_authorized':False,'cohort_sha256':sha(f),'fens_sha256':sha(fens),'driver_sha256':sha(E),'network_sha256':sha(N),'known_own_threepiece_and_technical_keys':len(known),'counts_by_oracle_and_side':{str(k):v for k,v in cnt.items()},'excluded_known_claude_sha256':sha(S/'day25-crosscloud/claude-known-union-v2.u64'),'plan':'512 nonterminal positions, uniformly sampled within 4 solver WDL/side strata, mirror-deduped. Fresh FEN, no history; 40k/160k/400k Gen13. Goal oracle-WDL preserving best move, score draw overconfidence. Synthetic, explicitly not normal game or holdout distribution. No training.'};(P/'SYNTHETIC-DESIGN.json').write_text(json.dumps(design,indent=2));print('FROZEN',len(rows),sha(f),flush=True)
def evaluate(depth):
 def work(k):
  q=subprocess.check_output([str(E),str(fens),str(depth),str(k),'4',str(N)],text=True);return [line.split('\t') for line in q.strip().splitlines()[1:]]
 with concurrent.futures.ThreadPoolExecutor(4) as pool:a=sum(pool.map(work,range(4)),[])
 a.sort(key=lambda t:int(t[0]));out=[dict(idx=int(i),nodes=int(n),depth=int(d),move=m,cp=int(c),ns=int(t)) for i,n,d,m,c,t in a];assert [r['idx'] for r in out]==list(range(len(rows)))
 f=P/f'SYNTHETIC-RAW-{depth}.jsonl';f.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in out));print('DEPTH',depth,sum(r['nodes'] for r in out),sha(f),flush=True);return out
raw={d:evaluate(d) for d in (40000,160000,400000)}
metrics={};labels=[]
for i,r in enumerate(rows):
 b=chess.Board(r['fen']);rec={'idx':i,'oracle':r['oracle'],'pawn_to_move':r['pawn_to_move']}
 for d,rs in raw.items():
  x=rs[i];m=chess.Move.from_uci(x['move']);assert m in b.legal_moves
  rec[str(d)]={'cp_pawn_perspective':x['cp'] if b.turn else -x['cp'],'preserves_optimum':move_value(b,m)==r['oracle'],'nodes':x['nodes']}
 labels.append(rec)
for d in raw:
 k=str(d);c=collections.Counter()
 for x in labels:
  y=x[k];won=x['oracle'];cp=y['cp_pawn_perspective']
  if not y['preserves_optimum']:c['oracle_wdl_lost_by_move']+=1;c['move_loss_win' if won else 'move_loss_draw']+=1
  for t in (100,200,500):
   if won and cp<t:c[f'win_below_{t}']+=1
   if not won and abs(cp)>=t:c[f'draw_abs_atleast_{t}']+=1
  if won and cp<=0:c['win_nonpositive']+=1
  if y['nodes']==d:c['exact']+=1
 metrics[k]={'counts':dict(c),'actual_nodes':sum(x[k]['nodes'] for x in labels)}
rg=np.random.default_rng(202612255700); groups=[np.array([i for i,x in enumerate(labels) if (x['oracle'],x['pawn_to_move'])==(o,s)]) for o in (0,1) for s in (False,True)];draw=[rg.integers(0,len(g),(10000,len(g))) for g in groups];contrasts={}
for a,b in [(160000,40000),(400000,40000),(400000,160000)]:
 delta=np.array([100*(int(not x[str(a)]['preserves_optimum'])-int(not x[str(b)]['preserves_optimum'])) for x in labels]); bs=sum(delta[g][i].mean(axis=1)/4 for g,i in zip(groups,draw));contrasts[f'{a}-{b}']={'delta_move_loss_pp':float(delta.mean()),'paired95':np.quantile(bs,[.025,.975]).tolist()}
lab=P/'SYNTHETIC-ORACLE-TECHNICAL-ROWS.jsonl';lab.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in labels));res={'status':design['status'],'training_authorized':False,'design_sha256':sha(P/'SYNTHETIC-DESIGN.json'),'n':512,'metrics':metrics,'contrasts':contrasts,'files':{f.name:sha(f) for f in P.glob('SYNTHETIC-*') if f.name!='SYNTHETIC-REPORT.json'},'note':'Balanced synthetic theoretical KPK, not representative, no FIDE 50-move limit, no Elo and no new training labels. Four equally weighted strata.'};(P/'SYNTHETIC-REPORT.json').write_text(json.dumps(res,indent=2,sort_keys=True));print('REPORT',sha(P/'SYNTHETIC-REPORT.json'),json.dumps({k:v for k,v in res.items() if k!='files'}),flush=True)
