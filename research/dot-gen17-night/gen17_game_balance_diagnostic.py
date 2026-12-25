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
out={'status':'TECHNICAL_READ_ONLY_GAME_BALANCE_DIAGNOSTIC_NO_TRAIN_AUTHORIZATION','training_authorized':False,'source_manifest_sha256':h(M),'source_audit_sha256':h(A),'available_rows':count,'available_train_candidates':sum(map(len,groups.values())),'available_train_games':len(groups),'devval_games_excluded':len(devgames),'selection':'deterministic position hash vs round-robin deterministic game hash; no WDL/phase/teacher-value selection, both nested 100k/250k prefixes; source original devval never selected','result':result,'warning':'Effective number of games by concentration is descriptive, not statistical independence. Source quarantine not full current holdout-clean, no pack or actual training membership authorization. Rebuild any actual selection after real strict gate.'}
f=P/'GEN17-GAME-BALANCE-DIAGNOSTIC-V35-20261225.json';f.write_text(json.dumps(out,indent=2));print(h(f),json.dumps(out))
