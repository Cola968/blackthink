import pathlib,json,hashlib,collections,numpy as np
P=pathlib.Path('.'); D=P/'gen17-night/day25-crosscloud'; H=D/'claude-0932/handoff'; Q=P/'day25-expansion'; sha=lambda p: hashlib.file_digest(open(p,'rb'),'sha256').hexdigest(); m=json.load(open(H/'MANIFEST.json'));assert sha(H/'MANIFEST.json')=='83318c62ba06e15d8918d80fd0754bcb14f191484394f34c35269fabb0d9f74e'; assert sha(D/'claude-0932/realized40k-ordered.u64')==m['digest_sha256']; assert sha(H/'devval.bits')==m['split_bitmap']['sha256'];x=np.memmap(D/'claude-0932/realized40k-ordered.u64',dtype='<u8',mode='r'); dev=np.unpackbits(np.fromfile(H/'devval.bits',dtype='u1'),bitorder='little')[:len(x)].astype(bool); parts=m['parts']; cursor=0
for p in parts:
 f=H/p['name']; assert sha(f)==p['sha256'] and p['row_start']==cursor; a=np.fromfile(f,'<u8');assert np.array_equal(a,x[cursor:cursor+p['rows']]);cursor+=p['rows']
assert cursor==len(x)==3549490
u=D/'claude-1114/available-claude-union-v4.u64';assert sha(u)=='89c3218445ff398a526dcb8aa38709cfde90a5edb4225bc40ac8f3cc36e3f48f';union=np.memmap(u,dtype='<u8',mode='r'); assert len(union)==11097280 and np.all(union[1:]>union[:-1]); st=P/'gen17-night/static-tech-fresh-20261225/full-path-keys.txt';assert sha(st)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50'; static=np.unique(np.array([int.from_bytes(bytes.fromhex(t)[:8],'little') for t in st.read_text().splitlines()],dtype='<u8'))
def hits(a,b):
 i=np.searchsorted(b,a);return (i<len(b))&(b[np.minimum(i,len(b)-1)]==a)
excluded=hits(x,union)|hits(x,static); assert int(excluded.sum())==34984
assert int((excluded&dev).sum())==4431 and int((excluded&~dev).sum())==30553
shards={r['name']:r for r in m['shards']}; prior=json.load(open(Q/'true20k-scale/FINAL-AUDIT.json')); e036=json.load(open(Q/'state-replacement-small/SPLIT-MANIFEST.json')); paths=[]
for sp in ('train_candidate','devval'):paths.append((Q/f'state-replacement-small/{sp}-TRUE20K-QUARANTINE.jsonl',e036['splits'][sp]['split_file_sha256'],sp))
for r in prior['parts']:paths.append((Q/f'true20k-scale/{r["part"]}/TRUE20K-QUARANTINE.jsonl',r['output_sha256'],'train_candidate'))
rows=collections.defaultdict(list);counts=collections.Counter();
for f,h,sp in paths:
 assert sha(f)==h
 for r in map(json.loads,f.open()):
  assert r['original_split']==sp;rows[r['source_shard']].append((sp,r['network_symmetry_sha256'],r.get('source_row_index'),r.get('source_shard_sha256'),r['game_id']));counts[sp]+=1
c=collections.Counter(); ids=set();gids=set()
for s,rr in rows.items():
 q=shards[s];v=x[q['row_start']:q['row_start']+q['rows']]; lut={int(k):i for i,k in enumerate(v)};assert len(lut)==len(v)
 for sp,h,index,d,g in rr:
  k=int.from_bytes(bytes.fromhex(h)[:8],'little');j=lut[k];assert index is None or j==index;assert d is None or d==q['source_sha256'];z=q['row_start']+j;assert bool(dev[z])==(sp=='devval');assert z not in ids and g not in gids;ids.add(z);gids.add(g);c['indexed' if index is not None else 'digest_only_legacy']+=1;c['shard_sha_pinned' if d else 'legacy_without_per_row_shard_sha']+=1;c[sp+'_excluded']+=int(excluded[z])
print(json.dumps({'handoff_manifest_sha256':sha(H/'MANIFEST.json'),'ordered_candidate_digest_sha256':m['digest_sha256'],'parts_exact':len(parts),'candidate_rows':len(x),'excluded_all':int(excluded.sum()),'excluded_train':int((excluded&~dev).sum()),'excluded_dev':int((excluded&dev).sum()),'source_shards_in_e045':len(rows),'e045_rows':dict(counts),'e045_exact_binding':dict(c),'unique_global_ordinals':len(ids),'unique_games':len(gids),'release_approved':False,'scope':'candidate membership and known endpoint exclusion only, not full-path coverage','missing':prior['missing_exclusions']},indent=2,sort_keys=True))
