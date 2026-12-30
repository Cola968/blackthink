"""Read-only legal replay and practical game conversion/hold diagnostics."""
import collections,json,pathlib
import chess,numpy as np
from verify_night_selfplay import orbit,sha
r=pathlib.Path(__file__).parent;m=json.loads((r/'practical-manifest.json').read_text());starts={s['id']:s for s in m['starts']};assert len(starts)==72
keys=set();records={};stats=collections.defaultdict(collections.Counter);plies=0
for lane in (0,1):
 p=r/f'practical-lane{lane}.jsonl'
 if not p.exists():continue
 for line in p.open():
  g=json.loads(line);s=starts[g['start_id']];k=(s['id'],g['budget'])
  assert k not in records and g['scope']=='EVAL_ONLY' and g['start']==s['fen'] and g['attacker']==s['attacker'] and g['start_wdl']==s['wdl_reference']
  assert g['variant']=='BASE' and g['budget'] in (10000,20000,40000)
  b=chess.Board(g['start']);keys.add(orbit(b));z=stats[(s['name'],s['role'],g['budget'])]
  z['games']+=1;first=False;prev=None
  for i,move in enumerate(g['moves']):
   mv=b.parse_uci(move['uci']);assert mv in b.legal_moves and move['attacker_turn']==(b.turn==s['attacker']);b.push(mv);keys.add(orbit(b));plies+=1
   w=move['wdl_attacker'];z['oracle_positions']+=w is not None;z['total_positions']+=1
   if i+1<len(g['moves']):after=g['moves'][i+1]['wdl_attacker']
   else:after=g['final_wdl']
   if not first and move['attacker_turn'] and w is not None and after is not None and w>=s['wdl_reference'] and after<s['wdl_reference']:
    z['first_attacker_reference_drop']+=1;first=True
   if move['attacker_turn'] and w is not None:
    z['score_wdl_opp_sign_gt100']+= (w>0 and move['cp']<-100) or (w<0 and move['cp']>100)
    z['draw_abs_cp_ge100']+=w==0 and abs(move['cp'])>=100
  o=b.outcome(claim_draw=False)
  if o:assert g['result']==o.result()
  elif g['termination']=='DEFENDER_LEGAL_DRAW_CLAIM':assert b.turn!=s['attacker'] and b.can_claim_draw() and g['result']=='1/2-1/2'
  else:assert g['result'] is None and g['termination']=='ply-cap'
  won=g['result']==('1-0' if s['attacker'] else '0-1');assert won==g['attacker_win']
  lost=g['result']==('0-1' if s['attacker'] else '1-0')
  z['won']+=won;z['draw']+=g['result']=='1/2-1/2';z['lost']+=lost;z['unresolved']+=g['result'] is None;z['nodes']+=g['nodes'];z['search_ms']+=round(g['search_seconds']*1000)
  records[k]=g
for s in starts.values():keys.add(orbit(chess.Board(s['fen'])))
out=r/'practical-eval-only-orbits.hex';out.write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
report={'scope':'EVAL_ONLY; never training','status':'COMPLETE' if len(records)==216 else 'PARTIAL','games':len(records),'legal_plies':plies,'manifest_sha':sha(r/'practical-manifest.json'),'lane_sha':{str(l):sha(r/f'practical-lane{l}.jsonl') for l in (0,1) if (r/f'practical-lane{l}.jsonl').exists()},'eval_keys':len(keys),'eval_keys_sha':sha(out),'stats':{'|'.join(map(str,k)):dict(v) for k,v in sorted(stats.items())},'limitations':'Score/WDL comparison uses searched score, not static NNUE; sign contradictions can be bound/scale issues, not proof of NNUE error. Draw loss to imperfect defender is not oracle optimality; unresolved not counted as hold.'}
(r/'practical-verified.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
