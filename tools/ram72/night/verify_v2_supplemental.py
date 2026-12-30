"""Read-only independent proof of composable V2 supplemental quarantine.
No raw games replayed except previous independent sealed receipt is pinned.
"""
import argparse,collections,hashlib,json,math,pathlib,struct
import numpy as np
from verify_night_selfplay import REC,sha
P=struct.Struct('<HIIH')
QSOC='b3b7ebc7225eb5979fd6954e0c134a409f5b5e963caf22db61b6bd479fa7422c'
def req(v,m):
 if not v:raise RuntimeError(m)
def get(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def member(arr,vs):
 vs=np.asarray(vs,dtype='<u8');i=np.searchsorted(arr,vs)
 return (i<len(arr))&(arr[np.minimum(i,len(arr)-1)]==vs)
def sorted_digest(p):
 req(p.stat().st_size>0 and p.stat().st_size%8==0,'digest width');a=np.memmap(p,mode='r',dtype='<u8');req(np.all(a[1:]>a[:-1]),'digest order');return a
def all_members(a,b):
 for i in range(0,len(b),1000000):req(member(a,b[i:i+1000000]).all(),'required digest missing')
def canonical_record(row):
 occ,n,cp,wdl,stm,gid=REC.unpack(row);req(stm in (0,1)and wdl in (0,1,2)and abs(cp)<4000,'raw label bounds')
 pos=[];z=occ
 while z:
  bit=z&-z;sq=bit.bit_length()-1;i=len(pos);req(i<32,'piece count');v=(n[i//2]>>(4*(i%2)))&15
  req(v<12,'piece nibble');pos.append((sq,v));z^=bit
 req(sum(v==5 for _,v in pos)==sum(v==11 for _,v in pos)==1,'kings')
 req(all(((n[i//2]>>(4*(i%2)))&15)==0 for i in range(len(pos),32)),'spare nibble')
 ks=[]
 for flip,swap in ((0,False),(7,False),(56,True),(63,True)):
  bits=0;a=bytearray(16)
  for i,(sq,v)in enumerate(sorted((s^flip,(t+6)%12 if swap else t)for s,t in pos)):
   bits|=1<<sq;a[i//2]|=v<<(4*(i%2))
  ks.append(struct.pack('<Q16sB',bits,a,stm^swap))
 return min(ks),gid
def main():
 a=argparse.ArgumentParser()
 for k in ('initial','initial-proof','base-union','supplement'):a.add_argument('--'+k,type=pathlib.Path,required=True)
 a.add_argument('--out',type=pathlib.Path);a=a.parse_args();i=a.initial.resolve();s=a.supplement.resolve();r=get(i/'receipt.json');pr=get(a.initial_proof);z=get(s/'supplemental-receipt.json')
 req(z['status']=='V2_SUPPLEMENTAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING'and z['initial_path']==str(i)and z['initial_receipt_sha']==sha(i/'receipt.json')and z['initial_independent_proof_sha']==sha(a.initial_proof)and pr['status']=='INDEPENDENT_V2_FINAL_QUARANTINE_VERIFIED_NO_TRAINING'and pr['filter_receipt_sha']==z['initial_receipt_sha']and pr['final_rows']==r['final_quarantine_rows']==z['initial_kept']and pr['source_rows']==z['source_retained']==924420,'initial independent receipt binding')
 for path,table in ((i,r['output']),(s,z['output'])):
  req(set(table)=={p.name for p in path.iterdir()if p.is_file()and p.name not in ('receipt.json','supplemental-receipt.json')},'artifact inventory')
  for n,x in table.items():req(sha(path/n)==x['sha256']and (path/n).stat().st_size==x['bytes'],'artifact hash mismatch '+n)
 req(z['sealed_unchanged']=={k:x for k,x in r['output'].items()if k.startswith('sealed-')}and z['original_dispositions_sha']==r['output']['excluded-rows.jsonl']['sha256']and z['initial_masks']==r['exclusive_masks'],'prior immutable holds')
 base=sorted_digest(a.base_union);union=sorted_digest(s/'known-all-digests.u64');req(sha(a.base_union)==r['union_sha']==z['base_union_sha']and len(base)==z['base_union_digests']==r['union_digests']and sha(s/'known-all-digests.u64')==z['new_union_sha']and len(union)==z['new_union_digests'],'digest receipts')
 allkeys=set();otherkeys=set();seal_keys=None;qs=0
 for spec in z['source_key_counts']:
  p=pathlib.Path(spec['path']);req(sha(p)==spec['sha256'],'exact source key hash')
  keys=[bytes.fromhex(l.strip())for l in p.open()];req(len(keys)==len(set(keys))==spec['key_count']and all(len(k)==25 for k in keys),'exact source key scope')
  if spec['kind']=='sealed-audit-full-paths':
   req(p.resolve()==(i/'sealed-eval-only-full-paths.hex').resolve()and seal_keys is None and len(keys)==r['sealed_full_path_keys'],'sealed exact source identity');seal_keys=set(keys)
  else:otherkeys.update(keys)
  if spec['sha256']==QSOC:req(len(keys)==46780,'QSOC count');qs+=1
  allkeys.update(keys)
 req(seal_keys is not None and qs>=1 and len(allkeys)==z['distinct_added_source_orbits'],'required source inventory')
 extras=np.unique(np.fromiter((digest(k)for k in allkeys),dtype='<u8',count=len(allkeys)));other=np.unique(np.fromiter((digest(k)for k in otherkeys),dtype='<u8',count=len(otherkeys)));added=int((~member(base,extras)).sum())
 all_members(union,base);all_members(union,extras);req(len(base)+added==len(union)and added==z['new_digests'],'union exact no-attested-extras conservation')
 seal_ids={int(l)for l in(i/'sealed-source-gids.txt').read_text().splitlines()};req(len(seal_ids)==1000,'whole sample GIDs')
 src={x['source_id']:x for x in r['source_files']};source_counts=collections.Counter();counts={};finalkeys=collections.defaultdict(set);allinitial=set();allrows=0;removed_total=0
 with (s/'supplemental-excluded-rows.jsonl').open()as ef:
  for n in sorted(i.glob('QUARANTINE-*.btd')):
   bname=n.name;budget=int(bname.split('-n')[1].split('-')[0]);ct=held=0
   with n.open('rb')as f,(i/(bname+'.provenance.bin')).open('rb')as pf,(s/bname).open('rb')as o,(s/(bname+'.provenance.bin')).open('rb')as op:
    while True:
     data=f.read(REC.size*8192);pv=pf.read(P.size*8192)
     if not data:req(not pv,'prior provenance tail');break
     req(len(data)%REC.size==0 and len(pv)==len(data)//REC.size*P.size,'row/prv width')
     rows=[data[j:j+REC.size]for j in range(0,len(data),REC.size)];keys=[];ids=[]
     for row in rows:
      k,gid=canonical_record(row);req(k not in allinitial and k not in seal_keys and gid not in seal_ids,'initial duplicate or sealed leak');allinitial.add(k);keys.append(k);ids.append(gid)
     ds=[digest(k)for k in keys];req(not member(base,ds).any(),'initial retained overlaps initial union');mask=member(union,ds);keep=[];keep_p=[]
     for j,(row,k,gid,hit)in enumerate(zip(rows,keys,ids,mask)):
      prb=pv[j*P.size:(j+1)*P.size];sid,idx,pgid,ply=P.unpack(prb);req(gid==pgid and sid in src and src[sid]['file']==bname and idx<src[sid]['source_rows']and 8<=ply<=420,'source row identity');ct+=1
      if hit:
       line=ef.readline();req(bool(line),'missing supplemental removal');e=json.loads(line);req(e==dict(source_id=sid,row_index=idx,gid=gid,source_ply=ply,mask=8,protected_orbit=k.hex(),row_sha256=hx(row)),'supplemental exact removal mismatch')
       held+=1;source_counts[sid]+=1
      else:
       keep.append(row);keep_p.append(prb);req(k not in finalkeys[budget],'supplemental duplicate');finalkeys[budget].add(k)
     expect=b''.join(keep);expect_p=b''.join(keep_p);req(o.read(len(expect))==expect and op.read(len(expect_p))==expect_p,'byte-for-byte supplemental retention/provenance')
    req(not o.read(1)and not op.read(1),'output trailing rows')
   d=z['files'][bname];req(d['initial']==ct and d['additional_held']==held and d['retained']==ct-held,'file count mismatch');counts[bname]=(ct,held);allrows+=ct;removed_total+=held
  req(not ef.readline(),'extra removal sidecar rows')
 req(set(counts)==set(z['files'])and allrows==z['initial_kept']and removed_total==z['supplemental_held']and allrows-removed_total==z['final_kept'],'complete row conservation')
 req((i/'retained-feature-orbits.bin').read_bytes()==b''.join(sorted(allinitial)),'initial orbit set actual rows')
 req(not(finalkeys[10000]&finalkeys[20000])and(s/'retained-feature-orbits.bin').read_bytes()==b''.join(sorted(finalkeys[10000]|finalkeys[20000])),'final exact orbit set')
 for b in (10000,20000):req((s/f'retained-n{b}-orbits.bin').read_bytes()==b''.join(sorted(finalkeys[b]))and len(finalkeys[b])==z['per_budget'][str(b)]['retained'],'budget exact orbit set')
 req(all(x['supplemental_held']==source_counts[x['source_id']]and x['initial_kept']==src[x['source_id']]['kept']and x['initial_kept']-x['supplemental_held']==x['final_kept']for x in z['source_rows']),'per-source disposition')
 # Independent sample overlap recount, never reselect or train.
 sm=[json.loads(l)for l in(i/'sealed-source-manifest.jsonl').open()];smap={x['gid']:x for x in sm};req(set(smap)==seal_ids,'sealed selection unchanged')
 sc=collections.defaultdict(collections.Counter)
 for l in(i/'sealed-row-provenance.jsonl').open():
  x=json.loads(l);k=bytes.fromhex(x['feature_orbit']);row=bytes.fromhex(x['row_hex']);derived,gid=canonical_record(row);req(derived==k and gid==x['gid']in seal_ids and hx(row)==x['row_sha256'],'sealed row orbit')
  d=digest(k);old=bool(member(base,[d])[0]);new=bool(member(other,[d])[0]);req(old==x['known_scope_protected']and bool(member(union,[d])[0]),'sealed known masks')
  q=sc[gid];q['original_retained']+=1;q['initial_known']+=old;q['new_test_hit_total']+=new;q['new_test_hit_previously_remaining']+=new and not old;q['remaining_before_self_hold']+=not(old or new)
 reviews=[json.loads(l)for l in(s/'sealed-new-protection-review.jsonl').open()];req(len(reviews)==1000 and {x['gid']for x in reviews}==seal_ids,'sealed review scope');summary=collections.Counter();newgames=lost=0
 for e in reviews:
  gid=e['gid'];x=smap[gid];q=sc[gid];summary.update(q);newgames+=q['new_test_hit_previously_remaining']>0;lost+=q['remaining_before_self_hold']==0
  req(e==dict(gid=gid,budget=x['budget'],rank=x['rank'],original_retained=q['original_retained'],initial_known_protected=q['initial_known'],initial_remaining=x['sealed_rows_after_known'],new_test_overlap_total=q['new_test_hit_total'],new_test_overlap_previous_remaining=q['new_test_hit_previously_remaining'],remaining_before_deliberate_self_hold=q['remaining_before_self_hold'],final_training_rows=0,eligibility='NATURAL_ELIGIBLE_AUDIT_ONLY_UNCHANGED',reselected=False),'sealed supplemental review mismatch')
 req(z['sealed_supplemental_review']==dict(sample_games=1000,sample_rows=dict(summary),games_with_new_overlap=newgames,games_losing_all_pre_self_hold_rows=lost,all_training_rows=0,reselected=False),'sealed summary mismatch')
 result=dict(status='INDEPENDENT_V2_SUPPLEMENTAL_VERIFIED_NO_TRAINING',initial_kept=allrows,additional_held=removed_total,final_kept=allrows-removed_total,final_known_overlap=0,final_sealed_overlap=0,sealed_games=1000,sealed_games_new_overlap=newgames,sealed_games_no_remaining_pre_self_hold=lost,new_union_sha=z['new_union_sha'],new_union_digests=len(union),supplemental_receipt_sha=sha(s/'supplemental-receipt.json'),note='Exact original bytes/provenance conserved; prior sample frozen, audit-only. Historical holdouts incomplete, no training release.')
 if a.out:
  with a.out.open('x')as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
 print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
