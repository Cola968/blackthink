"""Follow-up actual e8d8 and predeclared transition interval 140–165, no game play."""
import json,re,time,logging
from pathlib import Path
import chess,chess.engine
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).parent.resolve();N=D.parents[1];H=N/'handover-g3';P=N.parent/'endgame/claimsafe-generator'
cfg=json.loads((H/'quarantine-gate-op3700.json').read_text());exe=H/cfg['engine']['path'];net=H/cfg['network']['path']
assert sha(exe)==cfg['engine']['sha256'] and sha(net)==cfg['network']['sha256']
logging.basicConfig(filename=D/'uci-transition.log',filemode='w',level=logging.DEBUG)
g=next(json.loads(l) for l in (P/'games.jsonl').open() if json.loads(l)['game_id']==4200000003);hist=g['prefix']+[m['uci'] for m in g['search']]
keys=set();start=time.monotonic()
def b_at(p):
 b=chess.Board()
 for u in hist[:p]:b.push_uci(u)
 return b
def run(b,n,forced=None):
 with chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as e:
  e.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
  r=e.play(b,chess.engine.Limit(nodes=n),root_moves=None if forced is None else [chess.Move.from_uci(forced)],info=chess.engine.INFO_ALL);actual,cp,dep,aligned=telemetry(r.info,r.move,n)
  assert r.move in b.legal_moves and (forced is None or r.move.uci()==forced)
  q=b.copy();pv=r.info.get('pv',[]);keys.add(orbit(b).hex())
  for m in pv:
   if not m in q.legal_moves:break
   q.push(m);keys.add(orbit(q).hex())
  return dict(cp=cp,white_cp=cp*(1 if b.turn else -1),nodes=actual,depth=dep,aligned=aligned,bestmove=r.move.uci(),pv=[m.uci() for m in pv])
root=b_at(81);assert hist[81]=='e8d8';actual=[]
for n in (10000,20000,40000,100000,200000):
 for mode,b in [('full_history',root),('fen_only',chess.Board(root.fen()))]:
  actual.append(dict(budget=n,mode=mode,**run(b,n,'e8d8')))
replay=[]
# Exact full history, preselected 140..165 both sides at 100k. If best differs,
# force original at same fixed budget; estimate move regret, not proof.
for p in range(140,166):
 b=b_at(p);free=run(b,100000);forced=free if free['bestmove']==hist[p] else run(b,100000,hist[p])
 replay.append(dict(ply=p,stm='W' if b.turn else 'B',actual=hist[p],claim=b.can_claim_draw(),free=free,forced_actual=forced,estimated_regret_cp=free['cp']-forced['cp']))
out={'scope':'EVAL_ONLY','root_pieces':len(root.piece_map()),'actual_played_e8d8':actual,'transition':replay,'wall_seconds':time.monotonic()-start,'keys':len(keys)}
(D/'transition-report.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');(D/'transition-eval-only.hex').write_text(''.join(k+'\n' for k in sorted(keys)))
print('ACTUAL',[(r['mode'],r['budget'],r['cp']) for r in actual]);print('TRANSITION',[(r['ply'],r['stm'],r['actual'],r['free']['white_cp'],r['forced_actual']['white_cp'],r['estimated_regret_cp'],r['claim']) for r in replay]);print('KEYS',len(keys),'WALL',out['wall_seconds'])
