"""Actual timing ONLY in exclusive coordinator-approved pinned host lease. Never run on shared Dot."""
import argparse,hashlib,json,random,statistics,subprocess,pathlib,os
p=pathlib.Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--gen13',type=pathlib.Path,required=True)
ap.add_argument('--lease',required=True,help='Coordinator-issued active exclusive lease ID')
ap.add_argument('--core',type=int,required=True,help='One verified allowed affinity core')
args=ap.parse_args()
assert args.lease.startswith('CS-') or args.lease.startswith('DOT-EXCLUSIVE-')
assert args.core in os.sched_getaffinity(0)
assert hashlib.file_digest(args.gen13.open('rb'),'sha256').hexdigest()=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
fixtures=json.loads((p/'FEN-CROSSED.json').read_text())
rng=random.Random(202612251939)
N=500000
def run(a,f):
 s=subprocess.run(['taskset','-c',str(args.core),str(p/'remote-build'/a),str(args.gen13),str(N),'0','0',f['fen']],capture_output=True,text=True,check=True,timeout=60)
 v=next(x for x in s.stdout.splitlines() if x.startswith('RESULT')).split('\t')
 assert int(v[7])==0
 return dict(parity=v[:5]+v[7:],cpu=int(v[5]),wall=int(v[6]))
selected=[];pre=[]
# Baseline-only eligibility; no timing-based selection and no candidate run before freeze.
for phase in ('opening','mid','end'):
 n=0
 for f in [f for f in fixtures if f['phase']==phase]:
  a=run('A',f);pre.append({'id':f['id'],'nodes':int(a['parity'][1])})
  if int(a['parity'][1])==N:
   selected.append(f);n+=1
   if n==4:break
 assert n==4,(phase,n)
rng.shuffle(selected);(p/'remote-build/PLAN.json').write_text(json.dumps({'lease':args.lease,'core':args.core,'n':N,'selected':[f['id']for f in selected],'baseline_preflight':pre,'design':'both ABBA and BAAB, AA within each FEN in randomized order; no repeated analysis until full completion'},indent=2))
rows=[]
with (p/'remote-build/TIMING.jsonl').open('w')as o:
 for f in selected:
  blocks=['ABBA','BAAB','AA'];rng.shuffle(blocks)
  seq=[]
  for block in blocks:
   for arm in block:seq.append({'arm':arm,'block':block,**run(arm,f)})
  assert all(s['parity']==seq[0]['parity'] and int(s['parity'][1])==N for s in seq)
  r={'id':f['id'],'phase':f['phase'],'seq':seq};rows.append(r);print(json.dumps(r),file=o,flush=True)
out={'scope':'No promotion, no Elo, independent NPS estimate only; require replication and confidence exceeding noise','positions':len(rows),'actual_searches':sum(len(r['seq'])for r in rows),'actual_nodes':sum(len(r['seq'])for r in rows)*N,'raw_sha256':hashlib.file_digest((p/'remote-build/TIMING.jsonl').open('rb'),'sha256').hexdigest(),'metrics':{}}
for m in ('cpu','wall'):
 d=[];aa=[];order=[]
 for r in rows:
  block_delta=[]
  for b in ('ABBA','BAAB'):
   seq=[v for v in r['seq']if v['block']==b]
   block_delta.append(100*(statistics.mean(v[m]for v in seq if v['arm']=='A')/statistics.mean(v[m]for v in seq if v['arm']=='B')-1))
  d.append(statistics.mean(block_delta));order.append(block_delta[0]-block_delta[1]);s=[v for v in r['seq']if v['block']=='AA'];aa.append(100*(s[0][m]/s[1][m]-1))
 boot=sorted(statistics.median(rng.choices(d,k=len(d)))for _ in range(10000))
 out['metrics'][m]=dict(median_nps_delta_pct=statistics.median(d),bootstrap95=[boot[250],boot[9749]],aa_median_abs=statistics.median(map(abs,aa)),aa_max_abs=max(map(abs,aa)),order_delta_median=statistics.median(order),fen_deltas=d,aa=aa)
(p/'remote-build/REPORT.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
