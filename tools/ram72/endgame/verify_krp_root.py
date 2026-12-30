"""Independent legal replay of exact KRP/KR root-depth hypothesis."""
import collections,json,pathlib
import chess,numpy as np
from verify_night_selfplay import orbit,sha
r=pathlib.Path(__file__).parent;m=json.loads((r/'krp-root-manifest.json').read_text());starts={s['id']:s for s in m['starts']};assert len(starts)==24
keys=set();records={};plies=0;stats=collections.defaultdict(collections.Counter)
p=r/'krp-root-games.jsonl'
for line in p.open():
 g=json.loads(line);s=starts[g['start_id']];k=(s['id'],g['variant'])
 assert k not in records and g['scope']=='EVAL_ONLY' and g['start']==s['fen'] and g['attacker']==s['attacker'] and g['start_wdl']==s['wdl_reference']
 assert g['variant'] in ('ROOT_KEEP','BASE') and g['budget']==20000
 b=chess.Board(g['start']);keys.add(orbit(b))
 dropped=False
 for i,move in enumerate(g['moves']):
  mv=b.parse_uci(move['uci']);assert mv in b.legal_moves and move['attacker_turn']==(b.turn==s['attacker']);b.push(mv);keys.add(orbit(b));plies+=1
  after=g['moves'][i+1]['wdl_attacker'] if i+1<len(g['moves']) else g['final_wdl']
  if move['attacker_turn'] and move['wdl_attacker'] is not None and after is not None and move['wdl_attacker']>=s['wdl_reference'] and after<s['wdl_reference']:dropped=True
 o=b.outcome(claim_draw=False)
 if o:assert g['result']==o.result()
 elif g['termination']=='DEFENDER_LEGAL_DRAW_CLAIM':assert b.turn!=s['attacker'] and b.can_claim_draw() and g['result']=='1/2-1/2'
 else:assert g['result'] is None and g['termination']=='ply-cap'
 won=g['result']==('1-0' if s['attacker'] else '0-1');assert won==g['attacker_win']
 z=stats[(s['role'],g['variant'])];z['games']+=1;z['wins']+=won;z['draw']+=g['result']=='1/2-1/2';z['lost']+=g['result']==('0-1' if s['attacker'] else '1-0');z['unresolved']+=g['result'] is None;z['first_own_wdl_drop']+=dropped;z['nodes']+=g['nodes'];z['search_ms']+=round(g['search_seconds']*1000)
 records[k]=g
rng=np.random.default_rng(20261230);contrasts={}
for role in ('WIN_CONVERSION','WEAK_SIDE_DRAW_HOLD'):
 delta=[]
 for s in starts.values():
  if s['role']!=role or not all((s['id'],v) in records for v in ('BASE','ROOT_KEEP')):continue
  def success(g):return g['attacker_win'] if role=='WIN_CONVERSION' else g['result']=='1/2-1/2' or g['attacker_win']
  delta.append(int(success(records[(s['id'],'ROOT_KEEP')]))-int(success(records[(s['id'],'BASE')])))
 a=np.array(delta)
 if len(a):contrasts[role]={'pairs':len(a),'delta_pp':100*a.mean(),'ci_pp':(100*np.quantile(a[rng.integers(0,len(a),(20000,len(a)))].mean(axis=1),[.025,.975])).tolist()}
for s in starts.values():keys.add(orbit(chess.Board(s['fen'])))
out=r/'krp-root-eval-only-orbits.hex';out.write_text(''.join(k.hex()+'\n' for k in sorted(keys)))
probe=json.loads((r/'krp-root-probe.json').read_text());assert probe['status']=='PASS_OFF_PARITY' and probe['parity_n']==8
report={'scope':'EVAL_ONLY; never training','status':'COMPLETE' if len(records)==48 else 'PARTIAL','games':len(records),'legal_plies':plies,'manifest_sha':sha(r/'krp-root-manifest.json'),'ledger_sha':sha(p),'eval_keys':len(keys),'eval_keys_sha':sha(out),'paired_contrasts':contrasts,'stats':{'|'.join(k):dict(v) for k,v in sorted(stats.items())},'known_critical_separate':{'events':len(probe['known_critical'])//2,'preserve_BASE':sum(x['on']==0 and x['after_wdl']==2 for x in probe['known_critical']),'preserve_ROOT_KEEP':sum(x['on']==1 and x['after_wdl']==2 for x in probe['known_critical'])}}
(r/'krp-root-verified.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report,indent=2))
