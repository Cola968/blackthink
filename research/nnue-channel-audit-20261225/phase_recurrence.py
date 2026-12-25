import json,numpy as np
from pathlib import Path
out={};sets={}
for name,folder in [('old','gen17-teacher-strategy-20261225'),('new','gen17-teacher-strategy-confirm-20261225')]:
 rows=[json.loads(l)for l in (Path('../..')/folder/'FROZEN-COHORT.jsonl').open()]
 a=np.fromfile(f'{name}-acc.i16',dtype='<i2').reshape(len(rows),2,512)
 phase=np.array([r['phase'] for r in rows]);sets[name]={}
 for k in sorted(set(phase)):
  sets[name][k]=(a[phase==k]>0).reshape(-1,512).mean(axis=0)
for k in sets['old']:
 a,b=sets['old'][k],sets['new'][k]
 out[k]={'never_positive_old':int((a==0).sum()),'never_positive_new':int((b==0).sum()),'never_positive_both':int(((a==0)&(b==0)).sum()),'active_rate_pearson':float(np.corrcoef(a,b)[0,1])}
Path('PHASE-RECURRENCE.json').write_text(json.dumps(out,indent=2)+'\n')
