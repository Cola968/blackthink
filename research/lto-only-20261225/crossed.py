import json,random,statistics,pathlib,subprocess
p=pathlib.Path('.').resolve();net=p.parents[1]/'compute-coordinator-20261225/BT-A-018/package/engines/00-REFERENCE-MAX-A2-Gen13/blackthink.bnn';data=json.loads((p/'FIXTURES.json').read_text())['fens'];rng=random.Random(202612251450)
def run(arm,fen,n):
 c=subprocess.run([str(p/'build'/arm),str(net),str(n),'0','0',fen],capture_output=True,text=True,check=True,timeout=60);v=next(z for z in c.stdout.splitlines() if z.startswith('RESULT')).split('\t');assert int(v[1])==n and int(v[7])==0;return {'parity':v[:5]+v[7:],'cpu':int(v[5]),'wall':int(v[6])}
with (p/'build/SCREEN.jsonl').open('w') as o:
 for phase in ('opening','mid','end'):
  for f in [z for z in data if z['phase']==phase][38:40]:
   a,b=run('A',f['fen'],200000),run('B',f['fen'],200000);assert a['parity']==b['parity'];print(json.dumps({'id':f['id'],'phase':phase,'a':a,'b':b}),file=o,flush=True)
print('Screen 6/6 exact',flush=True)
subset=[]
for phase in ('opening','mid','end'):subset +=[z for z in data if z['phase']==phase][40:44]
assert len(subset)==12;rng.shuffle(subset)
with (p/'build/TIMING.jsonl').open('w') as o:
 for f in subset:
  blocks=[('ABBA','ABBA'),('BAAB','BAAB'),('AA','AA')];rng.shuffle(blocks);seq=[]
  for block,order in blocks:
   for arm in order:seq.append({'arm':arm,'block':block,**run(arm,f['fen'],2000000)})
  assert all(x['parity']==seq[0]['parity'] for x in seq);print(json.dumps({'id':f['id'],'phase':f['phase'],'seq':seq}),file=o,flush=True);print(f['id'],flush=True)
rows=[json.loads(l)for l in (p/'build/TIMING.jsonl').open()];out={'positions':12,'nodes_total_timing':240000000,'parity':True,'design':'both ABBA and BAAB within each FEN, shuffled block order incl AA; FEN cluster bootstrap','metrics':{}}
for met in ('cpu','wall'):
 d=[];aa=[];orderdiff=[]
 for r in rows:
  seq=r['seq'];scores=[]
  for b in ('ABBA','BAAB'):
   v=[x for x in seq if x['block']==b];a=[x[met]for x in v if x['arm']=='A'];c=[x[met]for x in v if x['arm']=='B'];scores.append(100*(statistics.mean(a)/statistics.mean(c)-1))
  d.append(statistics.mean(scores));orderdiff.append(scores[0]-scores[1]);s=[x[met]for x in seq if x['block']=='AA'];aa.append(100*(s[0]/s[1]-1))
 boot=sorted(statistics.median(rng.choices(d,k=len(d)))for i in range(10000));out['metrics'][met]={'median_nps_delta_pct':statistics.median(d),'bootstrap95':[boot[250],boot[9749]],'aa_median_abs':statistics.median(map(abs,aa)),'aa_max_abs':max(map(abs,aa)),'order_delta_median':statistics.median(orderdiff),'fen_deltas':d,'aa':aa,'orderdiff':orderdiff}
(p/'build/REPORT.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
