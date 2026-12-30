"""Actual already-protected +84cp claim root; bounded cold UCI diagnostics only."""
import json,re,subprocess,time,logging
from pathlib import Path
import chess,chess.engine,chess.syzygy
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();N=D.parents[1];H=N/'handover-g3';P=N.parent/'endgame/claimsafe-generator'
cfg=json.loads((H/'quarantine-gate-op3700.json').read_text());exe=H/cfg['engine']['path'];net=H/cfg['network']['path']
assert sha(exe)==cfg['engine']['sha256'] and sha(net)==cfg['network']['sha256']
logging.basicConfig(filename=D/'uci.log',filemode='w',level=logging.DEBUG)
g=next(json.loads(l) for l in (P/'games.jsonl').open() if json.loads(l)['game_id']==4200000003)
hist=g['prefix']+[m['uci'] for m in g['search']];rootply=81
def board_at(p):
 b=chess.Board(g['initial_fen'])
 for m in hist[:p]:b.push_uci(m)
 return b
root=board_at(rootply);assert root.turn==chess.BLACK and root.can_claim_threefold_repetition()
a=chess.Move.from_uci('e8e6');z=chess.Move.from_uci('e8h8');q=root.copy();q.push(a);assert q.is_repetition(3);assert z in root.legal_moves
keyset=set()
def keys(b,pv):
 q=b.copy();keyset.add(orbit(q).hex())
 for m in pv:
  if m not in q.legal_moves:break
  q.push(m);keyset.add(orbit(q).hex())
def static(b):
 s=subprocess.run([str(exe)],input=f'uci\nsetoption name EvalFile value {net}\nisready\nposition fen {b.fen()}\neval\nquit\n',text=True,capture_output=True,timeout=10)
 assert s.returncode==0
 m=re.search(r'info string eval (-?\d+) \(side to move, NNUE(?:\+classical)?\)',s.stdout);n=re.search(r'info string eval classical (-?\d+)',s.stdout);assert m and n,s.stdout
 return {'nnue_stm':int(m.group(1)),'classical_stm':int(n.group(1))}
def search(b,n,move=None):
 with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as eng:
  eng.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
  r=eng.play(b,chess.engine.Limit(nodes=n),root_moves=None if move is None else [move],info=chess.engine.INFO_ALL)
  actual,cp,depth,aligned=telemetry(r.info,r.move,n);assert r.move in b.legal_moves and (move is None or r.move==move)
  pv=r.info.get('pv',[]);keys(b,pv)
  return dict(bestmove=r.move.uci(),cp=cp,depth=depth,aligned=aligned,nodes=actual,pv=[m.uci() for m in pv])
start=time.monotonic();cases=[];base={}
for mode,b in [('full_history',root),('fen_only',chess.Board(root.fen()))]:
 for forced in ('free','e8e6','e8h8'):
  for n in (10000,20000,40000,100000,200000):
   r=search(b,n,None if forced=='free' else chess.Move.from_uci(forced));cases.append(dict(mode=mode,forced=forced,budget=n,**r))
for label,b in [('root',root),('repeat_child',root.copy()),('continue_child',root.copy())]:
 if label!='root':b.push(a if label=='repeat_child' else z)
 base[label]=dict(fen=b.fen(),repetition=b.is_repetition(3),static=static(b));keys(b,[])
# Actual original no-claim game path; recover white POV on each ply, replay all legal, TB only if available.
tb=chess.syzygy.open_tablebase(str(N.parent/'endgame/op3700-200/tb'))
replay=[]
b=chess.Board();prefix=len(g['prefix'])
for i,u in enumerate(hist):
 if i>=rootply:
  r=g['search'][i-prefix];row={'ply':i,'fen':b.fen(),'stm':'W' if b.turn else 'B','played':u,'original_score_stm':r['cp'],'original_aligned':r['aligned'],'pieces':len(b.piece_map()),'claim':b.can_claim_draw(),'white_cp':None if r['cp'] is None else r['cp']*(1 if b.turn else -1)}
  if len(b.piece_map())<=5:
   try:row['tb_wdl_stm']=tb.probe_wdl(b)
   except KeyError:pass
  replay.append(row)
 b.push_uci(u)
assert b.outcome(claim_draw=False).result()==g['result'];keys(b,[]);tb.close()
# Predeclared sparse replay every 8 plies, first large evaluation jump, first <=5-man state; no hindsight claim of causal turning point.
indices=set(range(rootply,len(hist),8))
for i,row in enumerate(replay):
 if row['white_cp'] is not None and row['white_cp']>=300:indices.add(row['ply']);break
for row in replay:
 if 'tb_wdl_stm' in row:indices.add(row['ply']);break
milestones=[]
for ply in sorted(indices):
 b=board_at(ply);r=search(b,100000);milestones.append(dict(ply=ply,stm='W' if b.turn else 'B',white_cp=r['cp']*(1 if b.turn else -1),**r))
out=dict(scope='EVAL_ONLY',rootply=rootply,game_id=g['game_id'],seed=g['seed'],natural_result=g['result'],natural_termination=b.outcome(claim_draw=False).termination.name if b.outcome(claim_draw=False) else g['termination'],root_history=hist[:rootply],positions=base,cases=cases,replay=replay,sparse_100k=milestones,wall_seconds=time.monotonic()-start,source_hashes={k:cfg[k]['sha256'] for k in ('engine','network')})
(D/'root-report.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');(D/'root-eval-only.hex').write_text(''.join(k+'\n' for k in sorted(keyset)))
print('CASES',len(cases),'REPLAY',len(replay),'MILESTONES',len(milestones),'KEYS',len(keyset),'WALL',out['wall_seconds'])
for r in cases:print(r['mode'],r['forced'],r['budget'],r['bestmove'],r['cp'],r['depth'])
print('STATIC',base)
