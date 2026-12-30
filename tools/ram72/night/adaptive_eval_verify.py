"""Independent audit of frozen EVAL-only adaptive pilot; post-hoc mate-code decomposition."""
import pathlib,json,hashlib,collections,statistics,math
import numpy as np,chess
from verify_night_selfplay import orbit,sha
from adaptive_eval_pilot import adaptive
p=pathlib.Path(__file__).parent/'adaptive-eval-pilot-20261230'
m=json.loads((p/'manifest.json').read_text());mh=sha(p/'manifest.json')
assert mh=='89a0bd8a6ea679f44f0db9989ff4b24572655c692a4e467e65210164dc51679b'
starts={x['game_id']:x for x in m['starts']};assert len(starts)==256 and len({x['feature_orbit'] for x in starts.values()})==256
report={'scope':'EVAL_ONLY','manifest_sha':mh,'mate_bound':31744,'original_policy_gate':'NO_POLICY_PASSED','posthoc':'Do not retrospectively promote a policy. Mate-score transition and finite CP metrics are separate; report exploratory non-mate and alignment conditioned estimates.'}
for s in ('tune','verify'):
 r=json.loads((p/s/'receipt.json').read_text());assert r['manifest_sha256']==mh and r['status']=='EVAL_ONLY_COMPLETE' and sha(p/s/'queries.jsonl')==r['queries_sha256']
 rows=[json.loads(l) for l in (p/s/'queries.jsonl').open()];assert len(rows)==128
 assert {x['gid'] for x in rows}=={g for g,v in starts.items() if v['split']==s}
 count=0;nodes=0
 for z in rows:
  start=starts[z['gid']];b=chess.Board()
  for k in start['history']:b.push(b.parse_uci(k));count+=1
  assert b.fen(en_passant='fen')==start['fen'] and orbit(b).hex()==z['orbit']
  for d,x in z['results'].items():
   assert x['budget']==int(d) and 0<x['nodes']<=int(d)+max(64,int(d)//100) and b.parse_uci(x['played']) in b.legal_moves and x['aligned']==(x['completed']==x['played'])
   nodes+=x['nodes']
 assert nodes==r['actual_nodes']
 def metric(depth):
  stats=collections.defaultdict(list);mc=collections.Counter();coverage=0
  for z in rows:
   x=z['results'][str(depth)];y=z['results']['200000']
   if not (x['aligned'] and y['aligned'] and x['depth']>0 and y['depth']>0):continue
   coverage+=1;xm,ym=abs(x['cp'])>=31744,abs(y['cp'])>=31744
   mc[(xm,ym)]+=1
   if xm or ym:continue
   v=abs(x['cp']-y['cp']);stats['ALL'].append(v);stats[z['category']].append(v)
  return {'aligned_pairs':coverage,'mate_transitions':{str(k):v for k,v in mc.items()},'finite_cp_mae':{k:{'n':len(v),'mae':statistics.mean(v),'median':statistics.median(v)} for k,v in stats.items()}}
 data={str(d):metric(d) for d in [5000,10000,20000,40000,100000]}
 report[s]={'actual_nodes':nodes,'wall_seconds':r['wall_seconds'],'legal_history_plies':count,'fixed_budget_diagnostics':data}
 if s=='tune':
  hard=('pawn','rook_pawn_rook','other_rook','minor','defensive_proxy','advantage')
  grid=[]
  for t in (20,40,80):
   for cls in ((),hard):
    vals=[adaptive(z['results'],z['category'],t,cls) for z in rows]
    grid.append({'threshold':t,'hard_classes':cls,'mean_actual_nodes':statistics.mean(n for _,n in vals),'original_usable_coverage':sum(q['usable'] and z['results']['200000']['usable'] for (q,n),z in zip(vals,rows))/len(rows)})
  report[s]['policy_grid']=grid
(p/'independent-audit.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps(report,indent=2))
