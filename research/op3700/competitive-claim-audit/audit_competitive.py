"""Frozen G3 UCI read-only legal-claim probes, existing protected roots only."""
import hashlib,json,time
from pathlib import Path
import chess,chess.engine,logging
from verify_night_selfplay import sha,orbit
from produce_night_selfplay import telemetry
D=Path(__file__).resolve().parent
logging.basicConfig(filename=D/"uci-history.log",filemode="w",level=logging.DEBUG)
N=D.parents[1];H=N/'handover-g3';P=N.parent/'endgame/claimsafe-generator'
cfg=json.loads((H/'quarantine-gate-op3700.json').read_text())
for k in ('engine','network'):assert sha(H/cfg[k]['path'])==cfg[k]['sha256']
protected=set((P/'eval-only-orbits.hex').read_text().splitlines())
cases=[];keys=set();start=time.monotonic()
for line in (P/'games.jsonl').open():
 g=json.loads(line)
 if g['result']=='1/2-1/2' or not g['claims']:continue
 winner='W' if g['result']=='1-0' else 'B';moves=g['prefix']+[m['uci'] for m in g['search']]
 # Fixed first witness of each rule type and actual side category.
 seen=set()
 for e in g['claims']:
  for kind in e['witnesses']:
   role='winner' if e['side']==winner else 'loser';tag=(role,kind)
   if tag in seen:continue
   seen.add(tag);b=chess.Board(g['initial_fen'])
   for u in moves[:e['ply']]:b.push_uci(u)
   assert b.fen()==e['fen'] and b.outcome(claim_draw=False) is None
   key=orbit(b).hex();assert key in protected;keys.add(key)
   q=dict(gid=g['game_id'],seed=g['seed'],budget=g['budget'],ply=e['ply'],role=role,rule=kind,history_witness=e['witnesses'][kind],natural_result=g['result'],root_fen=b.fen(),full_history=list(moves[:e['ply']]),variants=[])
   for mode,board in [('full_history',b),('fen_only',chess.Board(b.fen()))]:
    with chess.engine.SimpleEngine.popen_uci([str(H/cfg['engine']['path'])],timeout=20) as eng:
     eng.configure({'EvalFile':str(H/cfg['network']['path']),'Threads':1,'Hash':64})
     ans=eng.play(board,chess.engine.Limit(nodes=g['budget']),info=chess.engine.INFO_ALL)
     n,cp,dep,aligned=telemetry(ans.info,ans.move,g['budget']);assert ans.move in board.legal_moves
     child=board.copy();child.push(ans.move)
     q['variants'].append(dict(mode=mode,bestmove=ans.move.uci(),score=cp,depth=dep,aligned=aligned,nodes=n,legal_claim_before=board.can_claim_draw(),current_threefold=board.is_repetition(3),current_fifty=board.is_fifty_moves(),prospective_threefold=board.can_claim_threefold_repetition(),prospective_fifty=board.can_claim_fifty_moves(),chosen_move_is_witness=ans.move.uci()==e['witnesses'][kind],child_threefold=child.is_repetition(3),child_fifty=child.is_fifty_moves(),child_auto=(child.outcome(claim_draw=False).termination.name if child.outcome(claim_draw=False) else None)))
   cases.append(q)
out={'scope':'EVAL_ONLY','engine_sha256':cfg['engine']['sha256'],'network_sha256':cfg['network']['sha256'],'case_count':len(cases),'searches':len(cases)*2,'wall_seconds':time.monotonic()-start,'cases':cases,'new_eval_keys':0}
(D/'report.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');(D/'eval-only-orbits.hex').write_text(''.join(k+'\n' for k in sorted(keys)))
print(json.dumps({k:v for k,v in out.items() if k!='cases'},indent=2))
for q in cases:print(q['gid'],q['role'],q['rule'],q['history_witness'],[(x['mode'],x['bestmove'],x['score'],x['legal_claim_before'],x['child_threefold'],x['child_fifty']) for x in q['variants']])
