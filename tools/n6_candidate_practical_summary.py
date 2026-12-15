#!/usr/bin/env python3
"""Compare exact historical reference moves; not a gross-error judge."""
import argparse,collections,json,statistics
from pathlib import Path
from n6_candidate_screen import read
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--manifest',required=True);p.add_argument('--archived',required=True)
p.add_argument('--screen',nargs='+',required=True);p.add_argument('--output',required=True)
a=p.parse_args()
cases={x['id']:x for x in read(a.manifest)}
archive=read(a.archived)
b={(x['id'],x['budget']):x for x in archive if x['arm']=='base'}
old={(x['id'],x['budget']):x for x in archive if x['arm']=='badcap2'}
fresh=[x for f in a.screen for x in read(f)]
for x in fresh:
 if x['arm']=='badcap2' and (x['id'],x['budget']) in old:
  z=old[x['id'],x['budget']]
  assert all(x[k]==z[k] for k in ('move','depth')), (x,z)
groups=collections.defaultdict(list);seen=set()
for x in fresh+archive:
 k=(x['arm'],x['id'],x['budget'])
 if k in seen:continue
 seen.add(k);g=(x['arm'],x['budget'],cases[x['id']]['role']);groups[g].append(x)
result=[]
for (arm,budget,role),rows in sorted(groups.items()):
 base=[b[x['id'],x['budget']] for x in rows]
 ref=[cases[x['id']]['ref'] for x in rows]
 correct=[x['move']==r for x,r in zip(rows,ref)]
 bc=[x['move']==r for x,r in zip(base,ref)]
 result.append(dict(arm=arm,budget=budget,role=role,n=len(rows),reference=sum(correct),baseline=sum(bc),gained=sum(c and not d for c,d in zip(correct,bc)),lost=sum(d and not c for c,d in zip(correct,bc)),changed=sum(x['move']!=z['move'] for x,z in zip(rows,base)),median_depth=statistics.median(x['depth'] for x in rows),unique_fen=len({cases[x['id']]['fen'] for x in rows})))
Path(a.output).write_text(json.dumps(result,indent=2)+'\n')
for x in result:print(x['arm'],x['budget'],x['role'],x['n'],x['reference'],x['baseline'],x['gained'],x['lost'])
