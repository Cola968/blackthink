#!/usr/bin/env python3
"""Fresh technical-only static Gen13/N7A disagreement allocation, equal realized nodes, no training labels."""
import collections,hashlib,json,pathlib,random,statistics,subprocess,time
import numpy as np
P=pathlib.Path(__file__).resolve().parent;N=P.parent/'gen17-night/static-tech-fresh-20261225';R=P.parent/'gen17-recovery'
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
reserve=json.loads((N/'RESERVE.json').read_text());assert not reserve['training_authorized'] and reserve['selected']==128 and sha(N/'fens.json')==reserve['selected_sha256'] and sha(N/'full-path-keys.txt')==reserve['full_path_keys_sha256']
assert sha(P/'static_pair_probe')=='1fe39d897fa6c04e1797987b61f16c5eb9f6af6cdc6cdf7e6a0d541235535357'
assert sha(P/'nnue_probe')=='9e1081014136cbeb2b1df43eb6061249f504264b9dbca317426e78c0d7c53b74'
a=R/'gen13-c0.bnn';b=R/'n7a-mirror-seed1.bnn';assert sha(a)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96' and sha(b)=='1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9'
rows=json.loads((N/'fens.json').read_text());n=len(rows);out=P/'technical-static-fresh-20261225';out.mkdir(exist_ok=False)
plan={'status':'TECHNICAL_ONLY_FRESH_RESERVED','training_authorized':False,'reserve_sha256':sha(N/'RESERVE.json'),'n':n,'rank':'abs(static gen13 - static N7A) descending; hash tie','weights':'70/50/40/20k top1/8,next1/8,middle1/2,bottom1/4 adjusted to exact total measured uniform cost; random same allocation','reference':'same Gen13 at200k; not Elo','seed':244610999,'static_eval_calls':2*n};(out/'PLAN.json').write_text(json.dumps(plan,indent=2))
start=time.monotonic();raw=subprocess.check_output([str(P/'static_pair_probe'),str(a),str(b)],input=''.join(f"{i} {r['fen']}\n" for i,r in enumerate(rows)),text=True)
pairs=[tuple(map(int,l.split('\t'))) for l in raw.splitlines()];assert [p[0] for p in pairs]==list(range(n));static_seconds=time.monotonic()-start
rank=sorted(range(n),key=lambda i:(-abs(pairs[i][1]-pairs[i][2]),rows[i]['key']));rand=list(range(n));random.Random(244610999).shuffle(rand)
p=subprocess.Popen([str(P/'nnue_probe'),str(a)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1);log=(out/'calls.jsonl').open('w');stage='uniform'
def call(i,cap):
 p.stdin.write(f"{i} {cap} {rows[i]['fen']}\n");p.stdin.flush();s=p.stdout.readline().strip().split('\t');assert len(s)==7
 j,c,actual,depth,score,mate=map(int,s[:6]);assert j==i and c==cap and 0<actual<=1000000 and (actual<=cap or depth<=1)
 r=dict(i=i,cap=cap,actual=actual,depth=depth,score=score,mate=bool(mate),best=s[6],stage=stage);log.write(json.dumps(r)+'\n');log.flush();return r
def allocate(order,target):
 weights=[70 if j/n<.125 else 50 if j/n<.25 else 40 if j/n<.75 else 20 for j in range(n)]
 result={};actual=0;calls=[]
 for j,i in enumerate(order):
  left=target-actual;needed=n-j-1
  cap=min(200000,max(2500,round(left*weights[j]/sum(weights[j:]))),left-2500*needed)
  assert cap>=2500
  r=call(i,cap);calls.append(r);result[i]=r;actual+=r['actual']
 # Spend residual only on bona-fide higher-cap search (count full repeated search).
 for i in order:
  left=target-actual
  if left<2500:break
  cap=min(200000,left)
  if cap<=result[i]['cap']:continue
  r=call(i,cap);calls.append(r);result[i]=r;actual+=r['actual']
 return result,{'actual_nodes':actual,'target_nodes':target,'relative_mismatch':abs(actual-target)/target,'matched':abs(actual-target)/target<=.005,'caps_min':min(x['cap'] for x in result.values()),'caps_median':statistics.median(x['cap'] for x in result.values()),'caps_max':max(x['cap'] for x in result.values()),'calls':len(calls)}
try:
 U={i:call(i,40000) for i in range(n)};target=sum(x['actual'] for x in U.values());assert target>=n*2500
 stage='static_disagreement';A,ra=allocate(rank,target)
 stage='random_control';B,rb=allocate(rand,target)
 stage='reference';D={i:call(i,200000) for i in range(n)}
 ids=[i for i in U if all(v[i]['depth']>0 and not v[i]['mate'] for v in (U,A,B,D))]
 assert ids
 errors={k:{i:abs(v[i]['score']-D[i]['score']) for i in ids} for k,v in [('uniform',U),('adaptive',A),('random',B)]}
 groups=collections.defaultdict(list)
 for i in ids:groups[rows[i]['game']].append(i)
 gs=list(groups.values());rng=random.Random(244611003);ci={}
 for one,two in [('adaptive','uniform'),('adaptive','random')]:
  delta={i:errors[one][i]-errors[two][i] for i in ids};d=[]
  for _ in range(3000):
   picks=rng.choices(gs,k=len(gs));d.append(statistics.mean(delta[i] for group in picks for i in group))
  ci[one+'-'+two]={'delta_cp':statistics.mean(delta.values()),'game_cluster_bootstrap95':[float(q) for q in np.quantile(d,[.025,.975])]}
 result={'status':'TECHNICAL_BUDGET_MATCHED_ONLY' if ra['matched'] and rb['matched'] and abs(ra['actual_nodes']-rb['actual_nodes'])/target<=.005 else 'FAILED_BUDGET_MATCH','n':n,'common_nonmate':len(ids),'common_games':len(groups),'uniform_actual_nodes':target,'adaptive':ra,'random':rb,'reference_nodes_separate':sum(r['actual'] for r in D.values()),'mae_cp':{k:statistics.mean(v.values()) for k,v in errors.items()},'paired_deltas':ci,'bestmove_reference_agreement':{k:sum(v[i]['best']==D[i]['best'] for i in ids)/len(ids) for k,v in [('uniform',U),('adaptive',A),('random',B)]},'static_eval_wall_seconds':static_seconds,'static_eval_calls':2*n,'same_teacher_reference_not_independent_elo':True,'latest_external_paths_not_available':True,'training_authorized':False,'elapsed':time.monotonic()-start}
 (out/'AGGREGATE.json').write_text(json.dumps(result,indent=2,sort_keys=True));(out/'static-scores.json').write_text(json.dumps(pairs));print(json.dumps(result,indent=2))
finally:
 log.close();p.stdin.close();p.wait(timeout=10)
