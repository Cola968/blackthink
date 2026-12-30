"""Read-only final LMP EVAL_ONLY delta and immutable snapshot audit. Optional fresh small delta output."""
import pathlib,json,hashlib,collections,numpy as np,base64,sys
from final_v1_known_scope_filter_pinfix import canon,canon_independent,digest,search_sorted,gid_array,sha
p=pathlib.Path('blackthink-audit/ram72/night');root=p.parent
live=p/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';prev=p/'g4-h40-pawn-supplemental-20261230/new-delta.u64';lmp=root/'calibration/failure-screen-20261230/main-evasion-lmp-next/all-eval-only.hex'
pins={live:'0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720',prev:'633fc8696e3eb8a1589189bdb9cdc86836133d74a8f57c7b25c2366b183dfc55',lmp:'04660d172e8e5d51b18dd531253350e306fc314d0291315ae8747851bdc7967a'}
for f,h in pins.items():assert sha(f)==h,(f,sha(f))
a=np.memmap(live,dtype='<u8',mode='r');d=np.fromfile(prev,dtype='<u8');assert len(a)==28848045 and len(d)==90496 and (a[1:]>a[:-1]).all()and(d[1:]>d[:-1]).all()and not search_sorted(a,d).any()
keys=[bytes.fromhex(x)for x in lmp.read_text().splitlines()];assert len(keys)==len(set(keys))==4739 and all(len(k)==25 for k in keys)
ld=np.unique(digest(keys));new=ld[~(search_sorted(a,ld)|search_sorted(d,ld))]
def stream_hash(extra):
 h=hashlib.sha256();n=0;i=0
 for off in range(0,len(a),1000000):
  block=a[off:off+1000000];j=np.searchsorted(extra,block[-1],side='right')if off+len(block)<len(a)else len(extra)
  z=np.sort(np.concatenate([block,extra[i:j]]));assert(z[1:]>z[:-1]).all();h.update(z.astype('<u8',copy=False).tobytes());n+=len(z);i=j
 assert i==len(extra)and n==len(a)+len(extra)
 return n,h.hexdigest()
oldn,oldh=stream_hash(d);assert(oldn,oldh)==(28938541,'dbfaac272166416d1b9ba2381bc286dbfc932f0edb4b8efe00d81b9c3a52623f')
newn,newh=stream_hash(np.union1d(d,new));assert newn==oldn+len(new)
r=dict(status='LMP_ADDITIONAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING',source_sha=pins[lmp],source_keys=len(keys),source_digest_count=len(ld),old_union_count=oldn,old_union_sha=oldh,delta_count=len(new),delta_sha=hashlib.sha256(new.tobytes()).hexdigest(),merged_count=newn,merged_sha=newh,new_whole_source_gids=0)
print(json.dumps(r),flush=True)
out=None
if len(sys.argv)>1:
 out=pathlib.Path(sys.argv[1]);out.mkdir(mode=0o700);(out/'lmp-delta.u64').write_bytes(new.tobytes())
 if '--delta-only'in sys.argv:
  (out/'delta-only-receipt.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');sys.exit(0)
oldsm=p/'g4-smoke-exclusion-delta-20261230.json';gensm=p/'g4-generated-smoke-exclusion-delta-20261230.json';pg=p/'g4-smoke-source-whole-holds-20261230/source-gids.txt';hg=p/'g4-h40-depth-stability-20261230/freeze/eval-only-source-gids.txt'
for f,h in [(oldsm,'ad53174dd3b324c788b47b02dddfa2aa1397f0452a911c29b6852cd4bb4a9160'),(gensm,'1186ec0f23c600d60bd550e2f3536d06d10961ca70b75726c418eb8ade404410'),(pg,'d8bb0c4960390fdd47ac68cc034bcdda2d3de2993db6e836d2958da8737ce69c'),(hg,'64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0')]:assert sha(f)==h
def smread(f):
 x=json.loads(f.read_text());b=base64.b64decode(x['delta_u64_base64']);assert hashlib.sha256(b).hexdigest()==x['delta_sha'];v=np.frombuffer(b,dtype='<u8');assert search_sorted(a,v).all();return v
sm=smread(oldsm);gm=smread(gensm);pg=np.array([int(x)for x in pg.read_text().splitlines()],dtype='<u4');hg=np.array([int(x)for x in hg.read_text().splitlines()],dtype='<u4');assert len(pg)==18 and len(hg)==128
r['v1_v2']={};oldprev={'v1':3667297,'v2':873570}
for ver,mh in [('v1','d062ea6263fdd777e332a37193b43926971d5286cefbb7190c3b4f4269145398'),('v2','1941b5a763f9d1544f67a6e231a65852562fe314fe83f411b29c81d907f9b6ef')]:
 folder=p/f'g4-{ver}-private-draft-delivery-20261230';mp=folder/f'ram-g4-{ver}-delivery-manifest-20261230.json';assert sha(mp)==mh;m=json.loads(mp.read_text());cnt=collections.Counter();cells={}
 for f in sorted(folder.glob('*.btd')):
  assert sha(f)==m['files'][f.name]['sha256'];q=collections.Counter();raw=np.memmap(f,mode='r',dtype='u1').reshape(-1,32);assert len(raw)==m['files'][f.name]['rows']
  for j in range(0,len(raw),32768):
   z=raw[j:j+32768];k=canon(z);assert np.array_equal(k,canon_independent(z));ds=digest(k);ids=gid_array(z)
   mask=search_sorted(sm,ds).astype('u1') | (np.isin(ids,pg).astype('u1')<<1) | (search_sorted(gm,ds).astype('u1')<<2) | (search_sorted(d,ds).astype('u1')<<3) | (np.isin(ids,hg).astype('u1')<<4) | (search_sorted(new,ds).astype('u1')<<5)
   assert np.array_equal(search_sorted(a,ds),(mask&5)!=0)
   q.update(map(int,mask))
  assert sum(q.values())==len(raw);cells[f.name]={'exclusive_masks':dict(q),'prior_remaining':q[0]+q[32],'additional_lmp_excluded':q[32],'any_lmp_hit':sum(n for k,n in q.items()if k&32),'final_remaining':q[0]};cnt.update(q);print(ver,f.name,cells[f.name],flush=True)
 assert cnt[0]+cnt[32]==oldprev[ver]
 r['v1_v2'][ver]={'cells':cells,'exclusive_masks':dict(cnt),'original_snapshot':sum(cnt.values()),'prior_remaining':cnt[0]+cnt[32],'additional_lmp_excluded':cnt[32],'final_remaining':cnt[0]}
r['combined_prior']=sum(v['prior_remaining']for v in r['v1_v2'].values());r['combined_lmp_excluded']=sum(v['additional_lmp_excluded']for v in r['v1_v2'].values());r['combined_remaining']=sum(v['final_remaining']for v in r['v1_v2'].values());assert r['combined_prior']==4540867
r['mask_legend']={'1':'prior smoke digest','2':'prior whole GID','4':'generated smoke digest','8':'prior H40/pawn digest','16':'prior whole128 GIDs','32':'new LMP delta'}
# Matched H40/OLD paired rows exact source identities and non-CP bytes, both independently canonicalized.
pack=p/'g4-h40-own/final-matched-ab-quarantine';rf=pack/'receipt.json';pf=pack/'independent-proof.json';kf=pack/'retained-feature-orbits.bin'
assert sha(rf)=='8b0e7e94fce160adef5e33d2fc14a552d3e4599e0cbdee7c55f3be02bbdcab92'and sha(pf)=='62e3147353395902194f216dcb883334e8793ba175a9745bf0301dfb216720d8'and sha(kf)=='071a4dabfd5868aa20487084525ef681ad0fee255213cf97392db6aa2fed408f'
proof=json.loads(pf.read_text());assert proof['matched_rows']==72920 and proof['merged_union_sha']==oldh and proof['known_or_path_overlap']==0 and proof['whole_gid_overlap']==0
ms={}
for arm in ('OLD','H40'):
 mp=pack/arm/'manifest.json';assert sha(mp)==proof[arm+'_manifest_sha'];ms[arm]={x['file']:x for x in json.loads(mp.read_text())['files']}
assert set(ms['OLD'])==set(ms['H40']);kc=set();hrows=collections.Counter();held=collections.Counter();files={}
sg=p/'g4-v2-final-known-quarantine/sealed-source-gids.txt';assert sha(sg)=='95ecd6434dc450555a90bc71a63f0efdf49bd9b356cc19a5c55dce57d3106c42';allg=np.concatenate([pg,hg,np.array([int(x)for x in sg.read_text().splitlines()],dtype='<u4')])
for name,x in sorted(ms['H40'].items()):
 y=ms['OLD'][name];assert all(x[k]==y[k]for k in('rows','role','segment','batch','source_budget','split'))and y['paired_h40_sha']==x['sha256']
 hfile=pack/'H40'/name;ofile=pack/'OLD'/name;assert sha(hfile)==x['sha256']and sha(ofile)==y['sha256']
 hv=np.fromfile(hfile,dtype='u1').reshape(-1,32);ov=np.fromfile(ofile,dtype='u1').reshape(-1,32);assert len(hv)==len(ov)==x['rows']and np.array_equal(hv[:,:24],ov[:,:24])and np.array_equal(hv[:,26:],ov[:,26:])
 hk=canon(hv);ok=canon_independent(ov);assert np.array_equal(hk,ok)
 for k in hk:
  b=bytes(k);assert b not in kc;kc.add(b)
 ds=digest(hk);assert not(search_sorted(a,ds)|search_sorted(d,ds)|np.isin(gid_array(hv),allg)).any()
 hit=int(search_sorted(new,ds).sum());cell=f"{x['split']}|{x['role']}|{x['source_budget']}";hrows[cell]+=len(hv);held[cell]+=hit;files[name]={'prior_pairs':len(hv),'lmp_excluded_pairs':hit,'remaining_pairs':len(hv)-hit}
assert len(kc)==72920 and kf.read_bytes()==b''.join(sorted(kc))and sum(hrows.values())==72920
r['matched_H40_OLD']={'prior_pairs':72920,'lmp_excluded_pairs':sum(held.values()),'remaining_pairs':72920-sum(held.values()),'each_arm_same_exclusions':True,'cells':{k:{'prior_pairs':n,'lmp_excluded_pairs':held[k],'remaining_pairs':n-held[k]}for k,n in sorted(hrows.items())},'files':files}
print(json.dumps(r,sort_keys=True))
if out:(out/'receipt.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
