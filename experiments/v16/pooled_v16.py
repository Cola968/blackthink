import json,math,random,statistics
from pathlib import Path
root=Path(__file__).parent
names=['V16-badlmr-vs-V16-base-search-time.json','V16-badlmr-vs-V16-base-search-replication.json']
sets=[];allgames=[]; seen=set()
for fn in names:
 g=json.loads((root/fn).read_text())['games'];allgames.extend(g);p=[]
 for i in sorted(set(x['pair'] for x in g)):
  assert i not in seen;seen.add(i)
  v=[x['candidate_score'] for x in g if x['pair']==i]
  if len(v)==2 and None not in v:p.append(sum(v)/2)
 sets.append(p)
flat=sum(sets,[]); rng=random.Random(931); n=len(flat)
def elo(p):return 400*math.log10(p/(1-p)) if 0<p<1 else None
mean=statistics.mean(flat); draws=sorted(sum(sum(rng.choices(p,k=len(p))) for p in sets)/n for _ in range(30000)); vals=[x['candidate_score'] for x in allgames]
r={'games':len(allgames),'WDL':[vals.count(x) for x in [1,.5,0]],'unfinished':vals.count(None),'complete_pairs':n,'pair_score':mean,'elo':elo(mean),'ci95_bootstrap':[elo(draws[749]),elo(draws[29249])],'all_game_score_bounds':[sum(x for x in vals if x is not None)/len(vals),(sum(x for x in vals if x is not None)+vals.count(None))/len(vals)],'note':'Exploratory pooled stratified bootstrap; extra run decided after first screen. Fixed-node results excluded; no formal acceptance.'}
(root/'pooled_v16.json').write_text(json.dumps(r,indent=2)); print(r)
