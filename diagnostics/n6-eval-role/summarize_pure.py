import csv,json,pathlib,statistics,collections
P=pathlib.Path(__file__).parent
suite=list(csv.reader((P/'pure-suite.tsv').open(),delimiter='\t'))
fens={int(x[0]):x for x in suite}
orig={r['idx']:r for r in map(json.loads,(P/'suite.jsonl').read_text().splitlines())}
data={}
for n in ('256','512'):
 rows=list(csv.DictReader((P/f'pure{n}.tsv').open(),delimiter='\t'))
 data[n]=collections.defaultdict(dict)
 for x in rows:
  data[n][int(x['idx'])][x['move']]=x
 assert len(data[n])==66
assert all(data['256'][i].keys()==data['512'][i].keys() for i in fens)
cols=['raw_child','d1','d2','d3']
groups={'512_only':[i for i,x in fens.items() if x[4]=='0' and x[5]=='1'],'256_only':[i for i,x in fens.items() if x[4]=='1' and x[5]=='0'],'both':[i for i,x in fens.items() if x[4]==x[5]=='1'],'controls':[i for i,x in fens.items() if x[4]==x[5]=='0']}
out={'groups':{k:len(v) for k,v in groups.items()},'paired':{},'common_errors':[]}
for k in ('512_only','256_only'):
 goodidx,badidx=(2,3) if k=='512_only' else (3,2)
 out['paired'][k]={}
 for n in data:
  metrics={}
  for col in cols:
   dif=[int(data[n][i][fens[i][goodidx]][col])-int(data[n][i][fens[i][badidx]][col]) for i in groups[k]]
   metrics[col]={'good_higher':sum(d>0 for d in dif),'ties':sum(d==0 for d in dif),'median_delta':statistics.median(dif)}
  out['paired'][k][n]=metrics
for i in groups['both']:
 rec={'idx':i,'old256':fens[i][2],'old512':fens[i][3],'root':{}}
 for n in data:
  rec['root'][n]={}
  for col in cols:
   v=data[n][i];mx=max(int(r[col]) for r in v.values());top=sorted(m for m,r in v.items() if int(r[col])==mx)
   rec['root'][n][col]={'top':top,'score':mx,'new_moves':[m for m in top if m not in (fens[i][2],fens[i][3])]}
 out['common_errors'].append(rec)
(P/'pure-summary.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='common_errors'},indent=2))
for r in out['common_errors']:
 print(r['idx'],r['old256'],r['old512'],r['root']['256']['d3'],r['root']['512']['d3'])
