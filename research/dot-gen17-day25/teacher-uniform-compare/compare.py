"""Posthoc comparison on frozen technical devval only; never trains or modifies source."""
import collections,concurrent.futures,hashlib,json,pathlib,subprocess,time
import chess,numpy as np
P=pathlib.Path(__file__).resolve().parent; Q=P.parent/'gen17-teacher-strategy-confirm-20261225'
N=P.parent/'gen17-recovery/gen13-c0.bnn'; E=P.parent/'gen17-night/deep_teacher_history'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
assert sha(Q/'REPORT.json')=='36321c57e48a3962d4c968c2d0d9a5ff39bce4d1d63ece7515150186ba0f95a6'
assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
assert sha(E)=='4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c'
report=json.loads((Q/'REPORT.json').read_text()); assert not report['training_authorized']
def read(name):
 f=Q/name; assert sha(f)==report['files'][name]; return [json.loads(l) for l in f.open()]
rows=read('FROZEN-COHORT.jsonl'); assert len(rows)==len({r['game_id'] for r in rows})==704
weights=report['population_weights']; assert abs(sum(weights.values())-1)<1e-10
alloc=Q/'FROZEN-ALLOCATIONS.json'; assert sha(alloc)==report['frozen_alloc_sha256']; allocations=json.loads(alloc.read_text())['allocations'];raw={c:read(f'RAW-G13-{c//1000}K.jsonl') for c in (80000,160000,400000,800000)}
for i,r in enumerate(rows):
 assert r['pilot_id']==i and r['split']=='devval'
 b=chess.Board()
 for m in r['history_moves']: b.push_uci(m)
 assert b.fen(en_passant='legal')==r['fen']
for c,rs in raw.items(): assert [r['idx'] for r in rs]==list(range(len(rows)))
design={'status':'TECHNICAL_POSTHOC_ONLY_NO_TRAINING','source_report_sha256':sha(Q/'REPORT.json'),'cohort_sha256':sha(Q/'FROZEN-COHORT.jsonl'),'cap_new':185000,'comparison':'uniform185k vs frozen adaptive, same actual cost; uniform160k as efficiency comparator; posthoc, no sealed holdout or Elo','bootstrap':'stratified paired 10000 replicates, seed 202612250851; whole games as units','network_sha256':sha(N),'driver_sha256':sha(E)}
(P/'DESIGN.json').write_text(json.dumps(design,indent=2)); print('DESIGN',sha(P/'DESIGN.json'),flush=True)
def work(k):
 out=subprocess.check_output([str(E),str(N),'185000'],input=''.join(f"{r['pilot_id']} {' '.join(r['history_moves'])}\n" for r in rows[k::4]),text=True)
 return [line.split('\t') for line in out.strip().splitlines()[1:]]
t0=time.monotonic()
with concurrent.futures.ThreadPoolExecutor(4) as pool: a=sum(pool.map(work,range(4)),[])
a.sort(key=lambda x:int(x[0])); new=[dict(idx=int(i),nodes=int(n),depth=int(d),move=m,cp=int(c),ns=int(t)) for i,n,d,m,c,t in a]
assert [r['idx'] for r in new]==list(range(len(rows)))
for x,r in zip(new,rows): assert x['nodes']>0 and x['depth']>0 and chess.Move.from_uci(x['move']) in chess.Board(r['fen']).legal_moves
out=P/'RAW-G13-185K.jsonl';out.write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in new));raw[185000]=new
clip=lambda x:max(-1000,min(1000,x)); ref=np.array([clip(r['cp']) for r in raw[800000]])
strata={k:np.array([i for i,r in enumerate(rows) if r['stratum']==k]) for k in weights}
assert all(len(v)>0 for v in strata.values())
preds={name:[raw[d][i] for i,d in enumerate(allocations[name])] for name in ('control','instability')}; preds.update({f'uniform{c//1000}k':raw[c] for c in (160000,185000)})
errors={k:np.abs(np.array([clip(r['cp']) for r in v])-ref) for k,v in preds.items()}; moves={k:np.array([r['move']!=s['move'] for r,s in zip(v,raw[800000])],dtype=float) for k,v in preds.items()}
cost={name:{k:sum(raw[80000][i]['nodes']+(raw[allocations[name][i]][i]['nodes'] if allocations[name][i]!=80000 else 0) for i in ix) for k,ix in strata.items()} for name in ('control','instability')}
for c in (160000,185000): cost[f'uniform{c//1000}k']={k:sum(raw[c][i]['nodes'] for i in ix) for k,ix in strata.items()}
rng=np.random.default_rng(202612250851); draws={k:rng.integers(0,len(ix),(10000,len(ix))) for k,ix in strata.items()}
wmean=lambda ar: float(sum(weights[k]*ar[ix].mean() for k,ix in strata.items()))
def pair(a,b):
 z=a-b; boot=sum(weights[k]*z[ix][draws[k]].mean(axis=1) for k,ix in strata.items());return {'delta':wmean(z),'paired95':np.quantile(boot,[.025,.975]).tolist(),'strata_delta':{k:float(z[ix].mean()) for k,ix in strata.items()}}
metrics={k:{'mae_cp':wmean(errors[k]),'move_disagreement_pct':100*wmean(moves[k]),'actual_nodes':sum(cost[k].values()),'cost_by_stratum':cost[k]} for k in preds}
contrasts={}
for a,b in [('instability','uniform160k'),('instability','uniform185k'),('uniform185k','uniform160k'),('instability','control')]:
 contrasts[f'{a}_minus_{b}']={'mae':pair(errors[a],errors[b]),'move_disagreement_pp':pair(100*moves[a],100*moves[b]),'actual_nodes_delta':metrics[a]['actual_nodes']-metrics[b]['actual_nodes']}
res={**design,'design_sha256':sha(P/'DESIGN.json'),'new_raw_sha256':sha(out),'new_exact_count':sum(x['nodes']==185000 for x in new),'new_wall_s':time.monotonic()-t0,'metrics':metrics,'contrasts':contrasts}
(P/'REPORT.json').write_text(json.dumps(res,indent=2,sort_keys=True)); print('REPORT',sha(P/'REPORT.json'),json.dumps(res),flush=True)
