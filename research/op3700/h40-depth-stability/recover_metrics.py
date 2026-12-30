"""Offline recovery of completed metrics; no engine calls, no raw mutation."""
import collections,json,pathlib,numpy as np
from run import R,F,BUDGETS,CAP,metrics,sha
assert not(R/'result.json').exists()
t=json.loads((R/'terminal.json').read_text());assert sha(R/'terminal.json')=='24fc71ad9469a492a6c72d4793b208499722869b1320f148e2f4bddc170a9538' and t['codes']==[0,0]and t['failure']is None
for name,h in t['files'].items():assert sha(R/name)==h
rows=json.loads((F/'manifest.json').read_text());res=collections.defaultdict(dict);nodes=0
for cpu in (4,5):
 for l in(R/f'worker-{cpu}.jsonl').open():
  x=json.loads(l)
  if x['event']=='terminal':nodes+=x['nodes']
  else:
   assert x['budget']not in res[x['index']];res[x['index']][x['budget']]=x
assert len(res)==128 and all(set(x)==set(BUDGETS)for x in res.values())and nodes==sum(x['nodes']for r in res.values()for x in r.values())and nodes<=CAP
for i,r in enumerate(rows):
 q=res[i][40000];assert q['exact']and q['aligned']and q['kind']=='cp'and (q['score'],q['depth'],q['played'],q['pv_count'])==(r['new_cp'],r['h40_depth'],r['h40_bestmove'],r['h40_pv_count'])
x=dict(status='COMPLETE_EVAL_ONLY_REFERENCE_PROXY',actual_native_nodes=nodes,queries=768,h40_exact_40k_parity=128,**metrics(rows,res))
def native(o):
 if isinstance(o,np.generic):return o.item()
 raise TypeError(type(o).__name__)
with(R/'result.json').open('x')as f:f.write(json.dumps(x,sort_keys=True,indent=2,default=native)+'\n')
print(sha(R/'result.json'))

