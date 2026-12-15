import json
from summarize import P, runs, suite, gross
data=json.loads((P/'pure-summary.json').read_text())
pending={}
common={}
for r in data['common_errors']:
 i=r['idx'];modes={}
 for a,rows in runs.items():
  if a.startswith(('rfp','main')):modes[a]=rows[i]['move']
 for n in ('256','512'):
  for m in r['root'][n]['d3']['top']:modes['pure'+n+':'+m]=m
 states={m:gross(i,m) for m in set(modes.values())}
 common[i]={'moves':modes,'official_gross':states}
 for a,m in modes.items():
  if states[m] is None:pending.setdefault((i,m),{'idx':i,'fen':suite[i]['fen'],'reference_cp':suite[i]['ref'],'move':m,'arms':[]})['arms'].append(a)
(P/'common-priority-pending.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in pending.values()))
(P/'common-priority-summary.json').write_text(json.dumps(common,indent=2)+'\n')
