import csv,json,pathlib,collections
P=pathlib.Path(__file__).parent
def read_jsonl(path):return [json.loads(x) for x in path.read_text().splitlines() if x]
suite={x['idx']:x for x in read_jsonl(P/'suite.jsonl')}
cache={}
def put(i,m,g):
 k=(i,m)
 if k in cache: assert cache[k]==g,(k,cache[k],g)
 cache[k]=g
for i,x in suite.items():
 for key in ('base','known'):
  r=x[key];put(i,r['move'],r['gross'])
for x in read_jsonl(P/'official-new-source.jsonl'):
 i=x['index'];s=suite[i]
 assert x['fen']==s['fen'] and x['reference_cp']==s['ref'],i
 put(i,x['old_move'],x['old_gross'])
 put(i,x['new_move'],x['new_gross'])
def gross(i,m):
 if suite[i]['ref'] < -150: return False
 return cache.get((i,m))
def read(p):
 return {int(x['idx']):x for x in csv.DictReader(p.open(),delimiter='\t')}
runs={p.stem:read(p) for p in (P/'runs').glob('*.tsv')}
summary={}
pending={}
for name,rows in sorted(runs.items()):
 primary='base256' if name.endswith('256') or name.startswith('self256') else 'base512'
 if name.startswith('base'): primary=name
 b=runs[primary]
 match=[i for i in rows if i in b and rows[i]['move']==b[i]['move']]
 parity=[i for i in rows if i in b and all(rows[i][k]==b[i][k] for k in ('move','depth','score','nodes'))]
 actual=[(i,r['move'],gross(i,r['move'])) for i,r in rows.items()]
 saved=[i for i,m,g in actual if g is False and suite[i]['base' if primary=='base512' else 'known']['gross']]
 new=[i for i,m,g in actual if g is True and not suite[i]['base' if primary=='base512' else 'known']['gross']]
 unk=[(i,m) for i,m,g in actual if g is None]
 known_gross=sum(g is True for _,_,g in actual)
 summary[name]={'positions':len(rows),'same_primary_move':len(match),'same_primary_trace':len(parity),'known_gross':known_gross,'unknown':len(unk),'gross_upper':known_gross+len(unk),'confirmed_saved':saved,'confirmed_new':new,'unknown_previously_gross':[i for i,m in unk if suite[i]['base' if primary=='base512' else 'known']['gross']]}
 for i,m in unk:
  k=(i,m);pending.setdefault(k,{'idx':i,'fen':suite[i]['fen'],'reference_cp':suite[i]['ref'],'move':m,'arms':[]})['arms'].append(name)
 print(name,summary[name])
(P/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
(P/'official-pending.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in pending.values()))
