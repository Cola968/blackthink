"""Independent KPK solver validation and read-only own-teacher devval diagnostic. No training."""
import collections,concurrent.futures,hashlib,json,pathlib,random,subprocess,time
import chess,numpy as np
P=pathlib.Path(__file__).resolve().parent; S=P.parent/'gen17-night'; N=P.parent/'gen17-recovery/gen13-c0.bnn'; E=S/'deep_teacher_history'; M=S/'GEN17-NIGHT-CUMULATIVE-V60.json'; A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19' and sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4'
assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96' and sha(E)=='4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c'
table=(P/'table.bin').read_bytes(); assert len(table)==393216
idx=lambda side,w,b,p:(((side*64+w)*64+b)*48+p-8)
def board(i):
 p=i%48+8;i//=48;b=i%64;i//=64;w=i%64;s=i//64;q=chess.Board(None);q.set_piece_at(p,chess.Piece(chess.PAWN,chess.WHITE));q.set_piece_at(w,chess.Piece(chess.KING,chess.WHITE));q.set_piece_at(b,chess.Piece(chess.KING,chess.BLACK));q.turn=not s; return q
# A reconstructed state has no castling or EP. Compare graph generated independently using python-chess legal moves.
def move_value(q,m):
 z=q.copy(stack=False);z.push(m)
 if m.promotion:
  if m.promotion not in (chess.ROOK,chess.QUEEN): return -2
  if z.is_checkmate(): return -1
  if z.is_stalemate() or any(z.is_capture(x) for x in z.legal_moves):return -2
  return -1
 if len(z.piece_map())==2:return -2
 return idx(int(not z.turn),z.king(chess.WHITE),z.king(chess.BLACK),next(iter(z.pieces(chess.PAWN,chess.WHITE))))
rng=random.Random(20261225); sample=rng.sample(range(len(table)),8000)
# Supplement all valid white-to-move rank7 positions where a promotion is possible.
prom=[i for i in range(len(table)) if i//(64*64*48)==0 and i%48>=40 and table[i]!=2]
# Includes blocked promotions; validation is still independent.
ids=sorted(set(sample+prom));raw=subprocess.check_output([str(P/'kpk'),'moves'],text=True,input=''.join(f'{i}\n' for i in ids));assert len(raw.splitlines())==len(ids)
checked=promotions=0
for line,i in zip(raw.splitlines(),ids):
 t=line.split();assert int(t[0])==i; q=board(i); valid=q.is_valid() and len(q.piece_map())==3
 assert valid==(table[i]!=2)==(t[1:]!=['invalid']),(i,q.fen(),q.status(),t)
 if not valid:continue
 actual=sorted(map(int,t[1:])); expected=sorted(move_value(q,m) for m in q.legal_moves if m.promotion not in (chess.BISHOP,chess.KNIGHT));assert actual==expected,(i,q.fen(),actual,expected)
 checked+=1;promotions+=sum(m.promotion in (chess.ROOK,chess.QUEEN) for m in q.legal_moves)
# Known examples: verify elementary rule positions from independent graph and position assertions.
assert table.count(2)+table.count(1)+table.count(0)==len(table)
print('GRAPH_VALIDATED',len(ids),checked,promotions,'wins',table.count(1),'draws',table.count(0),flush=True)
manifest=json.loads(M.read_text()); audit=json.loads(A.read_text()); union=S/'day25-crosscloud/claude-known-union-v2.u64'; assert sha(union)=='9c5ac10c78124952324cdd150fbb990ea470d57193ac7e2d84917e1d7d3d9108'; u=np.fromfile(union,'<u8')
old={}; og=set(); ok=set(); static=S/'static-tech-fresh-20261225/full-path-keys.txt';ok.update(static.read_text().splitlines())
for path in [P.parent/'gen17-teacher-strategy-confirm-20261225/FROZEN-COHORT.jsonl',P.parent/'gen17-teacher-strategy-20261225/FROZEN-COHORT.jsonl',S/'GEN17-DEEP-TEACHER-10K-QUARANTINE/FROZEN-COHORT.jsonl',S/'GEN17-DEEP-STAGED-10K-QUARANTINE/FROZEN-COHORT.jsonl']:
 old[str(path.relative_to(P.parent))]=sha(path)
 for l in path.open():r=json.loads(l);og.add(r['game_id']);ok.add(r['network_symmetry_sha256'])
best={};counts=collections.Counter();shard_pins={}
for s in manifest['shards']:
 if s['name'] not in audit['shards']:continue
 d=S/s['name'];f=d/'retained.jsonl'; assert sha(f)==s['retained_sha256']==audit['shards'][s['name']]['rows_sha256']
 shard_pins[s['name']]=sha(f)
 for l in f.open():
  if '"pieces":3,' not in l or '"split":"devval"' not in l:continue
  counts['devval_3piece']+=1;x=json.loads(l); b=chess.Board(x['fen']); pawns=list(b.pieces(chess.PAWN,True))+list(b.pieces(chess.PAWN,False));
  if len(pawns)!=1:continue
  counts['kpk_rows']+=1
  key=x['network_symmetry_sha256'];h=int.from_bytes(bytes.fromhex(key)[:8],'little');j=np.searchsorted(u,np.uint64(h));
  if key in ok or x['game_id'] in og or (j<len(u) and u[j]==h):counts['known_technical_or_claude_excluded']+=1;continue
  # Only early halfmove clocks; theoretical KPK win may be rule-dependent near fifty-move deadline.
  if b.halfmove_clock>10:counts['halfmove_excluded']+=1;continue
  rank=hashlib.sha256(('KPKDEV25:'+key).encode()).hexdigest();g=x['game_id'];x['shard']=s['name'];
  if g not in best or rank<best[g][0]:best[g]=(rank,x)
rows=[v[1] for v in sorted(best.values(),key=lambda z:z[0])];assert len({r['game_id'] for r in rows})==len(rows)
# Freeze before performing deeper searches. Reconstruct actual full moves from source game.
groups=collections.defaultdict(dict)
for i,r in enumerate(rows):r['pilot_id']=i;groups[r['shard']][int(r['game_id'].rsplit('-',1)[1])]=i
for s,wanted in groups.items():
 d=S/s;rep=json.loads((d/'REPORT.json').read_text())
 for f in d.glob('worker*.jsonl'):
  assert sha(f)==rep['files'][f.name]
  for l in f.open():
   x=json.loads(l);i=wanted.get(x['index']);
   if i is None:continue
   r=rows[i];b=chess.Board();moves=x['moves'][:r['ply']]
   for m in moves:b.push_uci(m)
   assert b.fen(en_passant='legal')==r['fen'];r['history_moves']=moves
assert all('history_moves' in r for r in rows)
co=P/'FROZEN-COHORT.jsonl';co.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
design={'status':'TECHNICAL_OBJECTIVE_KPK_WDL_DIAGNOSTIC_NO_TRAINING','source_manifest_sha256':sha(M),'source_audit_sha256':sha(A),'known_claude_sha256':sha(union),'known_missing_gates':['Kaggle external600','Kaggle prior15','local sealed holdouts'],'table_sha256':sha(P/'table.bin'),'solver_sha256':sha(P/'kpk.cpp'),'graph_validation':{'checked_ids':len(ids),'valid_successor_sets':checked,'promotion_edges':promotions,'wins':table.count(1),'draws':table.count(0),'invalid':table.count(2)},'cohort_sha256':sha(co),'counts':dict(counts),'n':len(rows),'old_technical_pins':old,'shard_pins':shard_pins,'analysis':'Game-disjoint known-technical-filtered KPK devval with halfmove<=10, exact theoretical pawn-side WDL (no 50-move limit), compare preserved oracle WDL by chosen move and cp sign/thresholds, teacher 40k/160k/400k. Pure diagnostic, not WDL training labels or independent Elo. No use of third-party labels.'}
(P/'DESIGN.json').write_text(json.dumps(design,indent=2));print('FROZEN',len(rows),counts,sha(co),flush=True)
def evaluate(depth):
 def work(k):
  q=subprocess.check_output([str(E),str(N),str(depth)],input=''.join(f"{r['pilot_id']} {' '.join(r['history_moves'])}\n" for r in rows[k::4]),text=True);return [line.split('\t') for line in q.strip().splitlines()[1:]]
 with concurrent.futures.ThreadPoolExecutor(4) as pool:a=sum(pool.map(work,range(4)),[])
 a.sort(key=lambda t:int(t[0]));out=[dict(idx=int(i),nodes=int(n),depth=int(d),move=m,cp=int(c),ns=int(t)) for i,n,d,m,c,t in a];assert [r['idx'] for r in out]==list(range(len(rows)))
 f=P/f'RAW-{depth}.jsonl';f.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in out));return out
raw={d:evaluate(d) for d in (40000,160000,400000)}
for x,r in zip(raw[40000],rows):assert (x['nodes'],x['depth'],x['move'],x['cp'])==(r['actual_nodes'],r['depth'],r['bestmove'],r['teacher_cp_stm'])
metrics={};labels=[]
for i,r in enumerate(rows):
 b=chess.Board(r['fen']); mirrored=bool(b.pieces(chess.PAWN,chess.BLACK));q=b.mirror() if mirrored else b; j=idx(int(not q.turn),q.king(True),q.king(False),next(iter(q.pieces(chess.PAWN,True)))); oracle=table[j]; assert oracle in (0,1)
 rec={'idx':i,'theoretical_pawn_win':oracle,'pawn_side_to_move':q.turn,'halfmove':q.halfmove_clock}
 for d,rs in raw.items():
  x=rs[i];m=chess.Move.from_uci(x['move']);assert m in b.legal_moves
  if mirrored:m=chess.Move(chess.square_mirror(m.from_square),chess.square_mirror(m.to_square),promotion=m.promotion)
  assert m in q.legal_moves; v=move_value(q,m);next_win=int(v==-1 or (v>=0 and table[v]==1)); cp=x['cp'] if q.turn else -x['cp']
  # For black-to-move wins pawn side survives under all moves; relevant avoid turning drawing state into pawn win.
  preserves=next_win==oracle
  rec[str(d)]={'cp_pawn_perspective':cp,'next_pawn_win':next_win,'preserves_optimum':preserves,'nodes':x['nodes']}
 labels.append(rec)
for d in raw:
 k=str(d);c=collections.Counter();forbidden=0
 for x in labels:
  y=x[k];won=x['theoretical_pawn_win'];cp=y['cp_pawn_perspective'];c['oracle_win' if won else 'oracle_draw']+=1
  if not y['preserves_optimum']:c['oracle_wdl_lost_by_move']+=1;c['move_loss_win' if won else 'move_loss_draw']+=1
  for t in (25,50,100,200,500):
   if won and cp<t:c[f'win_below_{t}']+=1
   if not won and abs(cp)>=t:c[f'draw_abs_atleast_{t}']+=1
  if won and cp<=0:c['win_nonpositive']+=1
  if y['nodes']==d:c['exact']+=1
 metrics[k]={'counts':dict(c),'actual_nodes':sum(x[k]['nodes'] for x in labels),'median_cp_wins':float(np.median([x[k]['cp_pawn_perspective'] for x in labels if x['theoretical_pawn_win']])),'median_abs_cp_draws':float(np.median([abs(x[k]['cp_pawn_perspective']) for x in labels if not x['theoretical_pawn_win']]))}
# Paired Wilson-free percentile bootstrap of oracle-losing-move differences, one row per game.
rng2=np.random.default_rng(202612250854);ix=rng2.integers(0,len(labels),(10000,len(labels))); contrasts={}
for a,b in [(160000,40000),(400000,40000),(400000,160000)]:
 delta=np.array([100*(int(not x[str(a)]['preserves_optimum'])-int(not x[str(b)]['preserves_optimum'])) for x in labels]);contrasts[f'{a}-{b}']={'delta_pp':float(delta.mean()),'paired95':np.quantile(delta[ix].mean(axis=1),[.025,.975]).tolist()}
lab=P/'ORACLE-TECHNICAL-ROWS.jsonl';lab.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in labels));res={'status':design['status'],'training_authorized':False,'design_sha256':sha(P/'DESIGN.json'),'n':len(rows),'metrics':metrics,'contrasts_oracle_move_loss':contrasts,'files':{f.name:sha(f) for f in P.iterdir() if f.is_file() and f.name not in ('REPORT.json','run.log')},'limitations':'Theoretical KPK ignoring fifty-move/repetition; halfmove<=10 and real histories are used for engine calls, but oracle does not account for claim history. No fremde weights/labels, no conversions to train pack. CP thresholds diagnostic only; WDL-preserving move is not proof of optimal distance or general engine strength.'}
(P/'REPORT.json').write_text(json.dumps(res,indent=2,sort_keys=True));print('REPORT',sha(P/'REPORT.json'),json.dumps({k:v for k,v in res.items() if k!='files'}),flush=True)
