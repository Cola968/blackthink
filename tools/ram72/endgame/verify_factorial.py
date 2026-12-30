"""Read-only independent replay/statistics for geometry factorial."""
import collections,json,pathlib
import chess,numpy as np
from verify_night_selfplay import orbit,sha
r=pathlib.Path(__file__).parent;m=json.loads((r/'factorial-manifest.json').read_text());starts={s['id']:s for s in m['starts']};assert len(starts)==40
keys=set();records={};plies=0
for lane in (0,1):
 p=r/f'factorial-lane{lane}.jsonl'
 if not p.exists():continue
 for line in p.open():
  g=json.loads(line);s=starts[g['start_id']];k=(s['id'],g['variant'])
  assert k not in records and g['scope']=='EVAL_ONLY' and g['start']==s['fen'] and g['attacker']==s['attacker'] and g['start_wdl']==2
  assert g['variant'] in ('BASE','CORNER','KING','BOTH') and g['budget']==20000
  b=chess.Board(g['start']);keys.add(orbit(b))
  for move in g['moves']:
   mv=b.parse_uci(move['uci']);assert mv in b.legal_moves;b.push(mv);keys.add(orbit(b));plies+=1
  o=b.outcome(claim_draw=False)
  if o:assert g['result']==o.result()
  elif g['termination']=='DEFENDER_LEGAL_DRAW_CLAIM':assert b.turn!=s['attacker'] and b.can_claim_draw() and g['result']=='1/2-1/2'
  else:assert g['result'] is None and g['termination']=='ply-cap'
  won=g['result']==('1-0' if s['attacker'] else '0-1');assert won==g['attacker_win']
  records[k]=g
rng=np.random.default_rng(20261230);stats={};matrix={};complete=[s for s in starts.values() if all((s['id'],v) in records for v in ('BASE','CORNER','KING','BOTH'))]
for v in ('BASE','CORNER','KING','BOTH'):
 g=[records[(s['id'],v)] for s in complete];w=np.array([int(x['attacker_win']) for x in g]);matrix[v]=w
 stats[v]={'games':len(g),'wins':int(w.sum()),'nodes':sum(x['nodes'] for x in g),'search_seconds':sum(x['search_seconds'] for x in g),'unresolved':sum(x['result'] is None for x in g)}
contrasts={}
for label,a in [('CORNER-BASE',matrix['CORNER']-matrix['BASE']),('KING-BASE',matrix['KING']-matrix['BASE']),('BOTH-CORNER',matrix['BOTH']-matrix['CORNER']),('BOTH-KING',matrix['BOTH']-matrix['KING']),('BOTH-BASE',matrix['BOTH']-matrix['BASE']),('INTERACTION',matrix['BOTH']-matrix['CORNER']-matrix['KING']+matrix['BASE'])]:
 if len(a):contrasts[label]={'delta_pp':100*a.mean(),'ci_pp':(100*np.quantile(a[rng.integers(0,len(a),(20000,len(a)))].mean(axis=1),[.025,.975])).tolist()}
for s in starts.values():keys.add(orbit(chess.Board(s['fen'])))
out=r/'factorial-eval-only-orbits.hex';out.write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
report={'scope':'EVAL_ONLY; never training','status':'COMPLETE' if len(records)==160 else 'PARTIAL','games':len(records),'legal_plies':plies,'manifest_sha':sha(r/'factorial-manifest.json'),'lane_sha':{str(l):sha(r/f'factorial-lane{l}.jsonl') for l in (0,1) if (r/f'factorial-lane{l}.jsonl').exists()},'eval_keys':len(keys),'eval_keys_sha':sha(out),'variants':stats,'paired_contrasts':contrasts}
(r/'factorial-verified.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
