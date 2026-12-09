import os,json,statistics,random,subprocess,re,sys
from pathlib import Path
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
depth=int(sys.argv[1]) if len(sys.argv)>1 else 9
reps=int(sys.argv[2]) if len(sys.argv)>2 else 8
variants={'base':'v14combo/blackthink','ray':'v16ray/blackthink','check':'v16check/blackthink','combo':'v16combo/blackthink','q':'v16q/blackthink'}
if len(sys.argv)>3: variants={k:v for k,v in variants.items() if k in sys.argv[3:]}
rng=random.Random(1616);ref=None;rows=[]
for i in range(reps):
 order=list(variants);rng.shuffle(order)
 for k in order:
  s=subprocess.check_output([variants[k],'bench',str(depth),'N2.bnn'],text=True)
  identity=s.split('Time (ms):')[0]
  if ref is None:ref=identity
  assert identity==ref,(k,depth,identity,ref)
  rows.append({'repeat':i,'variant':k,'nps':int(re.search(r'NPS: (\d+)',s)[1]),'nodes':int(re.search(r'Nodes searched: (\d+)',s)[1])})
 print(i+1,flush=True)
summary={k:statistics.median(r['nps'] for r in rows if r['variant']==k) for k in variants}
print(summary,flush=True)
Path(f'benchmark_v16_d{depth}.json').write_text(json.dumps({'identical_results':True,'summary':summary,'rows':rows},indent=2))
