"""Fresh E050 devval-only 200k reference diagnostic, no training or production labels."""
from pathlib import Path
import numpy as np,json,hashlib,sys,csv,subprocess,concurrent.futures,collections,time
P=Path(__file__).resolve().parent;D=P.parent;B=D.parents[1]
sys.path.insert(0,str(B/'gen17-pipeline-audit-20261225/tools'))
import chess,nnue_export as ex
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
g=json.load((D/'FRESH-RESEARCH-GATE.json').open());assert g['status']=='FRESH_RESEARCH_ONLY_E050_PASS'and sha(D/'MATCHED-ROWS.jsonl')==g['matched_sha256']
rows=[r for r in map(json.loads,(D/'MATCHED-ROWS.jsonl').open())if r['split']=='validation'];assert len(rows)==499
net=B/'gen17-recovery/gen13-c0.bnn';driver=B/'gen17-night/deep_teacher_history'
assert sha(net)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'and sha(driver)=='4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c'
t=time.monotonic()
def run(i):
 d=P/f'worker{i}';d.mkdir();rs=rows[i::6];inp=d/'INPUT.txt';inp.write_text(''.join(f"{r['id']} {' '.join(r['history_moves'])}\n"for r in rs));raw=d/'RAW.tsv'
 with inp.open('rb')as a,raw.open('wb')as b,(d/'STDERR.log').open('wb')as c:p=subprocess.run([str(driver),str(net),'200000'],stdin=a,stdout=b,stderr=c)
 assert p.returncode==0
 out=list(csv.DictReader(raw.open(),delimiter='\t'));assert len(out)==len(rs)and [int(x['position'])for x in out]==[r['id']for r in rs]
 rec=dict(worker=i,rows=len(rs),input_sha256=sha(inp),raw_sha256=sha(raw),exit=p.returncode,actual_nodes=sum(int(z['actual_nodes'])for z in out));(d/'RECEIPT.json').write_text(json.dumps(rec,indent=2)+'\n');return rec,rs,out
with concurrent.futures.ThreadPoolExecutor(max_workers=6)as x:ret=list(x.map(run,range(6)))
models={'Gen13':ex.read_btnn(net)}
for stage in ('E050','E051'):
 root=D/f'RESEARCH-ONLY-{stage}-runs';r=json.load((root/'RESULT.json').open())
 for x in r['results']:
  q=root/x['bnn'];assert sha(q)==x['bnn_sha256'];models[f'{stage}_{x["seed"]}_{x["arm"]}']=ex.read_btnn(q)
records=[];reject=collections.Counter()
for rec,rs,out in ret:
 for q,z in zip(rs,out):
  b=chess.Board(q['true_fen']);mv=chess.Move.from_uci(z['bestmove']);assert mv in b.legal_moves and 0<int(z['actual_nodes'])<=200000
  deep=int(z['score'])
  if int(z['actual_nodes'])!=200000 or int(z['depth'])<2:reject['nonexact_or_depth']+=1;continue
  if abs(deep)>=31872:reject['mate']+=1;continue
  pred={'teacher2500':q['label2500'],'teacher20000':q['label20000']}
  for name,n in models.items():pred[name]=int(ex.ref_cp_fen(n,q['true_fen']))
  records.append(dict(game=q['game_id'],phase=q['phase'],deep=deep,scores=pred,best2500=q['best2500']==z['bestmove'],best20000=q['best20000']==z['bestmove']))
assert len(records)>=256
groups=collections.defaultdict(list)
for i,r in enumerate(records):groups[r['game']].append(i)
idxs=list(groups.values());rng=np.random.default_rng(2026122555)
def stat(a):return float(np.mean(a))
y=np.array([r['deep']for r in records]);errors={k:abs(np.array([r['scores'][k]for r in records])-y)for k in records[0]['scores']}
comparisons={'teacher20000_minus_2500':('teacher20000','teacher2500')}
for s in ('E050','E051'):
 for seed in (79,83):
  comparisons[f'{s}_{seed}_20k_minus_2.5k']=(f'{s}_{seed}_20000',f'{s}_{seed}_2500')
  for arm in (2500,20000):comparisons[f'{s}_{seed}_{arm}_minus_Gen13']=(f'{s}_{seed}_{arm}','Gen13')
def ci(a):
 means=[]
 for _ in range(4000):
  sampled=rng.integers(0,len(idxs),len(idxs));inds=[i for j in sampled for i in idxs[j]];means.append(float(np.mean(a[inds])))
 return [float(x)for x in np.quantile(means,[.025,.975])]
r=dict(scope='Same Gen13 200k correlated proxy, NEW E050 devval only, previously used monitor/validation, not independent Elo or training release, no new training labels, no protected tests. Cluster-bootstrap by source game.',n=len(records),unique_games=len(groups),actual_nodes=sum(r['actual_nodes']for r,_,_ in ret),rejected=dict(reject),teacher_best_agreement={'2500':sum(r['best2500']for r in records),'20000':sum(r['best20000']for r in records)},mae={k:stat(v)for k,v in errors.items()},paired_deltas={k:{'mean_cp':stat(errors[a]-errors[b]),'cluster95':ci(errors[a]-errors[b])}for k,(a,b)in comparisons.items()},wall_s=time.monotonic()-t,worker_receipts=[r for r,_,_ in ret],training_authorized=False,production_approved=False)
(P/'REPORT.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
