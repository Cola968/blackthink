"""Independent read-only all-available exact-byte exclusions; never emits training packs or gate PASS."""
import collections,hashlib,json,pathlib,numpy as np
P=pathlib.Path(__file__).resolve().parent; D=P.parent; S=D.parent; B=S.parent
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
M=S/'GEN17-NIGHT-CUMULATIVE-V60.json';A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json';C=D/'CLAUDE-AVAILABLE-EXCLUSION-RECEIPT-V2.json';R=D/'claude-actual-exclusion-receipt.json'
assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19';assert sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4';assert sha(C)=='1e1841669c025a481ad040a5384318bbe5aea35f38fd393bb2d5b4fd68ec4e1e';assert sha(R)=='60765178beeb7a70a779e67aaa55ccb37b8cb2522672ac0b778f1ac76dbe99aa'
m=json.loads(M.read_text());a=json.loads(A.read_text());c=json.loads(C.read_text());r=json.loads(R.read_text());assert not c['training_authorized'] and not c['all_accessible_claude_played_opening_and_legal_pv_paths_covered']
def read_u64(f,h):
 assert sha(f)==h
 u=np.fromfile(f,'<u8');assert len(u)>0 and np.all(u[1:]>u[:-1]);return u
raw=[read_u64((D/i['file']).resolve(),i['sha256']) for i in c['sources']];assert all(len(u)==i['count'] for u,i in zip(raw,c['sources']))
whole=np.unique(np.concatenate(raw));prior=read_u64(D/c['file'],c['sha256']);assert np.array_equal(whole,prior)
H=B/'kaggle-partial-holdout';hist=np.union1d(read_u64(H/'tierA-positions.u64','aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd'),read_u64(H/'tierB-positions.u64','0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8'));assert len(hist)==2469111
static=S/'static-tech-fresh-20261225/full-path-keys.txt';assert sha(static)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50';st=set(static.read_text().splitlines());assert len(st)==6023
# Test membership via vectorized binary search independent of stored receipt hit IDs.
def hits(x,v):
 pos=np.searchsorted(v,x);return (pos<len(v)) & (v[np.minimum(pos,len(v)-1)]==x)
checked=0;counts=collections.Counter();phase=collections.Counter();by_split=collections.Counter();excl_by_split=collections.Counter();game_rows=collections.Counter();game_hit=collections.Counter();game_split={};group_overlap=collections.Counter();new_found=set();stages=[]
for shard in m['shards']:
 name=shard['name']; sa=a['shards'].get(name)
 if sa is None:continue
 f=S/name/'retained.jsonl';assert sha(f)==shard['retained_sha256']==sa['rows_sha256']
 rows=[json.loads(line) for line in f.open()];checked+=len(rows);assert len(rows)==shard['counts']['retained'];keys=[x['network_symmetry_sha256'] for x in rows];x=np.fromiter((int.from_bytes(bytes.fromhex(t)[:8],'little') for t in keys),dtype='<u8',count=len(keys));flags=[hits(x,q) for q in raw];new=flags[1]|flags[2]|flags[3];cl=flags[0]|new;assert np.array_equal(cl,hits(x,prior));histflag=hits(x,hist);sf=np.array([k in st for k in keys]);union=cl|histflag|sf
 for i,row in enumerate(rows):
  game=row['game_id'];split=row['split'];assert game_split.setdefault(game,split)==split;game_rows[game]+=1;by_split[split]+=1;phase[(split,row['phase'],'gross')]+=1
  if new[i]:new_found.add(keys[i]);counts['new_claude']+=1
  if flags[0][i]:counts['old_claude']+=1
  if histflag[i]:counts['historical_tierA_B']+=1
  if sf[i]:counts['static']+=1
  if union[i]:
   counts['union']+=1;game_hit[game]+=1;excl_by_split[split]+=1;phase[(split,row['phase'],'excluded')]+=1
   group_overlap[(bool(flags[0][i]),bool(new[i]),bool(histflag[i]),bool(sf[i]))]+=1
 stages.append({'shard':name,'rows':len(rows),'excluded':int(union.sum()),'sha256':sha(f)})
assert checked==3549490 and len(new_found)==r['raw_new_hits']==25024 and new_found=={x['key'] for x in r['hits']};assert counts['union']==sum(excl_by_split.values())
report={'status':'PARTIAL_READONLY_ALL_AVAILABLE_KNOWN_EXCLUSIONS_NO_RELEASE','training_authorized':False,'champion_authorized':False,'source_sha256':sha(M),'legal_audit_sha256':sha(A),'known_claude_receipt_sha256':sha(C),'known_new_claude_receipt_sha256':sha(R),'rows':checked,'checked_shards':len(stages),'historic_count':len(hist),'claude_old_new_count':len(whole),'static_keys':len(st),'counts':dict(counts),'remaining_before_missing_gates':checked-counts['union'],'previous_report_remaining':r['candidate_count_before_other_missing_gates'],'split':{k:{'gross':v,'excluded':excl_by_split[k],'remaining':v-excl_by_split[k]} for k,v in by_split.items()},'phase':{f'{split}/{ph}':{'gross':phase[(split,ph,'gross')],'excluded':phase[(split,ph,'excluded')]} for split,ph,t in phase if t=='gross'},'overlap_mask_old_new_historical_static':{str(k):v for k,v in group_overlap.items()},'game_sensitivity':{'total_game_ids':len(game_rows),'games_with_any_retained_row_hit':len(game_hit),'rows_in_those_games':sum(game_rows[g] for g in game_hit),'additional_nonmatching_rows_if_whole_game_excluded':sum(game_rows[g]-v for g,v in game_hit.items()),'split':{s:{'affected_games':sum(1 for g in game_hit if game_split[g]==s),'additional_nonmatching_rows':sum(game_rows[g]-v for g,v in game_hit.items() if game_split[g]==s)} for s in by_split},'note':'Sensitivity only; no automatic game-level rule change; no claim complete game paths because opening prefixes may overlap and missing sources remain.'},'missing':['Kaggle external600 digest bytes','Kaggle prior15 digest bytes and exact receipts','Claude PGN/PV complete coverage and missing paths','local sealed holdouts','cross-cloud global training intersection'],'shards':stages}
f=P/'REPORT.json';f.write_text(json.dumps(report,indent=2,sort_keys=True));print('REPORT',sha(f),json.dumps({k:v for k,v in report.items() if k!='shards'}),flush=True)
