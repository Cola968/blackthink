"""Research-only technical reserve; actual history, same own Gen13 teacher, no new training positions."""
import pathlib,hashlib,subprocess,concurrent.futures,collections,time,json
import numpy as np,chess
P=pathlib.Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
N=P.parent/'gen17-recovery/gen13-c0.bnn';E=P/'deep_teacher_history';D=P/'static-tech-fresh-20261225'
assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
r=json.loads((D/'RESERVE.json').read_text());assert sha(D/'fens.json')==r['selected_sha256'] and sha(D/'games.json')==r['raw_sha256']
def evaluate(rows,games,budget,workers=4):
 jobs=[]
 for idx,x in enumerate(rows):
  path=games[x['game']]['moves'][:x['ply']];b=chess.Board()
  for m in path:b.push_uci(m)
  assert b.fen(en_passant='legal')==x['fen']
  jobs.append(f"{idx} {' '.join(path)}\n")
 def work(k):
  q=subprocess.check_output([str(E),str(N),str(budget)],input=''.join(jobs[k::workers]),text=True)
  return [line.split('\t') for line in q.strip().splitlines()[1:]]
 start=time.monotonic()
 with concurrent.futures.ThreadPoolExecutor(workers) as pool:total=sum(pool.map(work,range(workers)),[])
 total.sort(key=lambda x:int(x[0]));assert [int(x[0]) for x in total]==list(range(len(rows)))
 result=[dict(idx=int(i),nodes=int(n),depth=int(d),move=m,cp=int(c),ns=int(t)) for i,n,d,m,c,t in total]
 for x,row in zip(result,rows):assert chess.Move.from_uci(x['move']) in chess.Board(row['fen']).legal_moves
 return {'wall_seconds':time.monotonic()-start,'rows':result,'actual_nodes':sum(x['nodes'] for x in result)}
S=P/'shard-244885280-1200-40000';rep=json.load(open(S/'REPORT.json'));assert sha(S/'retained.jsonl')==rep['files']['retained.jsonl']
rows=sorted([json.loads(l) for l in (S/'retained.jsonl').open()],key=lambda x:hashlib.sha256(('GEN17-DEEP-PARITY:'+x['network_symmetry_sha256']).encode()).hexdigest())[:32]
for x in rows:x['game']=int(x['game_id'].rsplit('-',1)[1])
g={j['index']:j for f in S.glob('worker*.jsonl') for j in map(json.loads,f.open())}
prior=evaluate(rows,g,40000);assert all((x['nodes'],x['depth'],x['move'],x['cp'])==(y['actual_nodes'],y['depth'],y['bestmove'],y['teacher_cp_stm']) for x,y in zip(prior['rows'],rows)), 'history-aware teacher parity failure'
print('PARITY_PASS',len(rows),flush=True)
rows=json.loads((D/'fens.json').read_text());games={x['index']:x for x in json.loads((D/'games.json').read_text())}
assert len(rows)==128
runs={}
for budget in (40000,80000,160000,400000):
 runs[budget]=evaluate(rows,games,budget);print('BUDGET',budget,runs[budget]['actual_nodes'],runs[budget]['wall_seconds'],flush=True)
valid=[i for i in range(len(rows)) if all(runs[n]['rows'][i]['nodes']==n and runs[n]['rows'][i]['depth']>0 and abs(runs[n]['rows'][i]['cp'])<10000 for n in runs)]
ref=np.array([runs[400000]['rows'][i]['cp'] for i in valid])
groups=collections.defaultdict(list)
for j,i in enumerate(valid):groups[rows[i]['game']].append(j)
rng=np.random.default_rng(20261225);vals=list(groups.values());samples=rng.integers(0,len(vals),size=(10000,len(vals)))
res={};errors={}
for n in (40000,80000,160000):
 a=np.array([runs[n]['rows'][i]['cp'] for i in valid]);e=np.abs(a-ref);errors[n]=e
 res[n]={'MAE_cp':float(e.mean()),'median_cp':float(np.median(e)),'sign_conflict':int(np.sum(a*ref<0)),'bestmove_disagreements':sum(runs[n]['rows'][i]['move']!=runs[400000]['rows'][i]['move'] for i in valid),'mean_depth':float(np.mean([runs[n]['rows'][i]['depth'] for i in valid]))}
for a,b in [(40000,80000),(80000,160000),(40000,160000)]:
 d=errors[b]-errors[a]; ds=np.array([d[v].sum() for v in vals]);counts=np.array([len(v) for v in vals]);boot=ds[samples].sum(axis=1)/counts[samples].sum(axis=1)
 res[f'{b}-{a}']={'paired_delta_cp':float(d.mean()),'game_cluster_95CI':np.quantile(boot,[.025,.975]).tolist()}
out={'status':'TECHNICAL_ONLY_PERMANENT_EXCLUSION_NOT_ELO_NOT_TRAINING','training_authorized':False,'teacher_sha256':sha(N),'driver_sha256':sha(E),'source_sha256':sha(P/'deep_teacher_history.cpp'),'reserve_sha256':sha(D/'RESERVE.json'),'full_path_keys_sha256':r['full_path_keys_sha256'],'actual_history_parity':len(prior['rows']),'parity_source_report_sha256':sha(S/'REPORT.json'),'common_exact_nonmate_rows':len(valid),'common_games':len(groups),'runs':runs,'comparisons':res,'note':'Same-engine 400k reference, not ground-truth, selected prior reserved technical positions; no labels added to training.'}
f=P/'DEEP-TEACHER-TECHNICAL-20261225.json';f.write_text(json.dumps(out,indent=2));print(sha(f),json.dumps(res),flush=True)
