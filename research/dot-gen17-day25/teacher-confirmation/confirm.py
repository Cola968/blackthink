"""Fresh quarantined own-Gen13 allocation confirmation; no training or new unique rows."""
from __future__ import annotations
import pathlib,hashlib,subprocess,concurrent.futures,collections,time,json
import numpy as np,chess
P=pathlib.Path(__file__).resolve().parent
S=P.parent/'gen17-night'; pilot=P.parent/'gen17-teacher-strategy-20261225'
M=S/'GEN17-NIGHT-CUMULATIVE-V60.json';A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json'
N=P.parent/'gen17-recovery/gen13-c0.bnn';N7=P.parent/'gen17-recovery/n7a-mirror-seed1.bnn';E=S/'deep_teacher_history'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
pins={M:'94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19',A:'e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4',N:'134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96',N7:'1a3084ddff803a24c20f54e3042447d1d823a88fcc9705b069c4306600a04ce9',E:'4f3dbc0f9477542e7bdfc7618add0c2811b59b4661f758ef5e39dc9c071dc30c',pilot/'REPORT.json':'f835a1726459437c8709f10168737c588710fa4ec110822d1be070d7cb298d75',pilot/'FROZEN-COHORT.jsonl':json.loads((pilot/'REPORT.json').read_text())['cohort_sha256'],S/'GEN17-DEEP-TEACHER-10K-QUARANTINE/FROZEN-COHORT.jsonl':json.loads((S/'GEN17-DEEP-TEACHER-10K-QUARANTINE/REPORT.json').read_text())['files']['FROZEN-COHORT.jsonl'],S/'GEN17-DEEP-STAGED-10K-QUARANTINE/FROZEN-COHORT.jsonl':'120d47fe489e8e18584ac2966e5124c67098507a7b61211e8c70b906a2f85b97'}
assert all(sha(f)==h for f,h in pins.items())
manifest=json.loads(M.read_text());audit=json.loads(A.read_text())
assert not manifest['training_authorized'] and not audit['training_authorized'] and audit['manifest_sha256']==sha(M)
def dump(name,obj):
 f=P/name;f.write_text(json.dumps(obj,indent=2,sort_keys=True));return sha(f)
def jl(name,objects):
 f=P/name;f.write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in objects));return sha(f)
def hkey(domain,row):
 return hashlib.sha256((domain+row['network_symmetry_sha256']).encode()).hexdigest()
# Pin prior technical cohorts including all prior 10k rows (not just previous devval).
oldgames=set();oldkeys=set();extra={}
for f in [pilot/'FROZEN-COHORT.jsonl',S/'GEN17-DEEP-TEACHER-10K-QUARANTINE/FROZEN-COHORT.jsonl',S/'GEN17-DEEP-STAGED-10K-QUARANTINE/FROZEN-COHORT.jsonl']:
 for l in f.open():
  x=json.loads(l);oldgames.add(x['game_id']);oldkeys.add(x['network_symmetry_sha256'])
for f in [S/'teacher-compare-games.json',S/'static-tech-fresh-20261225/games.json']:
 extra[str(f.relative_to(S))]=sha(f)
 for x in json.loads(f.read_text()):oldgames.add('GEN17-SELF-NNUE-'+str(x['index']))
for f in [S/'teacher-compare-tech-keys.txt',S/'static-tech-fresh-20261225/full-path-keys.txt']:
 extra[str(f.relative_to(S))]=sha(f);oldkeys.update(x.strip() for x in f.open())
shards=[s for s in manifest['shards'] if s['name'] in audit['shards'] and s['seed_range'][0]>=245100000][-64:]
assert len(shards)==64
# Predeclare before reading source candidates or computing any new labels.
design={'status':'TECHNICAL_DEVVAL_ONLY_NO_TRAINING','source_pins':{str(f.relative_to(P.parent)):h for f,h in pins.items()},'extra_exclusion_inputs':extra,'excluded_technical_game_ids':len(oldgames),'excluded_technical_symmetry_keys':len(oldkeys),'source_shards':[s['name'] for s in shards],'source_population':'one row per late-audited devval game, conditioned on rare-aware row selection: if game has a pure pawn ending choose hash-min pure-pawn row; else if game has king-risk>=6 choose hash-min such row; otherwise hash-min ordinary row. Population weights are game-stratum frequency, NOT all-position distribution.','king_risk_proxy':'max over kings of sum min(2, number enemy attackers) in closed king-neighborhood; halve if opposite side no queen. Proxy, not evaluation truth.','pawn_endgame':'both kings plus pawns only, at least one pawn','sample_target':{'normal':512,'pawn_endgame':128,'king_risk':128},'sample_shortage':'take min(requested,available) rounded down to multiple of 32; fewer than 32 omitted with explicit missing stratum and weight; no extra shard shopping','primary':'N7A-free Gen13 clipped 40k->80k score-instability ranking vs deterministic representative hash control, identical per-stratum search budget, 400k-heavy allocation; primary weighted MAE difference vs independently computed 800k Gen13 reference; weighted across game-strata by source population.','secondary':'N7A disagreement strategy includes 40k N7A scout charged; representative N7A-free control has same node total, allocates saved N7A scout to deeper searches. Pair with instability as second secondary. All secondary/subgroups exploratory; no multiple testing significance claims.','budget':'for each n multiple32, shared existing exact 40k labels not charged as new production; all use full Gen13 80k fresh scout. Full deeper reruns charged, no incremental assumption. N7A-free deeper budget=105000*n; choose maximum 400k reruns consistent with exact remainder160k; N7A strategy extra40k*n plus 400k*n/16 plus 160k*n/4. All=185000*n explicit nodes. Reference 800k and technical 40k parity excluded from policy cost.','analysis':'Intent-to-treat include all frozen rows, clip CP ±1000. Actual cost measured independently; any nonzero cost mismatch stated, >0.5% invalid for budget comparison. Bootstrap 10k stratified paired resamples, one game/row. Secondary subgroup UI descriptive; no Elo or ground truth.','script_sha256':sha(pathlib.Path(__file__))}
print('DESIGN',dump('DESIGN.json',design),flush=True)
def kingrisk(b):
 result=0
 for c in chess.COLORS:
  king=b.king(c);zone=list(chess.SquareSet(chess.BB_KING_ATTACKS[king]))+[king]
  a=sum(min(2,len(b.attackers(not c,sq))) for sq in zone)
  result=max(result,a if b.pieces(chess.QUEEN,not c) else a//2)
 return result
best={};raw_counts=collections.Counter();shard_pins={}
for s in shards:
 base=S/s['name'];f=base/'retained.jsonl';rep=base/'REPORT.json';sa=audit['shards'][s['name']]
 assert sha(f)==s['retained_sha256']==sa['rows_sha256'] and sha(rep)==s['rep_sha256']==sa['report_sha256'] and s['archive_receipt']['remote_readback']
 shard_pins[s['name']]={'rows':sha(f),'report':sha(rep)}
 for line in f.open():
  if '"split":"devval"' not in line:continue
  r=json.loads(line);assert r['split']=='devval' and r['actual_nodes']==40000
  if r['game_id'] in oldgames or r['network_symmetry_sha256'] in oldkeys:
   raw_counts['prior_technical_excluded']+=1;continue
  # all matches old path keys are removed, preserve native split. No deep result has been read.
  b=chess.Board(r['fen']);nonp=sum(len(b.pieces(t,c)) for c in chess.COLORS for t in (chess.KNIGHT,chess.BISHOP,chess.ROOK,chess.QUEEN));pawn=sum(len(b.pieces(chess.PAWN,c)) for c in chess.COLORS)
  k=kingrisk(b)
  cat='pawn_endgame' if nonp==0 and pawn>0 else 'king_risk' if k>=6 else 'normal'
  raw_counts[cat]+=1
  priority={'pawn_endgame':0,'king_risk':1,'normal':2}[cat]
  rank=(priority,hkey('GEN17-CONFIRM-STRAT-POS:',r))
  g=r['game_id']
  if g not in best or rank<best[g][0]:best[g]=(rank,{**r,'stratum':cat,'king_risk_proxy':k,'source_shard':s['name']})
print('POPULATION',len(best),dict(raw_counts),flush=True)
strata=collections.defaultdict(list)
for rank,r in best.values():strata[r['stratum']].append(r)
population={k:len(strata[k]) for k in design['sample_target']}
rows=[]
for k,target in design['sample_target'].items():
 pool=sorted(strata[k],key=lambda r:hkey('GEN17-CONFIRM-STRAT-GAME:',r))
 n=min(target,len(pool))//32*32
 rows.extend(pool[:n])
assert 512<=len(rows)<=1024
assert len(rows)==len({r['game_id'] for r in rows})==len({r['network_symmetry_sha256'] for r in rows})
wanted=collections.defaultdict(dict)
for i,r in enumerate(rows):
 assert r['game_id'] not in oldgames and r['network_symmetry_sha256'] not in oldkeys
 r['pilot_id']=i;wanted[r['source_shard']][int(r['game_id'].rsplit('-',1)[1])]=i
paths={}
for s,gids in wanted.items():
 base=S/s;rep=json.loads((base/'REPORT.json').read_text())
 for f in base.glob('worker*.jsonl'):
  assert sha(f)==rep['files'][f.name]
  for l in f.open():
   g=json.loads(l);idx=gids.get(g['index'])
   if idx is None:continue
   r=rows[idx];b=chess.Board()
   for u in g['moves'][:r['ply']]:b.push_uci(u)
   assert b.fen(en_passant='legal')==r['fen'];paths[idx]=g['moves'][:r['ply']]
assert len(paths)==len(rows)
for i,r in enumerate(rows):r['history_moves']=paths[i]
cohortsha=jl('FROZEN-COHORT.jsonl',rows)
weights={k:n/sum(population.values()) for k,n in population.items()}
sample=collections.Counter(r['stratum'] for r in rows)
frozen=dump('FROZEN-POPULATION.json',{'cohort_sha256':cohortsha,'population_game_count':population,'population_game_weight':weights,'sample':dict(sample),'raw_devval_candidates_by_stratum':dict(raw_counts),'shard_pins':shard_pins,'not_covered_weight':sum(w for k,w in weights.items() if not sample[k]),'technical_overlap_game_ids':0,'technical_overlap_keys':0,'status':'QUARANTINED_DEVVAL'})
print('FROZEN',cohortsha,frozen,'population',population,'weights',weights,'sample',dict(sample),flush=True)
telemetry={}
def evaluate(name,network,cap):
 def work(k):
  q=subprocess.check_output([str(E),str(network),str(cap)],input=''.join(f"{r['pilot_id']} {' '.join(r['history_moves'])}\n" for r in rows[k::4]),text=True)
  return [line.split('\t') for line in q.strip().splitlines()[1:]]
 start=time.monotonic()
 with concurrent.futures.ThreadPoolExecutor(4) as pool: raw=sum(pool.map(work,range(4)),[])
 raw.sort(key=lambda x:int(x[0]));assert [int(r[0]) for r in raw]==list(range(len(rows)))
 result=[dict(idx=int(i),nodes=int(n),depth=int(d),move=m,cp=int(c),ns=int(t)) for i,n,d,m,c,t in raw]
 for x,row in zip(result,rows):
  assert chess.Move.from_uci(x['move']) in chess.Board(row['fen']).legal_moves
  assert x['nodes']>0 and x['depth']>0
 file=jl(name+'.jsonl',result);telemetry[name]={'sha256':file,'actual_nodes':sum(x['nodes'] for x in result),'exact_requested_nodes':sum(x['nodes']==cap for x in result),'wall_s':time.monotonic()-start,'cap':cap}
 print(name,telemetry[name],flush=True);return result
g40=evaluate('RAW-G13-40K',N,40000)
assert all((x['nodes'],x['depth'],x['move'],x['cp'])==(r['actual_nodes'],r['depth'],r['bestmove'],r['teacher_cp_stm']) for x,r in zip(g40,rows))
g80=evaluate('RAW-G13-80K',N,80000)
n40=evaluate('RAW-N7A-40K',N7,40000)
clip=lambda cp:max(-1000,min(1000,cp))
alloc={k:[80000]*len(rows) for k in ('control','instability','n7a_disagreement')}
features=[{'instability':abs(clip(g80[i]['cp'])-clip(g40[i]['cp'])),'n7a_disagreement':abs(clip(n40[i]['cp'])-clip(g40[i]['cp']))} for i in range(len(rows))]
budget_targets={}
for k,n in sample.items():
 idx=[i for i,r in enumerate(rows) if r['stratum']==k];tie=lambda i:hkey('GEN17-CONFIRM-BUDGET-TIE:',rows[i])
 total=105000*n//80000;assert 105000*n%80000==0
 m=total//5
 if (total-5*m)%2:m-=1
 small=(total-5*m)//2
 budget_targets[k]={'n':n,'no_n7a_400k':m,'no_n7a_160k':small,'n7a_400k':n//16,'n7a_160k':n//4,'per_policy_nodes':185000*n}
 for name,order,high,mid in [('control',sorted(idx,key=lambda i:hkey('GEN17-CONFIRM-REPRESENTATIVE-CONTROL:',rows[i])),m,small),('instability',sorted(idx,key=lambda i:(-features[i]['instability'],tie(i))),m,small),('n7a_disagreement',sorted(idx,key=lambda i:(-features[i]['n7a_disagreement'],tie(i))),n//16,n//4)]:
  for i in order[:high]:alloc[name][i]=400000
  for i in order[high:high+mid]:alloc[name][i]=160000
front=dump('FROZEN-ALLOCATIONS.json',{'allocations':alloc,'budget_targets':budget_targets,'feature':features,'cohort_sha256':cohortsha,'frozen_before_160k_400k_800k':True,'scout_telemetry':telemetry})
print('FROZEN-ALLOCATIONS',front,budget_targets,flush=True)
# Run 160k and 400k on all frozen rows for transparent matched data and later readback.
g160=evaluate('RAW-G13-160K',N,160000)
g400=evaluate('RAW-G13-400K',N,400000)
g800=evaluate('RAW-G13-800K',N,800000)
raw={80000:g80,160000:g160,400000:g400,800000:g800}
ref=np.array([clip(r['cp']) for r in g800]);errors={};moveerrors={};cost={}
for name,allocation in alloc.items():
 preds=[raw[c][i] for i,c in enumerate(allocation)]
 errors[name]=np.abs(np.array([clip(x['cp']) for x in preds])-ref)
 moveerrors[name]=np.array([int(x['move']!=g800[i]['move']) for i,x in enumerate(preds)])
 cost[name]={}
 for k,n in sample.items():
  ids=[i for i,r in enumerate(rows) if r['stratum']==k]
  cost[name][k]=sum(g80[i]['nodes'] for i in ids)+sum(raw[allocation[i]][i]['nodes'] for i in ids if allocation[i]!=80000)+(sum(n40[i]['nodes'] for i in ids) if name=='n7a_disagreement' else 0)
covered=sum(weights[k] for k,n in sample.items() if n)
rng=np.random.default_rng(202612255553)
def pair(a,b):
 d=a-b;point=0.;boot=np.zeros(10000);sub={}
 for k,n in sample.items():
  idx=[i for i,r in enumerate(rows) if r['stratum']==k];e=d[idx];w=weights[k]/covered
  sm=rng.integers(0,n,(10000,n));bs=e[sm].mean(axis=1)
  point+=w*e.mean();boot+=w*bs
  sub[k]={'n':n,'delta':float(e.mean()),'95':np.quantile(bs,[.025,.975]).tolist()}
 return {'weighted_delta':float(point),'weighted95':np.quantile(boot,[.025,.975]).tolist(),'strata':sub}
def wmean(x):
 return sum(weights[k]/covered*float(x[[i for i,r in enumerate(rows) if r['stratum']==k]].mean()) for k,n in sample.items())
stats={name:{'actual_nodes_total':sum(cost[name].values()),'actual_nodes_by_stratum':cost[name],'budget_mismatch_pct_vs_control':100*(sum(cost[name].values())-sum(cost['control'].values()))/sum(cost['control'].values()),'weighted_MAE_cp':wmean(errors[name]),'weighted_move_disagreement_pct':100*wmean(moveerrors[name]),'strata_MAE':{k:float(errors[name][[i for i,r in enumerate(rows) if r['stratum']==k]].mean()) for k in sample},'paired_vs_control':pair(errors[name],errors['control']),'paired_move_vs_control':pair(moveerrors[name],moveerrors['control'])} for name in alloc}
report={'status':'FRESH_GAME_DISJOINT_TECHNICAL_STRATIFIED_CONFIRMATION_ONLY_NO_TRAINING','training_authorized':False,'rows':len(rows),'population_weights':weights,'population':population,'sample':dict(sample),'covered_population_weight':covered,'cohort_sha256':cohortsha,'frozen_population_sha256':frozen,'frozen_alloc_sha256':front,'files':{x.name:sha(x) for x in P.iterdir() if x.is_file() and x.name not in ('REPORT.json','run.log')},'telemetry':telemetry,'exact_40k_source_provenance_parity':len(rows),'strategies':stats,'primary_instability_vs_control':stats['instability']['paired_vs_control'],'secondary_n7a_vs_instability':pair(errors['n7a_disagreement'],errors['instability']),'uniform_depth_weighted_mae':{str(c):wmean(np.abs(np.array([clip(x['cp']) for x in raw[c]])-ref)) for c in (80000,160000,400000)},'note':'One predeclared primary comparison; all other contrasts and strata descriptive without familywise correction. Weighted estimand is late-game-balanced rare-aware source population; NOT raw all-position distribution or independent sealed holdout. Actual policy reruns charged, separate 40k verification and 800k reference not policy cost. No new unique rows, independent strength or training approval.'}
print('REPORT',dump('REPORT.json',report),json.dumps({'stats':stats,'secondary':report['secondary_n7a_vs_instability'],'uniform':report['uniform_depth_weighted_mae']}),flush=True)
