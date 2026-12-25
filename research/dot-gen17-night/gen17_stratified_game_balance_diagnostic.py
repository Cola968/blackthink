"""Read-only comparison of hashed row-uniform and whole-game-balanced selection; no training pack or release."""
import hashlib,pathlib,json,collections,numpy as np,heapq
P=pathlib.Path(__file__).parent.resolve()
h=lambda f:hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
M=P/'GEN17-NIGHT-CUMULATIVE-V35.json';A=P/'REALIZED-V4-INDEPENDENT-AUDIT-V23-20261225.json'
assert h(M)=='edc1ff303b6040936e4243b0a33e4c7924ed86cb95ae6ab7a57bb8cbfc693b3f'
assert h(A)=='dea77438a74160e9f39cd9d23006b0a7f6bb45501b26cb67ab7c34607ebd45b6'
m=json.loads(M.read_text());a=json.loads(A.read_text());groups=collections.defaultdict(list);devgames=set();seen=set();count=0
for s in m['shards']:
 if s['name'] not in a['shards']:continue
 p=P/s['name']/'retained.jsonl';assert h(p)==s['retained_sha256'] and s['archive_receipt']['remote_readback']
 for l in p.open():
  row=json.loads(l);g=int(row['game_id'].rsplit('-',1)[1]);k=row['network_symmetry_sha256'];assert k not in seen;seen.add(k);count+=1
  if row['split']=='devval':devgames.add(g);continue
  assert row['split']=='train_candidate'
  rank=hashlib.sha256(('GEN17-BALANCE-ROW-20261225-V1:'+k).encode()).digest()
  groups[g].append((rank,k,g,row['phase'],row['stm'],abs(row['teacher_cp_stm']),row['outcome_stm'],row['pieces']))
assert count==1619080 and sum(map(len,groups.values()))==1417795 and not set(groups)&devgames
for g in groups:groups[g].sort()
games=sorted(groups,key=lambda g:hashlib.sha256(f'GEN17-BALANCE-GAME-20261225-V1:{g}'.encode()).digest())
unif=heapq.nsmallest(250000,(x for rs in groups.values() for x in rs))
balanced=[]
# Prefix is nested by games' deterministic order; every game gets one row before the next row/game.
for i in range(max(map(len,groups.values()))):
 for g in games:
  if i<len(groups[g]):balanced.append(groups[g][i])
  if len(balanced)==250000:break
 if len(balanced)==250000:break
assert len(unif)==len(balanced)==250000
def stats(rows):
 n=len(rows);counts=collections.Counter(x[2] for x in rows);rep=np.array(list(counts.values()))
 phase=collections.Counter(x[3] for x in rows);side=collections.Counter(x[4] for x in rows);wdl=collections.Counter(str(x[6]) for x in rows);families=collections.Counter(str(x[2]%12) for x in rows);keys=[x[1] for x in rows]
 assert len(set(keys))==len(keys) and not set(counts)&devgames
 return {'rows':n,'games':len(counts),'mean_rows_per_game':n/len(counts),'max_rows_per_game':int(rep.max()),'game_weight_ESS':float(n*n/np.sum(rep.astype(np.int64)**2)),'games_ge8_rows':sum(v>=8 for v in counts.values()),'opening_family_counts':dict(sorted(families.items(),key=lambda x:int(x[0]))),'family_max_min_ratio':max(families.values())/min(families.values()),'phase':dict(phase),'side':dict(side),'wdl':dict(wdl),'abs_cp_ge300':sum(x[5]>=300 for x in rows),'abs_cp_ge500':sum(x[5]>=500 for x in rows),'pieces_le4':sum(x[7]<=4 for x in rows),'membership_sha256':hashlib.sha256(''.join(sorted(keys)).encode()).hexdigest()}
result={}
for n in (100000,250000):
 result[str(n)]={'uniform_hash':stats(unif[:n]),'game_round_robin':stats(balanced[:n]),'overlap_rows':len({x[1] for x in unif[:n]}&{x[1] for x in balanced[:n]})}

# Exploratory controlled distribution: match row-uniform counts exactly across phase, STM, CP bins, WDL and <=4 pieces.
# Minimize global game count greedily; use stable hash tie-break; both 100k/250k remain nested.
def stratum(x):
    return (x[3],x[4],0 if x[5]<100 else 1 if x[5]<300 else 2 if x[5]<500 else 3,str(x[6]),x[7]<=4)
bystr=collections.defaultdict(dict)
for gi,rr in groups.items():
    for x in rr:bystr[stratum(x)].setdefault(gi,[]).append(x)
g_rank={gi:hashlib.sha256(f'GEN17-STRAT-GAME-20261225-V1:{gi}'.encode()).digest() for gi in games}
heap={}
for s,per_game in bystr.items():
    heap[s]=[(0,g_rank[gi],gi,0) for gi in per_game];heapq.heapify(heap[s])
use=collections.Counter();chosen=[];perstr=collections.Counter();result2={}
sorder=sorted(bystr,key=lambda z:hashlib.sha256(repr(z).encode()).digest())
def pick(s):
    while heap[s]:
        old,tie,gi,j=heapq.heappop(heap[s])
        if old!=use[gi]:
            heapq.heappush(heap[s],(use[gi],tie,gi,j));continue
        row=bystr[s][gi][j];use[gi]+=1
        if j+1<len(bystr[s][gi]):heapq.heappush(heap[s],(use[gi],tie,gi,j+1))
        return row
    raise AssertionError('stratum exhausted unexpectedly')
for n in (100000,250000):
    quota=collections.Counter(stratum(x) for x in unif[:n])
    while len(chosen)<n:
        any_pick=False
        for s in sorder:
            if perstr[s]>=quota[s]:continue
            chosen.append(pick(s));perstr[s]+=1;any_pick=True
        assert any_pick
    assert perstr==quota and collections.Counter(stratum(x) for x in chosen)==quota
    result2[str(n)]={'uniform_hash':stats(unif[:n]),'stratified_game_balanced':stats(chosen),'overlap_rows':len({x[1] for x in unif[:n]}&{x[1] for x in chosen}),'exact_matched_strata':len(quota),'strata_sha256':hashlib.sha256(json.dumps(sorted((repr(k),v)for k,v in quota.items())).encode()).hexdigest()}
out={'status':'TECHNICAL_READ_ONLY_STRATIFIED_GAME_BALANCE_NO_TRAIN_AUTHORIZATION','training_authorized':False,'source_manifest_sha256':h(M),'source_audit_sha256':h(A),'available_rows':count,'available_train_candidates':sum(map(len,groups.values())),'available_train_games':len(groups),'devval_games_excluded':len(devgames),'selection':'deterministic row hash comparator; stratified greedy minimum global game count, exact match phase x STM x absCP bins(0-99,100-299,300-499,500+) x WDL x <=4piece flag; nested 100k/250k','result':result2,'note':'This is controlled distribution design, not NNUE training or actual authorized membership. Recompute from strict real gate. Greedy is not guaranteed optimal, remaining correlations unknown.'}
f=P/'GEN17-STRATIFIED-GAME-BALANCE-DIAGNOSTIC-V35-20261225.json';f.write_text(json.dumps(out,indent=2));print(h(f),json.dumps(out))
