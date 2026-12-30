"""Read-only independent replay/statistics for fixed material confirmation."""
import argparse,collections,hashlib,json,pathlib
import chess,numpy as np
from verify_night_selfplay import orbit,sha
r=pathlib.Path(__file__).parent
m=json.loads((r/'manifest.json').read_text());starts={s['id']:s for s in m['starts']};assert len(starts)==240
keys=set();records={};counts=collections.Counter();plies=0
for lane in (0,1):
 p=r/f'lane{lane}.jsonl'
 if not p.exists():continue
 for line in p.open():
  g=json.loads(line);s=starts[g['start_id']];k=(s['id'],g['budget'],g['variant'])
  assert k not in records and g['scope']=='EVAL_ONLY' and g['start']==s['fen'] and g['attacker']==s['attacker'] and g['start_wdl']==2
  assert g['variant'] in ('BASE','GUIDE') and g['budget'] in (10000,20000)
  b=chess.Board(g['start']);keys.add(orbit(b))
  for move in g['moves']:
   mv=b.parse_uci(move['uci']);assert mv in b.legal_moves;b.push(mv);keys.add(orbit(b));plies+=1
  o=b.outcome(claim_draw=False)
  if o:assert g['result']==o.result()
  elif g['termination']=='DEFENDER_LEGAL_DRAW_CLAIM':assert b.turn!=s['attacker'] and b.can_claim_draw() and g['result']=='1/2-1/2'
  else:assert g['result'] is None and g['termination']=='ply-cap'
  won=g['result']==('1-0' if s['attacker'] else '0-1');assert won==g['attacker_win']
  records[k]=g
rng=np.random.default_rng(20261230);stats={}
for mat in ('KBN-K','KBB-K'):
 for n in (10000,20000):
  pairs=[(records[(s['id'],n,'BASE')],records[(s['id'],n,'GUIDE')]) for s in starts.values() if s['name']==mat and all((s['id'],n,v) in records for v in ('BASE','GUIDE'))]
  if not pairs:continue
  base,guide=zip(*pairs);delta=np.array([int(y['attacker_win'])-int(x['attacker_win']) for x,y in pairs]);ci=np.quantile(delta[rng.integers(0,len(delta),(20000,len(delta)))].mean(axis=1),[.025,.975])
  stats[f'{mat}:{n}']={'pairs':len(pairs),'wins_base':sum(x['attacker_win'] for x in base),'wins_guide':sum(x['attacker_win'] for x in guide),'delta_pp':100*delta.mean(),'paired_ci_pp':(100*ci).tolist(),'nodes_base':sum(x['nodes'] for x in base),'nodes_guide':sum(x['nodes'] for x in guide),'seconds_base':sum(x['search_seconds'] for x in base),'seconds_guide':sum(x['search_seconds'] for x in guide),'unresolved_base':sum(x['result'] is None for x in base),'unresolved_guide':sum(x['result'] is None for x in guide)}
for s in starts.values():keys.add(orbit(chess.Board(s['fen'])))
out=r/'eval-only-orbits.hex';out.write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
report={'scope':'EVAL_ONLY; never training','status':'COMPLETE' if len(records)==960 else 'PARTIAL','games':len(records),'legal_plies':plies,'manifest_sha':sha(r/'manifest.json'),'lane_sha':{str(l):sha(r/f'lane{l}.jsonl') for l in (0,1) if (r/f'lane{l}.jsonl').exists()},'eval_keys':len(keys),'eval_keys_sha':sha(out),'pairs':stats}
(r/'verified.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
