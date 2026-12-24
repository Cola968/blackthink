#!/usr/bin/env python3
"""Technical-only allocator diagnostic on previously reserved FENs. No labels exported.
Never used to authorize training or claim independent Elo. Earlier depth measurements
on these positions exist; this is a same-cohort method screening diagnostic."""
import collections,hashlib,json,pathlib,subprocess,random,statistics,sys,time
import numpy as np,chess
import adaptive as ad
import broad_allocator as ba
P=pathlib.Path(__file__).resolve().parent;N=P.parent/'gen17-night';H=P.parent/'kaggle-partial-holdout';R=P.parent/'gen17-recovery'
sys.path.insert(0,str(H));import holdout_manifest as hm
sha=ad.sha
def key(fen):
 b,stm=hm.fen_board(*fen.split()[:2])
 return hashlib.sha256(min(hm.keys25(x,y).tobytes() for x,y in hm.variants(b.reshape(1,64),np.array([stm],np.uint8)))).hexdigest()
pins={R/'gen13-c0.bnn':ad.N13,R/'n7a-mirror-seed1.bnn':ad.N7,P/'nnue_probe':'9e1081014136cbeb2b1df43eb6061249f504264b9dbca317426e78c0d7c53b74',
 N/'teacher-compare-tech-keys.txt':'f75a4a1748a0a9fc071f27719ad7a249d6e69acdd9f8c3acdb9141b88daddb6f',
 H/'tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',H/'tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8',N/'claude-exclusions/union.u64':'81960cd5bc05c95cb37183fcc403d585d2bf406d259c2b09481aed8ed4164453'}
for p,h in pins.items():assert sha(p)==h
prev=json.loads((N/'teacher-compare-report.json').read_text());F=N/'teacher-compare-fens.txt';assert sha(F)==prev['fens_sha256']
keys=set((N/'teacher-compare-tech-keys.txt').read_text().splitlines());fens=F.read_text().splitlines();assert len(fens)==len(set(fens))==prev['unique_fens']
held=np.unique(np.concatenate([np.fromfile(p,'<u8') for p in pins if p.suffix=='.u64']))
def clear(k):
 v=int.from_bytes(bytes.fromhex(k)[:8],'little');i=np.searchsorted(held,np.uint64(v));return i==len(held) or int(held[i])!=v
train=set()
for d in N.glob('shard-*'):
 if (d/'REPORT.json').exists():
  report=json.loads((d/'REPORT.json').read_text());f=d/'retained.jsonl';assert sha(f)==report['files']['retained.jsonl']
  train.update(json.loads(l)['network_symmetry_sha256'] for l in f.open())
assert all(key(f) in keys for f in fens)
candidates=[f for f in fens if key(f) not in train and clear(key(f))]
# Source game mapping and independent legal replay; no labels consulted for allocation order.
source={}
for g in json.loads((N/'teacher-compare-games.json').read_text()):
 b=chess.Board()
 for move in g['moves']:
  f=b.fen(en_passant='legal')
  if f in candidates: source.setdefault(f,g['index'])
  b.push_uci(move)
assert all(f in source for f in candidates)
rows=sorted(candidates,key=lambda f:hashlib.sha256((str(ad.SEED)+key(f)).encode()).hexdigest())
assert len(rows)>=96 and len({key(f) for f in rows})==len(rows)
out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False)
start=time.monotonic();ad.write(out/'PLAN.json',{'status':'PREVIOUSLY_RESERVED_TECH_ONLY','rows':len(rows),'available_known_exclusion_lists_verified':True,'missing':'newest external/unrecorded match paths, sealed local categories; no training gate asserted','old_cohort_sha256':sha(F),'source_game_count':len(set(source[f] for f in rows)),'input_keys_sha256':hashlib.sha256(''.join(sorted(key(f) for f in rows)).encode()).hexdigest(),'training_forbidden':True,'adaptive_method':'exploratory broad two scouts after prior negative same cohort, no independent confirmation','probe_sha256':sha(P/'nnue_probe'),'target':'same-Gen13 200k reference, not independent Elo','seed':ad.SEED,'scout_nodes_charged_per_arm':True,'uniform_cap':40000})
procs={k:subprocess.Popen([str(P/'nnue_probe'),str(p)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1) for k,p in [('gen13',R/'gen13-c0.bnn'),('mirror',R/'n7a-mirror-seed1.bnn')]}
stage='uniform';log=(out/'calls.jsonl').open('w')
def call(i,cap,net):
 p=procs[net];p.stdin.write(f'{i} {cap} {rows[i]}\n');p.stdin.flush();s=p.stdout.readline().strip().split('\t');assert len(s)==7
 j,c,actual,depth,score,mate=map(int,s[:6]);assert j==i and c==cap and 0<actual<=1000000 and (actual<=cap or depth<=1)
 r=dict(i=i,cap=cap,actual=actual,depth=depth,score=score,mate=bool(mate),best=s[6],net=net,stage=stage);log.write(json.dumps(r)+'\n');log.flush();return r
try:
 U={i:call(i,40000,'gen13') for i in range(len(rows))};target=sum(x['actual'] for x in U.values())
 stage='scouts';g2={i:call(i,2500,'gen13') for i in U};m2={i:call(i,2500,'mirror') for i in U};sc=sum(x['actual'] for v in (g2,m2) for x in v.values());assert sc<target
 order=sorted(U,key=lambda i:(-ad.rank(g2[i],g2[i],m2[i]),i));rand=list(U);random.Random(ad.SEED+1).shuffle(rand)
 stage='adaptive';A,ra=ba.allocate(order,g2,target,sc,call)
 stage='random';B,rb=ba.allocate(rand,g2,target,sc,call)
 stage='reference';D={i:call(i,200000,'gen13') for i in U}
 ids=[i for i in U if all(v[i]['depth']>0 and not v[i]['mate'] for v in (D,U,A,B))]
 assert ids
 errors={k:{i:abs(v[i]['score']-D[i]['score']) for i in ids} for k,v in [('uniform',U),('adaptive',A),('random',B)]}
 groups=collections.defaultdict(list)
 for i in ids: groups[source[rows[i]]].append(i)
 gs=list(groups.values());rng=random.Random(ad.SEED+9)
 ci={}
 for one,two in [('adaptive','uniform'),('adaptive','random')]:
  delta={i:errors[one][i]-errors[two][i] for i in ids}
  draws=[]
  for _ in range(3000):
   picks=rng.choices(gs,k=len(gs));v=[delta[i] for g in picks for i in g];draws.append(statistics.mean(v))
  ci[one+'-'+two]={'delta_cp':statistics.mean(delta.values()),'game_cluster_bootstrap95':[float(q) for q in np.quantile(draws,[.025,.975])]}
 result={'status':'TECHNICAL_BUDGET_MATCHED_ONLY' if ra['matched'] and rb['matched'] and abs(ra['actual_nodes']-rb['actual_nodes'])/target<=.005 else 'FAILED_BUDGET_MATCH','n':len(rows),'same_nonmate':len(ids),'excluded_before_search':len(fens)-len(rows),'common_source_games':len(groups),'uniform_actual_nodes':target,'adaptive':{k:v for k,v in ra.items() if k!='calls'},'random':{k:v for k,v in rb.items() if k!='calls'},'reference_nodes_separate':sum(r['actual'] for r in D.values()),'mae_cp':{k:statistics.mean(v.values()) for k,v in errors.items()},'paired_deltas':ci,'bestmove_reference_agreement':{k:sum(v[i]['best']==D[i]['best'] for i in ids)/len(ids) for k,v in [('uniform',U),('adaptive',A),('random',B)]},'not_independent_reference':True,'posthoc_same_cohort_method_iteration':True,'training_authorized':False,'elapsed':time.monotonic()-start}
 ad.write(out/'AGGREGATE.json',result);print(json.dumps(result,indent=2),flush=True)
finally:
 log.close()
 for p in procs.values():p.stdin.close();p.wait(timeout=10)
