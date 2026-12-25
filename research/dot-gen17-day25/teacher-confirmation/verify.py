"""Independent confirmation receipt: exact source, legal replay, costs, error computation."""
import hashlib,json,pathlib,collections
import numpy as np,chess
P=pathlib.Path(__file__).resolve().parent;S=P.parent/'gen17-night'
sha=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
load=lambda f:json.loads((P/f).read_text());jl=lambda f:[json.loads(l) for l in (P/f).open()]
r=load('REPORT.json');assert not r['training_authorized']
for f,h in r['files'].items():assert sha(P/f)==h
for f,k in [('FROZEN-COHORT.jsonl','cohort_sha256'),('FROZEN-POPULATION.json','frozen_population_sha256'),('FROZEN-ALLOCATIONS.json','frozen_alloc_sha256')]:assert sha(P/f)==r[k]
rows=jl('FROZEN-COHORT.jsonl');assert len(rows)==len({x['game_id'] for x in rows})==len({x['network_symmetry_sha256'] for x in rows})==r['rows']
design=load('DESIGN.json');pop=load('FROZEN-POPULATION.json');alloc=load('FROZEN-ALLOCATIONS.json')
assert alloc['frozen_before_160k_400k_800k']
for f,h in design['source_pins'].items():assert sha(P.parent/f)==h
for f,h in design['extra_exclusion_inputs'].items():assert sha(S/f)==h
previous_games=set();previous_keys=set()
for name in ['gen17-teacher-strategy-20261225/FROZEN-COHORT.jsonl','gen17-night/GEN17-DEEP-TEACHER-10K-QUARANTINE/FROZEN-COHORT.jsonl','gen17-night/GEN17-DEEP-STAGED-10K-QUARANTINE/FROZEN-COHORT.jsonl']:
 for line in (P.parent/name).open():
  x=json.loads(line);previous_games.add(x['game_id']);previous_keys.add(x['network_symmetry_sha256'])
for name in ['teacher-compare-games.json','static-tech-fresh-20261225/games.json']:
 for x in json.loads((S/name).read_text()):previous_games.add('GEN17-SELF-NNUE-'+str(x['index']))
for name in ['teacher-compare-tech-keys.txt','static-tech-fresh-20261225/full-path-keys.txt']:
 previous_keys.update(x.strip() for x in (S/name).open())
assert len(previous_games)==design['excluded_technical_game_ids'] and len(previous_keys)==design['excluded_technical_symmetry_keys']
# Independently regenerate all game strata and frozen sample, with identical prior-key exclusions but no labels.
def risk(b):
 res=[]
 for c in chess.COLORS:
  king=b.king(c);zone=chess.SquareSet(chess.BB_KING_ATTACKS[king]|chess.BB_SQUARES[king])
  a=sum(min(2,len(b.attackers(not c,sq))) for sq in zone)
  res.append(a if b.pieces(chess.QUEEN,not c) else a//2)
 return max(res)
def key(domain,x):return hashlib.sha256((domain+x['network_symmetry_sha256']).encode()).hexdigest()
bygame={};rawcounts=collections.Counter();chosen_bykey={r['network_symmetry_sha256']:r for r in rows};found={}
for shard in design['source_shards']:
 base=S/shard;f=base/'retained.jsonl';p=pop['shard_pins'][shard]
 assert sha(f)==p['rows'] and sha(base/'REPORT.json')==p['report']
 for line in f.open():
  if '"split":"devval"' not in line:continue
  x=json.loads(line)
  if x['game_id'] in previous_games or x['network_symmetry_sha256'] in previous_keys:
   rawcounts['prior_technical_excluded']+=1;continue
  b=chess.Board(x['fen']);n=sum(len(b.pieces(t,c)) for c in chess.COLORS for t in (2,3,4,5));pw=sum(len(b.pieces(1,c)) for c in chess.COLORS)
  k=risk(b);stratum='pawn_endgame' if n==0 and pw else 'king_risk' if k>=6 else 'normal';rawcounts[stratum]+=1
  rank=({'pawn_endgame':0,'king_risk':1,'normal':2}[stratum],key('GEN17-CONFIRM-STRAT-POS:',x))
  g=x['game_id']
  if g not in bygame or rank<bygame[g][0]:bygame[g]=(rank,{**x,'stratum':stratum,'king_risk_proxy':k,'source_shard':shard})
  if x['network_symmetry_sha256'] in chosen_bykey:
   selection=chosen_bykey[x['network_symmetry_sha256']]
   assert {f:v for f,v in selection.items() if f not in ('stratum','king_risk_proxy','source_shard','pilot_id','history_moves')}==x
   found[x['network_symmetry_sha256']]=True
assert len(found)==len(rows)
groups=collections.defaultdict(list)
for rank,x in bygame.values():groups[x['stratum']].append(x)
assert {k:len(v) for k,v in groups.items()}==pop['population_game_count'] and dict(rawcounts)==pop['raw_devval_candidates_by_stratum']
expected=[]
for k in ('normal','pawn_endgame','king_risk'):
 expected.extend(sorted(groups[k],key=lambda x:key('GEN17-CONFIRM-STRAT-GAME:',x))[:r['sample'][k]])
assert [x['network_symmetry_sha256'] for x in expected]==[x['network_symmetry_sha256'] for x in rows]
for x in rows:
 assert x['game_id'] not in previous_games and x['network_symmetry_sha256'] not in previous_keys
 b=chess.Board()
 for move in x['history_moves']:b.push_uci(move)
 assert b.fen(en_passant='legal')==x['fen']
raw={cap:jl('RAW-G13-%dK.jsonl'%(cap//1000)) for cap in (40000,80000,160000,400000,800000)};n40=jl('RAW-N7A-40K.jsonl')
for cap,arr in list(raw.items())+[(40000,n40)]:
 assert len(arr)==len(rows)
 for i,(x,y) in enumerate(zip(rows,arr)):
  assert y['idx']==i and y['depth']>0 and y['nodes']>0 and chess.Move.from_uci(y['move']) in chess.Board(x['fen']).legal_moves
for x,y in zip(rows,raw[40000]):
 assert (x['actual_nodes'],x['depth'],x['bestmove'],x['teacher_cp_stm'])==(y['nodes'],y['depth'],y['move'],y['cp'])
# Independent cost/mae readback, reconstruct policy ranking from frozen feature inputs.
clip=lambda cp:max(-1000,min(1000,cp));ref=np.array([clip(x['cp']) for x in raw[800000]])
weight=pop['population_game_weight'];errs={};costs={}
for k,n in r['sample'].items():
 ixs=[i for i,x in enumerate(rows) if x['stratum']==k]
 target=alloc['budget_targets'][k]
 assert target['n']==n and target['per_policy_nodes']==185000*n
 def rank(domain,i):return key(domain,rows[i])
 orders={'control':sorted(ixs,key=lambda i:rank('GEN17-CONFIRM-REPRESENTATIVE-CONTROL:',i)),'instability':sorted(ixs,key=lambda i:(-abs(clip(raw[80000][i]['cp'])-clip(raw[40000][i]['cp'])),rank('GEN17-CONFIRM-BUDGET-TIE:',i))),'n7a_disagreement':sorted(ixs,key=lambda i:(-abs(clip(n40[i]['cp'])-clip(raw[40000][i]['cp'])),rank('GEN17-CONFIRM-BUDGET-TIE:',i)))}
 for name,order in orders.items():
  high=target['n7a_400k'] if name=='n7a_disagreement' else target['no_n7a_400k'];mid=target['n7a_160k'] if name=='n7a_disagreement' else target['no_n7a_160k']
  chosen=alloc['allocations'][name];assert [chosen[i] for i in order]==[400000]*high+[160000]*mid+[80000]*(n-high-mid)
for name,allocation in alloc['allocations'].items():
 err=np.abs(np.array([clip(raw[c][i]['cp']) for i,c in enumerate(allocation)])-ref)
 total=0;wm=0
 for k,n in r['sample'].items():
  ids=[i for i,x in enumerate(rows) if x['stratum']==k]
  cost=sum(raw[80000][i]['nodes'] for i in ids)+sum(raw[allocation[i]][i]['nodes'] for i in ids if allocation[i]!=80000)+(sum(n40[i]['nodes'] for i in ids) if name=='n7a_disagreement' else 0)
  wm+=weight[k]*err[ids].mean();total+=cost
  assert cost==r['strategies'][name]['actual_nodes_by_stratum'][k]
 assert total==r['strategies'][name]['actual_nodes_total'] and abs(wm-r['strategies'][name]['weighted_MAE_cp'])<1e-10
 errs[name]=wm;costs[name]=total
out={'status':'TECHNICAL_READBACK_INDEPENDENT_SAMPLE_REGENERATION_PASS_NO_TRAINING','report_sha256':sha(P/'REPORT.json'),'exact_member_hashes':len(r['files']),'source_rows_verified':len(found),'source_population_games_regenerated':len(bygame),'source_population_counts':{k:len(v) for k,v in groups.items()},'exact_40k_parity':len(rows),'no_prior_technical_game_or_key_overlap':True,'actual_policy_nodes':costs,'weighted_MAE_cp':errs,'weighted_primary_delta_cp':errs['instability']-errs['control'],'note':'All 64 source shard files and prior known technical exclusions rehashed; all selection and allocation rules replayed independently. No claim beyond known exclusions, no training or new unique rows.'}
f=P/'VERIFICATION.json';f.write_text(json.dumps(out,indent=2,sort_keys=True));print(sha(f),json.dumps(out,indent=2))
