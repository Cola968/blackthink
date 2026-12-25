"""Stage-aligned matched deeper-label research pilot, 256297 already-staged quarantine only. No pack, upload, training permission, or new unique rows."""
import pathlib,hashlib,subprocess,concurrent.futures,collections,time,json
import numpy as np,chess
P=pathlib.Path(__file__).resolve().parent
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
M=P/'GEN17-NIGHT-CUMULATIVE-V39.json';A=P/'REALIZED-V4-INDEPENDENT-AUDIT-V27-20261225.json'
assert sha(M)=='9e50703808e7f398475bdf402afc88e3309e8b4fd27b6487392539aa3728a51e' and sha(A)=='4cb69b890f1f226ba12c7ae50923d735bf7046dc1927b6ca5b3ab1526a53a5e1'
N=P.parent/'gen17-recovery/gen13-c0.bnn';E=P/'deep_teacher_history'
assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96' and sha(E)=='4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c'
D=P/'GEN17-DEEP-STAGED-10K-QUARANTINE';D.mkdir(exist_ok=False)
aud=json.loads(A.read_text());man=json.loads(M.read_text());best={}
ST=P.parent/'gen17-gpu-prep/GEN17-V4-realized-256297-quarantine/MASTER.json';assert sha(ST)=='c1c2e564fb4321cb6d428d15d4146166d05a870f715f83a6cd03f1ecebbf5272'
sm= json.loads(ST.read_text());assert not sm['training_authorized']
allowed={}
for spec in sm['specifications']:
 p=ST.parent/spec['cohort']['file'];assert sha(p)==spec['cohort']['sha256']
 q=json.loads(p.read_text());assert not q['training_authorized'] and q['cohort_id'] not in allowed
 f=p.parent/q['rows']['file'];assert sha(f)==q['rows']['sha256']
 allowed[q['cohort_id']]=(q['rows']['sha256'],spec['retained'])
assert sum(v[1] for v in allowed.values())==256297 and len(allowed)==28
total=0
for s in man['shards']:
 if s['name'] not in allowed:continue
 assert s['name'] in aud['shards'] and s['retained_sha256']==allowed[s['name']][0] and s['counts']['retained']==allowed[s['name']][1]
 total+=s['counts']['retained']
 base=P/s['name'];f=base/'retained.jsonl'
 assert sha(f)==s['retained_sha256'] and sha(base/'REPORT.json')==s['rep_sha256'] and s['archive_receipt']['remote_readback']
 for l in f.open():
  row=json.loads(l);k=row['game_id'];h=hashlib.sha256(('GEN17-DEEP160K-POSITION-PRESELECT-V1:'+row['network_symmetry_sha256']).encode()).hexdigest()
  if k not in best or h<best[k][0]:best[k]=(h,s['name'],row)
assert total==256297 and len(best)==11688
groups=collections.defaultdict(list)
for g,(h,s,row) in best.items():
 h2=hashlib.sha256(('GEN17-DEEP160K-GAME-PRESELECT-V1:'+g).encode()).hexdigest()
 groups[row['split']].append((h2,s,row))
selected=[]
for split,n in [('train_candidate',8750),('devval',1250)]:
 for _,s,row in sorted(groups[split])[:n]:selected.append({'source_shard':s,**row})
assert len(selected)==10000 and len({x['game_id'] for x in selected})==10000 and len({x['network_symmetry_sha256'] for x in selected})==10000
wanted=collections.defaultdict(dict)
for i,x in enumerate(selected):wanted[x['source_shard']][int(x['game_id'].rsplit('-',1)[1])]=i
paths={}
for s,gids in wanted.items():
 base=P/s;rep=json.loads((base/'REPORT.json').read_text())
 for f in base.glob('worker*.jsonl'):
  assert sha(f)==rep['files'][f.name]
  for l in f.open():
   g=json.loads(l);idx=gids.get(g['index'])
   if idx is None:continue
   x=selected[idx];b=chess.Board()
   for u in g['moves'][:x['ply']]:b.push_uci(u)
   assert b.fen(en_passant='legal')==x['fen'];paths[idx]=g['moves'][:x['ply']]
assert len(paths)==len(selected)
f=D/'FROZEN-COHORT.jsonl';f.write_text(''.join(json.dumps({**x,'index':i,'history_moves':paths[i]},sort_keys=True)+'\n' for i,x in enumerate(selected)))
receipt={'status':'PARTIAL_FILTERED_QUARANTINE_MATCHED_LABELS_NOT_NEW_UNIQUE_ROWS','training_authorized':False,'snapshot_sha256':sha(M),'legal_audit_sha256':sha(A),'cohort_sha256':sha(f),'staged_master_sha256':sha(ST),'staged_rows':total,'source_games':len(best),'selected_rows':len(selected),'split':dict(collections.Counter(x['split'] for x in selected)),'phase':dict(collections.Counter(x['phase'] for x in selected)),'teacher_sha256':sha(N),'driver_sha256':sha(E),'method':'one preselected hash-ranked position per each preselected game; preserve original game split; no relabel result selection before freeze'}
(D/'FROZEN-RECEIPT.json').write_text(json.dumps(receipt,indent=2));print('FROZEN',sha(D/'FROZEN-RECEIPT.json'),json.dumps(receipt),flush=True)
jobs=[f"{i} {' '.join(paths[i])}\n" for i in range(len(selected))]
def eval_budget(budget):
 def work(k):
  q=subprocess.check_output([str(E),str(N),str(budget)],input=''.join(jobs[k::6]),text=True);return [line.split('\t') for line in q.strip().splitlines()[1:]]
 start=time.monotonic()
 with concurrent.futures.ThreadPoolExecutor(6) as pool:total=sum(pool.map(work,range(6)),[])
 total.sort(key=lambda x:int(x[0]));assert [int(x[0]) for x in total]==list(range(len(selected)))
 rows=[dict(idx=int(i),nodes=int(n),depth=int(d),move=m,cp=int(c),ns=int(t)) for i,n,d,m,c,t in total]
 for x,row in zip(rows,selected):assert chess.Move.from_uci(x['move']) in chess.Board(row['fen']).legal_moves
 dest=D/f'RAW-{budget}.jsonl';dest.write_text(''.join(json.dumps(j,sort_keys=True)+'\n' for j in rows))
 print('BUDGET',budget,sha(dest),sum(x['nodes'] for x in rows),time.monotonic()-start,flush=True)
 return rows
# Recompute the paired 40k arm exactly as a provenance/teacher equivalence check.
a=eval_budget(40000)
assert all((x['nodes'],x['depth'],x['move'],x['cp'])==(y['actual_nodes'],y['depth'],y['bestmove'],y['teacher_cp_stm']) for x,y in zip(a,selected)), '40k provenance parity mismatch'
b=eval_budget(160000);rejected=collections.Counter();ret=[];deltas=[]
for x,y,z in zip(selected,a,b):
 if z['nodes']!=160000:rejected['nonexact_nodes']+=1;continue
 if z['depth']<2 or abs(z['cp'])>1000:rejected['mate_extreme_or_incomplete']+=1;continue
 ret.append({**x,'index':z['idx'],'teacher_40k':y,'teacher_160k':z});deltas.append(abs(z['cp']-y['cp']))
dest=D/'MATCHED-QUARANTINE.jsonl';dest.write_text(''.join(json.dumps(j,sort_keys=True)+'\n' for j in ret))
report={**receipt,'frozen_receipt_sha256':sha(D/'FROZEN-RECEIPT.json'),'matched_rows':len(ret),'original_40k_exact_parity':len(a),'rejects':dict(rejected),'matched_split':dict(collections.Counter(x['split'] for x in ret)),'matched_phase':dict(collections.Counter(x['phase'] for x in ret)),'mean_abs_label_delta_cp':float(np.mean(deltas)),'median_abs_label_delta_cp':float(np.median(deltas)),'delta_ge_50':sum(x>=50 for x in deltas),'delta_ge_100':sum(x>=100 for x in deltas),'bestmove_changed':sum(x['teacher_40k']['move']!=x['teacher_160k']['move'] for x in ret),'actual_nodes':{'40000':sum(x['nodes'] for x in a),'160000':sum(x['nodes'] for x in b)},'files':{x.name:sha(x) for x in D.iterdir() if x.is_file()},'note':'Overlap between both arms is deliberate and exact; all original positions are in the staged 256297 quarantine, not counted as new unique data. Recomputes both arms, including any previous technical repeat, for independent parity. No permission or Elo, external/Claude/local/crosscloud gates and separate transfer approvals still outstanding.'}
(D/'REPORT.json').write_text(json.dumps(report,indent=2));print('REPORT',sha(D/'REPORT.json'),json.dumps(report),flush=True)
