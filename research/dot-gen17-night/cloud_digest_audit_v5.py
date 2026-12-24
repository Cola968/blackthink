#!/usr/bin/env python3
"""Read-only, fail-closed bt-canon-1 cross-check; not a full training authorization."""
import hashlib, json, pathlib, sys, importlib.util, collections
import numpy as np
P=pathlib.Path(__file__).resolve().parent
H=P.parent/'kaggle-partial-holdout'; C=P/'claude-exclusions'
sys.path.insert(0,str(H))
import holdout_manifest as hm
spec=importlib.util.spec_from_file_location('claude_hm',C/'holdout_manifest_claude.py')
cm=importlib.util.module_from_spec(spec);spec.loader.exec_module(cm)
sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
assert hm.VERSION==cm.VERSION=='bt-canon-1'
assert sha(C/'manifest.json')=='59e2135981a4df44878a9dee40fef1a79ca7bd4e01a16a2e09d5a67a09ab3186'
manifest=json.loads((C/'manifest.json').read_text())
arr={}
for name,meta in manifest['sets'].items():
 p=C/name; assert sha(p)==meta['sha256']
 a=np.fromfile(p,'<u8');assert len(a)==meta['canonical_positions'] and np.all(a[1:]>a[:-1]);arr[name]=a
assert np.array_equal(arr['union.u64'],np.unique(np.concatenate([v for k,v in arr.items() if k!='union.u64'])))
for name,h in [('tierA-positions.u64','aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd'),('tierB-positions.u64','0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8')]:
 p=H/name;assert sha(p)==h;arr[name]=np.fromfile(p,'<u8')
assert len(np.union1d(arr['tierA-positions.u64'],arr['tierB-positions.u64']))==2469111
def digest(rows):
 bs=[hm.fen_board(*x['fen'].split()[:2]) for x in rows]
 b=np.array([v[0] for v in bs],np.uint8); s=np.array([v[1] for v in bs],np.uint8)
 ks=[hm.keys25(x,y).tobytes() for x,y in hm.variants(b,s)]
 keys=[hashlib.sha256(min(k[25*i:25*i+25] for k in ks)).hexdigest() for i in range(len(rows))]
 a=np.array([int.from_bytes(bytes.fromhex(k)[:8],'little') for k in keys],'<u8')
 assert np.array_equal(hm.canon_digests(b,s),a) and np.array_equal(cm.canon_digests(b,s),a)
 for x,y in hm.variants(b,s):assert np.array_equal(a,cm.canon_digests(x,y))
 return keys,a
fixture=[{'fen':'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'}]
_,positive=digest(fixture);assert np.isin(positive,arr['test-openings.u64']).all()
# Use an independently created synthetic valid position with a different signature; never write held FEN.
negative=[{'fen':'8/8/8/3k4/8/5K2/4N3/8 w - - 0 1'}]
_,neg=digest(negative);assert positive[0]!=neg[0] and not np.isin(neg,arr['test-openings.u64']).any()
root=P.parent/'gen17-quality'; sources={
 'first10k':[root/'Blackthink-GEN17-NearEqual-first10k-quarantine-20261224/retained.jsonl'],
 'near_equal_full':[root/'Blackthink-GEN17-NearEqual-full-quarantine-20261224/retained.jsonl'],
 'all_corrected_20k':[], 'premium_40k':[]}
for d in sorted(P.glob('shard-*')):
 if not (d/'REPORT.json').exists():continue
 rep=json.loads((d/'REPORT.json').read_text());m=rep.get('production_method','')
 if not m.startswith('equal-game'):continue
 f=d/'retained.jsonl';assert sha(f)==rep['files']['retained.jsonl']
 sources['premium_40k' if m.startswith('equal-game scout-constrained') else 'all_corrected_20k'].append(f)
def sorted_contains(a,v):
 idx=np.searchsorted(v,a)
 return (idx<len(v)) & (v[np.minimum(idx,len(v)-1)]==a)
for v in arr.values():
 assert len(v)>0 and np.all(v[1:]>v[:-1])
 fixture=np.array([0, v[0], v[len(v)//2], v[-1], 2**64-1],dtype='<u8')
 assert np.array_equal(sorted_contains(fixture,v),np.isin(fixture,v))
summary={}; unions={}; exclusions={}
for label,files in sources.items():
 keys=set();games={};counts=collections.Counter();hits=collections.Counter();removed=[]
 for f in files:
  records=[json.loads(l) for l in f.open()]
  for off in range(0,len(records),4096):
   rows=records[off:off+4096];k,a=digest(rows)
   assert all(x['network_symmetry_sha256']==v for x,v in zip(rows,k))
   masks={name:sorted_contains(a,v) for name,v in arr.items()}
   for i,(r,key) in enumerate(zip(rows,k)):
    assert key not in keys;keys.add(key); sp=r['split'];g=r['game_id']
    assert sp in ('train_candidate','devval')
    assert games.setdefault(g,sp)==sp
    counts['before_'+sp]+=1
    reasons=[name for name,mask in masks.items() if mask[i]]
    hits.update(reasons)
    if reasons:
     removed.append({'key_sha256':key,'game_id':g,'ply':r['ply'],'split':sp,'lists':reasons})
     counts['excluded_'+sp]+=1
    else:counts['retained_'+sp]+=1
 unions[label]=keys
 summary[label]={'files':[{'name':str(f.relative_to(P.parent)),'sha256':sha(f)} for f in files],'counts':dict(counts),'per_list_hits':dict(hits),'unique_source_games':len(games),'train_dev_game_overlap':0,'canonical_duplicate_rows':0,'source_union_sha256':hashlib.sha256(''.join(sorted(keys)).encode()).hexdigest(),'removed':len(removed)}
 exclusions[label]=removed
assert unions['first10k']<=unions['near_equal_full']<=unions['all_corrected_20k']
assert not unions['all_corrected_20k']&unions['premium_40k']
out=P/'CLOUD-DIGEST-AUDIT-V5-20261224.json'
report={'status':'AVAILABLE_CLAUDE_AND_HISTORICAL_LISTS_VERIFIED_ONLY','training_authorized':False,'research_only':True,'schema':'bt-canon-1','manifest_sha256':sha(C/'manifest.json'),'claude_commit':'d910e3b1','sha256s':{name:sha(C/name) for name in manifest['sets']},'positive_known_opening_hit':True,'negative_control':True,'all_four_symmetry_parity':True,'independent_claude_canonical_parity':True,'source_coverage':manifest['coverage'],'missing':['Ram external stage600 plus 15 prior-match paths (not yet verified after restart)','8 owner-local holdout categories','node-limited Claude pilot unrecorded paths','cross-cloud union beyond frozen manifest'],'cohorts':summary,'excluded_keys':exclusions}
out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:{'counts':v['counts'],'hits':v['per_list_hits']} for k,v in summary.items()},indent=2)); print(sha(out))
