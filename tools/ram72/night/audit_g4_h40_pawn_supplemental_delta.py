import pathlib, json, numpy as np, hashlib, base64, collections, sys
from final_v1_known_scope_filter_pinfix import canon,canon_independent,digest,search_sorted,gid_array,sha
p=pathlib.Path('blackthink-audit/ram72/night'); e=p.parent/'endgame'
base=p/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64'
pins={str(base):'0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720',str(base.parent/'receipt.json'):'2086cc8fb81c99851576696c7a2ee3c9e8200ee759769ad69c659c9c6f568521'}
sources={e/'pawn-king-tempo-rfp-20261230/root-depth-and-pawn-source-eval-only-orbits.hex':('3e1babae9537b45e7109933c20a594386a642afb10c12c8a01fee4a4b7b48d67',44487),p/'g4-h40-warm-replay-20261230/audit/combined-depth-and-warm-eval-only-orbits.hex':('56d0265687e8ac771288b3072bc4f21eac3d973f17a0ac69d0a02c168312a61f',47299),p/'g4-h40-depth-stability-20261230/freeze/source-full-paths.hex':('5a3cba5547b8e4f6b1b1960a17b39c49a5ade28e580492f741e905350b314451',17529)}
gp=p/'g4-h40-depth-stability-20261230/freeze/eval-only-source-gids.txt'; pins[str(gp)]='64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0'
g=np.array([int(x) for x in gp.read_text().splitlines()],dtype='<u4'); assert len(g)==128 and len(np.unique(g))==128
for f,h in pins.items():assert sha(pathlib.Path(f))==h,(f,sha(pathlib.Path(f)))
a=np.memmap(base,dtype='<u8',mode='r');assert len(a)==28848045 and (a[1:]>a[:-1]).all()
src={}; alls=set()
for f,(h,n) in sources.items():
 assert sha(f)==h
 ks=[bytes.fromhex(x) for x in f.read_text().splitlines()]; assert len(ks)==len(set(ks))==n and all(len(k)==25 for k in ks)
 ds=np.unique(digest(ks));src[str(f)]={'sha':h,'exact_keys':n,'new_vs_base':int((~search_sorted(a,ds)).sum())};alls.update(ks)
d=np.unique(digest(alls));d=d[~search_sorted(a,d)]
hh=hashlib.sha256();count=0;i=0
for l in range(0,len(a),1000000):
 b=a[l:l+1000000];j=np.searchsorted(d,b[-1],side='right') if l+len(b)<len(a) else len(d)
 v=np.sort(np.concatenate([b,d[i:j]]));assert (v[1:]>v[:-1]).all();hh.update(v.astype('<u8',copy=False).tobytes());count+=len(v);i=j
assert count==len(a)+len(d) and i==len(d)
old=json.loads((p/'g4-smoke-exclusion-delta-20261230.json').read_text()); gen=json.loads((p/'g4-generated-smoke-exclusion-delta-20261230.json').read_text())
print('delta keys',len(d),'SHA',hashlib.sha256(d.tobytes()).hexdigest(),'merged',count,hh.hexdigest(),'source',src,'old keys',list(old),flush=True)
if len(sys.argv)>1:
 out=pathlib.Path(sys.argv[1]);out.mkdir(mode=0o700);(out/'new-delta.u64').write_bytes(d.tobytes());(out/'whole-source-gids.txt').write_bytes(gp.read_bytes())
else:out=None
result={'status':'ADDITIONAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING','source':src,'old_union_sha':pins[str(base)],'base_count':len(a),'delta_count':len(d),'delta_sha':hashlib.sha256(d.tobytes()).hexdigest(),'merged_count':count,'merged_sha':hh.hexdigest(),'gids_sha':pins[str(gp)],'gids_count':len(g)}
if '--delta-only' in sys.argv:
 assert out is not None
 (out/'delta-only-receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 print(json.dumps(result,sort_keys=True));sys.exit(0)
# prior smoke delta exact bytes and GID list
prev_gid=p/'g4-smoke-source-whole-holds-20261230/source-gids.txt';pg=np.array([int(x) for x in prev_gid.read_text().splitlines()],dtype='<u4')
assert sha(prev_gid)=='d8bb0c4960390fdd47ac68cc034bcdda2d3de2993db6e836d2958da8737ce69c'
for x in (old,gen):
 b=base64.b64decode(x['delta_u64_base64']);assert hashlib.sha256(b).hexdigest()==x['delta_sha'];assert search_sorted(a,np.frombuffer(b,dtype='<u8')).all()
sm=np.frombuffer(base64.b64decode(old['delta_u64_base64']),dtype='<u8');gm=np.frombuffer(base64.b64decode(gen['delta_u64_base64']),dtype='<u8')
result['v1_v2']={}
for ver in ('v1','v2'):
 folder=p/f'g4-{ver}-private-draft-delivery-20261230'; m=json.loads((folder/f'ram-g4-{ver}-delivery-manifest-20261230.json').read_text()); cnt=collections.Counter(); cells={}
 for f in sorted(folder.glob('*.btd')):
  assert sha(f)==m['files'][f.name]['sha256'];q=collections.Counter(); raw=np.memmap(f,mode='r',dtype='u1').reshape(-1,32);assert len(raw)==m['files'][f.name]['rows']
  for j in range(0,len(raw),32768):
   r=raw[j:j+32768];k=canon(r);assert np.array_equal(k,canon_independent(r));dig=digest(k);ids=gid_array(r)
   mask=search_sorted(sm,dig).astype('u1') | (np.isin(ids,pg).astype('u1')<<1) | (search_sorted(gm,dig).astype('u1')<<2) | (search_sorted(d,dig).astype('u1')<<3) | (np.isin(ids,g).astype('u1')<<4)
   # full current union ensures no missed prior source coverage
   assert np.array_equal(search_sorted(a,dig), (mask&5)!=0)
   q.update(map(int,mask))
  assert sum(q.values())==len(raw);cells[f.name]=dict(q);cnt.update(q);print(ver,f.name,dict(q),flush=True)
 result['v1_v2'][ver]={'cells':cells,'exclusive_mask_counts':dict(cnt),'original_snapshot':sum(cnt.values()),'remaining':cnt[0]}
result['remaining_combined']=sum(v['remaining']for v in result['v1_v2'].values())
result['mask_legend']={'1':'prior smoke digest','2':'prior whole GID','4':'generated smoke digest','8':'new digest delta','16':'new whole 128 H40 GID'}
if out:(out/'receipt.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps(result,sort_keys=True))
