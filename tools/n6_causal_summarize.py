#!/usr/bin/env python3
"""Aggregate completed causal replays, preserving censoring and repeated cases."""
import argparse, csv, json, statistics, collections
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--targets',required=True)
p.add_argument('--input',nargs='+',required=True,help='name=JSONL path')
p.add_argument('--output-dir',required=True)
a=p.parse_args()
def load(path):
 return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
key=lambda x:(x['role'],x['id'],x['budget'])
target={key(t):t for t in load(a.targets)}
out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
summary={}
with (out/'trials.csv').open('w',newline='') as f:
 fields=['experiment','role','id','budget','mask','natural_r','event','target_depth','child_index','prefix_nodes','reference','baseline_move','baseline_alpha','baseline_firstscore','baseline_spent','verified_prefix','first_completed','crossed_alpha','target_firstscore','target_firstspent','first_cost_ratio','new_ref_selected','new_final_move','new_final_depth','new_final_nodes','error']
 w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader()
 for inp in a.input:
  name,path=inp.split('=',1);rows=load(path)
  g=collections.defaultdict(list)
  for x in rows:
   g[(x['role'],x['budget'],x.get('mask',0))].append(x)
   y=dict(x,experiment=name,target_firstscore=x.get('target',{}).get('firstscore'),target_firstspent=x.get('target',{}).get('firstspent'),new_final_move=x.get('new_final',{}).get('move'),new_final_depth=x.get('new_final',{}).get('depth'),new_final_nodes=x.get('new_final',{}).get('nodes'))
   w.writerow(y)
  stat=[]
  for (role,budget,mask),v in sorted(g.items()):
   ok=[x for x in v if x['verified_prefix']]
   completed=[x for x in ok if x.get('first_completed') is True]
   cross=[x for x in completed if x['crossed_alpha']]
   stat.append(dict(role=role,budget=budget,mask=mask,n=len(v),verified=len(ok),completed=len(completed),censored=len(ok)-len(completed),crossed=len(cross),unique_fen=len({target[key(x)]['case']['fen'] for x in v}),crossed_unique_fen=len({target[key(x)]['case']['fen'] for x in cross}),median_cost_ratio=statistics.median(x['first_cost_ratio'] for x in completed) if completed else None,final_ref_selected=sum(x.get('new_ref_selected',False) for x in ok) if name=='same-budget' else None))
  summary[name]=dict(rows=len(rows),groups=stat)
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
