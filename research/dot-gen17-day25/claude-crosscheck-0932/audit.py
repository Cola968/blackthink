"""Read-only full known-path exclusion with new actual Claude path bytes. Never authorizes training."""
import collections,hashlib,json,pathlib,numpy as np
P=pathlib.Path(__file__).resolve().parent;D=P.parent;S=D.parent;B=S.parent
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest();M=S/'GEN17-NIGHT-CUMULATIVE-V60.json';A=S/'REALIZED-V4-INDEPENDENT-AUDIT-V48-20261225.json';assert sha(M)=='94f43a238f9aade9cc8badf56e1d0ddc870092372556d363de8292de261b1a19';assert sha(A)=='e6f62347d6c84d687ba1e6d471feb4846a7ce228acf3b4a678b163fbec5df4a4'
def u64(f,h,n):
 assert sha(f)==h
 a=np.fromfile(f,'<u8');assert len(a)==n and np.all(a[1:]>a[:-1]);return a
old=u64(D/'claude-known-union-v2.u64','9c5ac10c78124952324cdd150fbb990ea470d57193ac7e2d84917e1d7d3d9108',3582677);depth=u64(P/'depth-games.u64','759f6b29afdb7736bc5221ad312f23e84faebe10a739d2a964c7d8de9989288b',549408);earlier=u64(P/'earlier-session-games.u64','14f4aa641a0d2fa4c61d3571b908c33b0abfb2d8ce11e871b1194b86ec4b666c',6858490);cl=u64(P/'available-claude-union-v3.u64','c085afd52dbfb58f1ba96f4b5783eff97cf60dab8aa18d2786450b99044c0949',10883791);assert np.array_equal(np.unique(np.concatenate([old,depth,earlier])),cl)
H=B/'kaggle-partial-holdout';hist=np.union1d(u64(H/'tierA-positions.u64','aa570a3fcead1bb4e840c22bc51b206ea96760f83a545959d202ddbd9791f1cd',1716696),u64(H/'tierB-positions.u64','0025f1363cdf438bdc59ae8429572ce80eecfb11824d92db676a89f03613bfd8',766983));assert len(hist)==2469111
static=S/'static-tech-fresh-20261225/full-path-keys.txt';assert sha(static)=='5c9b474b58e4c2070298f7042ac7ce71b0f35b9a79f21d082e57dad914981a50';st=set(static.read_text().splitlines());assert len(st)==6023
m=json.loads(M.read_text());a=json.loads(A.read_text());stage=set(json.loads((B/'gen17-gpu-prep/GEN17-V4-realized-256297-quarantine/MASTER.json').read_text()).get('specifications',[])[i]['cohort']['file'].split('/')[0] for i in []) # use actual staged path names from available receipt
stage_names=set(pathlib.Path(k).parent.name for k in json.loads((D/'stage-exclusion-v2.json').read_text())['stage_source_sha256']);matches=S/'GEN17-DEEP-STAGED-10K-QUARANTINE/MATCHED-QUARANTINE.jsonl';assert sha(matches)=='0bc384c59b67b053f8f55bf19dd58df0e3300cf709383ff17c404347a4333407';matchkeys={json.loads(l)['network_symmetry_sha256'] for l in matches.open()};assert len(matchkeys)==9771

def hits(x,v):
 j=np.searchsorted(v,x);return (j<len(v))&(v[np.minimum(j,len(v)-1)]==x)
C=collections.Counter();phase=collections.Counter();spl=collections.Counter();stagec=collections.Counter();matched=collections.Counter();n=0;shards=[];all_splits=[];seen=set();pout=P/'realized40k-ordered.u64';parts_dir=P/'handoff';parts_dir.mkdir(exist_ok=True)
with pout.open('wb') as out:
 for s in m['shards']:
  name=s['name'];sa=a['shards'].get(name)
  if sa is None:continue
  f=S/name/'retained.jsonl';assert sha(f)==s['retained_sha256']==sa['rows_sha256'];rows=[json.loads(l) for l in f.open()];assert len(rows)==s['counts']['retained'];keys=[r['network_symmetry_sha256'] for r in rows];x=np.fromiter((int.from_bytes(bytes.fromhex(t)[:8],'little') for t in keys),'<u8',len(keys));out.write(x.tobytes());ss=np.array([r['split']=='devval' for r in rows]);all_splits.append(ss);o=hits(x,old);d=hits(x,depth);e=hits(x,earlier);h=hits(x,hist);staticflag=np.array([k in st for k in keys]);u=o|d|e;assert np.array_equal(u,hits(x,cl));previous=o|h|staticflag;combined=u|h|staticflag;new=combined&~previous
  for i,r in enumerate(rows):
   sp=r['split'];spl[(sp,'gross')]+=1;phase[(sp,r['phase'],'gross')]+=1;C['old']+=bool(o[i]);C['depth']+=bool(d[i]);C['earlier']+=bool(e[i]);C['historic']+=bool(h[i]);C['static']+=bool(staticflag[i]);C['claude_union']+=bool(u[i]);C['previous_union']+=bool(previous[i]);C['combined_union']+=bool(combined[i]);C['new_exclusions']+=bool(new[i]);spl[(sp,'excluded')]+=bool(combined[i]);spl[(sp,'new_exclusions')]+=bool(new[i]);phase[(sp,r['phase'],'excluded')]+=bool(combined[i]);
   if name in stage_names:stagec[(sp,'gross')]+=1;stagec[(sp,'excluded')]+=bool(combined[i]);stagec[(sp,'new_exclusions')]+=bool(new[i])
   if keys[i] in matchkeys:matched[(sp,'gross')]+=1;matched[(sp,'excluded')]+=bool(combined[i]);matched[(sp,'new_exclusions')]+=bool(new[i]);seen.add(keys[i])
  shards.append({'name':name,'row_start':n,'rows':len(rows),'source_sha256':sha(f),'excluded':int(combined.sum()),'new_exclusions':int(new.sum())});n+=len(rows)
assert n==3549490 and len(seen)==9771 and sum(v for (k,c),v in stagec.items() if c=='gross')==256297;assert C['previous_union']==25032
split_bits=np.packbits(np.concatenate(all_splits),bitorder='little');(parts_dir/'devval.bits').write_bytes(split_bits.tobytes());
# only canonical uint64 digests, no board positions, scores, games or nets; preserve manifest shard and row order.
parts=[];count=0
with pout.open('rb') as f:
 while True:
  b=f.read(600000)
  if not b:break
  assert len(b)%8==0;name=f'part{len(parts):03d}.u64';p=parts_dir/name;p.write_bytes(b);parts.append({'name':name,'row_start':count,'rows':len(b)//8,'bytes':len(b),'sha256':sha(p)});count+=len(b)//8
assert count==n
manifest={'schema':'bt-canon-1 uint64 LE SHA256 prefix, original immutable source order within V60 realized shards','training_authorized':False,'release_approved':False,'research_only':True,'rows':n,'digest_sha256':sha(pout),'parts':parts,'split_bitmap':{'file':'devval.bits','sha256':sha(parts_dir/'devval.bits'),'bytes':len(split_bits),'bitorder':'little, bit1=devval bit0=train_candidate; trailing pad zeros'},'source_manifest_sha256':sha(M),'legal_audit_sha256':sha(A),'shards':[{k:s[k] for k in ('name','row_start','rows','source_sha256')} for s in shards]};(parts_dir/'MANIFEST.json').write_text(json.dumps(manifest,indent=2,sort_keys=True));
def fmt(c):return {'/'.join(k):int(v) for k,v in c.items()}
report={'status':'PARTIAL_READONLY_NO_TRAIN_OR_CHAMPION_AUTHORIZATION','training_authorized':False,'rows':n,'claude_union_count':len(cl),'claude_union_sha256':sha(P/'available-claude-union-v3.u64'),'counts':dict(C),'remaining':n-C['combined_union'],'split':fmt(spl),'phase':fmt(phase),'stage256297':fmt(stagec),'matched9771':fmt(matched),'handoff_sha256':sha(parts_dir/'MANIFEST.json'),'shards':shards,'missing':['Kaggle external600 raw-byte digests/receipt','Kaggle prior15 raw-byte digests/receipt','ongoing Claude timed confirmation paths and full replay independently verified','8 local sealed holdouts','global cross-cloud join']};(P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print('REPORT',sha(P/'REPORT.json'),json.dumps({k:v for k,v in report.items() if k!='shards'}),flush=True);print('HANDOFF',len(parts),n,manifest['digest_sha256'],sha(parts_dir/'MANIFEST.json'),flush=True)
