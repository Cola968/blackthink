import json,pathlib,subprocess,random,statistics
p=pathlib.Path('.').resolve();ref=p.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';assert ref.exists()
fens=json.loads((p/'FIXTURES.json').read_text())['fens']; subset=[]
for phase in ('opening','mid','end'): subset +=[x for x in fens if x['phase']==phase][24:28]
def run(b,f):
 proc=subprocess.run([str(p/'build'/b),str(ref),'1000000','0','0',f['fen']],capture_output=True,text=True,timeout=60,check=True)
 a=next(l for l in proc.stdout.splitlines() if l.startswith('RESULT')).split('\t')
 assert a[7]=='0'
 assert a[1]=='1000000',a
 return {'parity':a[:5]+a[7:],'cpu':int(a[5]),'wall':int(a[6])}
rng=random.Random(2026122541); rng.shuffle(subset)
with (p/'build/TIMING.jsonl').open('w') as o:
 for i,f in enumerate(subset):
  order=['A','B','B','A','a','a'] if i%2==0 else ['a','a','B','A','A','B']
  vals=[]
  for arm in order:
   v=run('cand_driver' if arm=='B' else 'base_driver',f)
   vals.append({'arm':arm,**v})
  assert all(v['parity']==vals[0]['parity'] for v in vals)
  print(json.dumps({'id':f['id'],'phase':f['phase'],'vals':vals}),file=o,flush=True)
rows=[json.loads(l) for l in (p/'build/TIMING.jsonl').read_text().splitlines()]
result={}
for metric in ('cpu','wall'):
 ab=[]; aa=[]
 for f in rows:
  a=[v[metric] for v in f['vals'] if v['arm']=='A'];b=[v[metric] for v in f['vals'] if v['arm']=='B'];c=[v[metric] for v in f['vals'] if v['arm']=='a']
  ab.append(100*(statistics.mean(a)/statistics.mean(b)-1));aa.append(100*(c[0]/c[1]-1))
 boot=sorted(statistics.median(rng.choices(ab,k=len(ab))) for _ in range(10000))
 result[metric]={'median_nps_delta_pct':statistics.median(ab),'bootstrap_95_ci':[boot[250],boot[9749]],'all_fen_deltas':ab,'aa_noise_max_abs':max(map(abs,aa)),'aa_noise_median_abs':statistics.median(map(abs,aa)),'aa_deltas':aa}
(p/'build/TIMING-SUMMARY.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
