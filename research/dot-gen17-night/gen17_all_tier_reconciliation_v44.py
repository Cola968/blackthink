"""Frozen V44 all-tier source count/dedup/known holdout reconciliation; old WDL claims are audited, never promoted."""
import pathlib,json,hashlib,collections,re,importlib.util,sys
import numpy as np,chess
P=pathlib.Path(__file__).parent.resolve();H=P.parent/'kaggle-partial-holdout';C=P/'claude-exclusions'
sha=lambda p:hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
M=P/'GEN17-NIGHT-CUMULATIVE-V44.json';assert sha(M)=='6de3c721832c850c84d8563edddee15954728db8302bd4ceb76b16c139f0dcb2';m=json.loads(M.read_text());assert not m['training_authorized']
sys.path.insert(0,str(H));import holdout_manifest as hm
spec=importlib.util.spec_from_file_location('claude_hm',C/'holdout_manifest_claude.py');cm=importlib.util.module_from_spec(spec);spec.loader.exec_module(cm)
assert hm.VERSION==cm.VERSION=='bt-canon-1'
pins={H/'tierA-positions.u64':'aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',H/'tierB-positions.u64':'0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8',C/'union.u64':'81960cd5bc05c95cb37183fcc403d585d2bf406d259c2b09481aed8ed4164453'}
for p,h in pins.items():assert sha(p)==h
historic=np.union1d(np.fromfile(H/'tierA-positions.u64','<u8'),np.fromfile(H/'tierB-positions.u64','<u8'));claude=np.fromfile(C/'union.u64','<u8');assert len(historic)==2469111 and len(claude)==213946
D=P/'static-tech-fresh-20261225';f=D/'full-path-keys.txt';assert sha(f)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50';static=set(f.read_text().splitlines());selected={x['key'] for x in json.load(open(D/'fens.json'))};assert len(static)==6023 and len(selected)==128 and selected<=static
priorpaths=[P.parent/'bt-feature-audit/dot-40k-candidate-01-partial-filtered/filtered-candidate.jsonl',P.parent/'gen17-recovery/gen17-partial-filtered-quarantine.jsonl']
prior=[{x['network_symmetry_sha256'] for x in map(json.loads,f.open())} for f in priorpaths];assert len(prior[0])==14126 and len(prior[1])==1148
def canon(rows):
 v=[hm.fen_board(*r['fen'].split()[:2]) for r in rows];b=np.array([i[0] for i in v],np.uint8);s=np.array([i[1] for i in v],np.uint8)
 ks=[hm.keys25(x,y).tobytes() for x,y in hm.variants(b,s)];keys=[hashlib.sha256(min(k[25*i:25*i+25] for k in ks)).hexdigest() for i in range(len(rows))]
 a=np.array([int.from_bytes(bytes.fromhex(k)[:8],'little') for k in keys],'<u8');assert np.array_equal(a,cm.canon_digests(b,s)) and np.array_equal(a,hm.canon_digests(b,s))
 return keys
def contains(a,v):
 idx=np.searchsorted(v,a);return (idx<len(v)) & (v[np.minimum(idx,len(v)-1)]==a)
def outcome(g):
 b=chess.Board()
 for move in g['moves']:b.push_uci(move)
 assert b.result(claim_draw=True)==g['result']!='*'
 realized=(b.result(claim_draw=False)!='*' or b.is_repetition(3) or b.is_fifty_moves())
 known=realized and g['termination'] not in ('threefold-next','50claim')
 assert known or g['result']=='1/2-1/2'
 return known
tot=collections.defaultdict(collections.Counter);games={};allkeys=set();sources=[];rows_total=0
for s in m['shards']:
 d=P/s['name'];p=d/'REPORT.json';assert sha(p)==s['rep_sha256'];rep=json.load(p.open());f=d/'retained.jsonl';assert sha(f)==s['retained_sha256']==rep['files']['retained.jsonl'];assert s['archive_receipt']['remote_readback'] and sha(P/s['archive_name'])==s['archive_receipt']['sha256']
 method=rep.get('production_method') or ''
 tier='realized40k' if 'realized claims only' in method else 'corrected20k' if s['method']=='corrected' else 'pre_realized_scout' if s['method']=='corrected_scout' else 'old_biased'
 if tier=='realized40k':assert s['seed_range'][0]>=244700000
 rr=[json.loads(l)for l in f.open()];assert len(rr)==s['counts']['retained']==rep['eligible_local_candidates'];rows_total+=len(rr)
 legacy=tier!='realized40k';c=collections.Counter();gt={}
 if legacy:
  gfile=d/'games-complete.jsonl';assert sha(gfile)==rep['files'][gfile.name]
  for g in map(json.loads,gfile.open()):
   i=g['seed'];assert i not in gt;gt[i]=(g['result'],outcome(g));c['terminal_games_replayed']+=1;c['unrealized_or_prospective_games']+=not gt[i][1]
 for k in range(0,len(rr),4096):
  batch=rr[k:k+4096];keys=[x['network_symmetry_sha256'] for x in batch]
  if legacy:assert keys==canon(batch)
  a=np.array([int.from_bytes(bytes.fromhex(key)[:8],'little') for key in keys],'<u8');hmasks=contains(a,historic);cmasks=contains(a,claude)
  for i,(x,key) in enumerate(zip(batch,keys)):
   assert re.fullmatch('[a-f0-9]{64}',key) and key not in allkeys;allkeys.add(key)
   g=int(x['game_id'].rsplit('-',1)[1]);split=x['split'];assert split in ('train_candidate','devval') and games.setdefault(g,(tier,split))==(tier,split)
   c['rows']+=1;c[split]+=1;c['actual_nodes_'+str(x['actual_nodes'])]+=1
   reasons=[s for yes,s in [(hmasks[i],'historical_AB'),(cmasks[i],'claude_frozen'),(key in static,'static_full_path'),(key in selected,'static_selected'),(key in prior[0],'prior_dot_14126'),(key in prior[1],'initial_pilot_1148')] if yes]
   for reason in reasons:c['hit_'+reason]+=1
   if reasons:c['known_any_excluded']+=1
   if tier=='realized40k':assert set(reasons)<={'static_full_path'} and x['actual_nodes']==40000
   else:
    assert g in gt and x['game_result_white']==gt[g][0]
    c['prospective_or_unrealized_rows']+=not gt[g][1]
    if tier=='old_biased':c['WDL_disallowed_all_rows']+=1
    else:c['WDL_unknown_mask_required']+=not gt[g][1]
 assert c['rows']==len(rr)
 if rep.get('static_technical_reserve_sha256'):assert c['hit_static_full_path']==0
 tot[tier].update(c);sources.append({'name':d.name,'tier':tier,'source_report_sha256':sha(p),'retained_sha256':sha(f),'counts':dict(c)})
 print(d.name,tier,c['rows'],flush=True)
assert rows_total==len(allkeys)==2619342 and sum(x['rows'] for x in tot.values())==rows_total
assert tot['old_biased']['rows']==69225 and tot['corrected20k']['rows']==103068 and tot['pre_realized_scout']['rows']==177450 and tot['realized40k']['rows']==2269599
out={'status':'TECHNICAL_READ_ONLY_ALL_TIER_RECONCILIATION_NO_TRAINING','source_manifest_sha256':sha(M),'training_authorized':False,'all_rows_including_old_biased':rows_total,'gross_corrected_excludes_old_biased':rows_total-tot['old_biased']['rows'],'full256_unique_all_rows':len(allkeys),'game_split_overlap':0,'tiers':{k:dict(v)for k,v in tot.items()},'prior_source_hashes':{str(f.relative_to(P.parent)):sha(f)for f in priorpaths},'source':sources,'notes':'Legacy rows had full canonical FEN recomputation and legal game outcomes; realized rows checked immutable source/holdout and stored full256 sets, independent full V32 raw replay separately. Old biased all WDL invalid, never counted corrected. Pre-realized source outcomes prospective masked; not counted as realized-only. Known held hits are not a full exclusion or release gate. Historical/Claude frozen lists, static technical reserve and older local rows checked; newest external/Claude/local/crosscloud gates missing. No data or labels changed.'}
f=P/'GEN17-ALL-TIER-RECONCILIATION-V44-20261225.json';f.write_text(json.dumps(out,indent=2));print(sha(f),json.dumps({'all_rows':rows_total,'tiers':out['tiers']}))
