"""Composable supplemental known-scope V2 quarantine filter.
Input is independently verified immutable V2 pack, no raw trajectories replayed.
No label edits; existing sealed 500+500 remains unchanged, EVAL_ONLY and excluded.
"""
import argparse,collections,hashlib,json,os,pathlib,struct
import chess,numpy as np
from verify_night_selfplay import orbit,packed,board_from_key,REC,sha
QSOC='b3b7ebc7225eb5979fd6954e0c134a409f5b5e963caf22db61b6bd479fa7422c'
PROV=struct.Struct('<HIIH')
def req(v,m):
 if not v:raise RuntimeError(m)
def get(p):return json.loads(p.read_bytes())
def hx(b):return hashlib.sha256(b).hexdigest()
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def member(arr,vs):
 vs=np.asarray(vs,dtype='<u8');i=np.searchsorted(arr,vs)
 return (i<len(arr))&(arr[np.minimum(i,len(arr)-1)]==vs)
def dump(p,d):
 with p.open('x')as f:json.dump(d,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
def write_jsonl(f,x):f.write(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n')
def sorted_digest(path):
 req(path.stat().st_size>0 and path.stat().st_size%8==0,'digest file width')
 a=np.memmap(path,mode='r',dtype='<u8');req(np.all(a[1:]>a[:-1]),'digest ordering')
 return a
def all_members(a,b,chunk=1_000_000):
 for i in range(0,len(b),chunk):req(member(a,b[i:i+chunk]).all(),'required digest missing')
def hexkeys(p,pin):
 req(sha(p)==pin,'exact key source hash '+str(p));ks=[]
 for line in p.open():
  t=line.strip();req(len(t)==50 and t==t.lower(),'orbit hex width');ks.append(bytes.fromhex(t))
 req(len(ks)==len(set(ks)),'duplicate source oracle keys '+str(p))
 return ks
def merge(base,extra,out):
 # All old values retained; add only genuinely new digests. Stream bounded sorted chunks.
 missing=extra[~member(base,extra)];j=0;last=None;count=0
 with out.open('xb')as f:
  for i in range(0,len(base),1_000_000):
   c=base[i:i+1_000_000];e=int(np.searchsorted(missing,c[-1],side='right'))
   z=np.union1d(c,missing[j:e]) if e>j else c
   req(last is None or int(z[0])>last,'merge order');z.astype('<u8',copy=False).tofile(f);last=int(z[-1]);count+=len(z);j=e
  if j<len(missing):
   z=missing[j:];req(last is None or int(z[0])>last,'tail order');z.astype('<u8',copy=False).tofile(f);count+=len(z)
  f.flush();os.fsync(f.fileno())
 req(count==len(base)+len(missing),'digest conservation')
 a=sorted_digest(out);req(len(a)==count,'digest output count');all_members(a,base);all_members(a,extra)
 return a,len(missing)
def filter_orbit_inventory(path,out,union):
 hits=set();count=0;prev=None
 with path.open('rb')as f,out.open('xb')as dest:
  while True:
   raw=f.read(25*100000)
   if not raw:break
   req(len(raw)%25==0,'binary orbit inventory width')
   ks=[raw[i:i+25]for i in range(0,len(raw),25)]
   req(all(ks[i-1]<ks[i]for i in range(1,len(ks)))and(prev is None or prev<ks[0]),'orbit sorted input')
   prev=ks[-1];mask=member(union,[digest(k)for k in ks])
   dest.write(b''.join(k for k,h in zip(ks,mask)if not h));hits.update(k for k,h in zip(ks,mask)if h);count+=len(ks)
  dest.flush();os.fsync(dest.fileno())
 return hits,count
def variant_map(keys):
 m={}
 for k in keys:
  b=board_from_key(k);req(orbit(b)==k,'noncanonical input orbit')
  h=b.transform(chess.flip_horizontal)
  for q in (b,h,b.mirror(),h.mirror()):
   v=packed(q);req(v not in m or m[v]==k,'orbit alias conflict');m[v]=k
 return m
def main():
 a=argparse.ArgumentParser()
 for k in ('initial','initial-proof','base-union','out'):a.add_argument('--'+k,type=pathlib.Path,required=True)
 a.add_argument('--initial-proof-sha',required=True);a.add_argument('--hex-source',action='append',default=[],required=True);a=a.parse_args()
 initial=a.initial.resolve();basepath=a.base_union.resolve();out=a.out.resolve();req(not out.exists()and initial.is_dir(),'fresh supplemental output')
 r=get(initial/'receipt.json');pr=get(a.initial_proof);req(sha(a.initial_proof)==a.initial_proof_sha and pr['status']=='INDEPENDENT_V2_FINAL_QUARANTINE_VERIFIED_NO_TRAINING'and pr['filter_receipt_sha']==sha(initial/'receipt.json')and pr['source_rows']==r['source_retained']==924420 and pr['final_rows']==r['final_quarantine_rows']and pr['union_sha']==r['union_sha']==sha(basepath),'initial independent proof binding')
 for n,x in r['output'].items():
  p=initial/n;req(p.is_file()and sha(p)==x['sha256']and p.stat().st_size==x['bytes'],'initial artifact changed '+n)
 req(set(r['output'])=={p.name for p in initial.iterdir()if p.is_file()and p.name!='receipt.json'},'initial inventory')
 spec=[(str(initial/'sealed-eval-only-full-paths.hex'),r['output']['sealed-eval-only-full-paths.hex']['sha256'],'sealed-audit-full-paths')]
 for z in a.hex_source:
  path,pin=z.rsplit('::',1);spec.append((str(pathlib.Path(path).resolve()),pin,'new-EVAL_ONLY'))
 req(any(pin==QSOC for _,pin,_ in spec),'QSOrdinaryCap exact source required')
 allkeys=set();otherkeys=set();sources=[]
 for path,pin,kind in spec:
  ks=hexkeys(pathlib.Path(path),pin);req(kind!='sealed-audit-full-paths'or len(ks)==r['sealed_full_path_keys'],'seal count');req(pin!=QSOC or len(ks)==46780,'QSOC count')
  allkeys.update(ks)
  if kind!='sealed-audit-full-paths':otherkeys.update(ks)
  sources.append(dict(path=path,sha256=pin,kind=kind,key_count=len(ks)))
 extras=np.unique(np.fromiter((digest(k)for k in allkeys),dtype='<u8',count=len(allkeys)));base=sorted_digest(basepath);req(len(base)==r['union_digests'],'initial union count')
 out.mkdir(exist_ok=False);up=out/'known-all-digests.u64';union,added=merge(base,extras,up)
 # Report true new external/diagnostic intersections separately from deliberate sample self-hold.
 other=np.unique(np.fromiter((digest(k)for k in otherkeys),dtype='<u8',count=len(otherkeys)));sealed_manifest=[json.loads(l)for l in(initial/'sealed-source-manifest.jsonl').open()];smap={x['gid']:x for x in sealed_manifest};req(len(smap)==1000,'sealed game manifest count')
 sc=collections.defaultdict(collections.Counter)
 for l in(initial/'sealed-row-provenance.jsonl').open():
  x=json.loads(l);gid=x['gid'];key=bytes.fromhex(x['feature_orbit']);row=bytes.fromhex(x['row_hex']);d=digest(key);req(gid in smap and REC.unpack(row)[-1]==gid and hx(row)==x['row_sha256'],'sealed row receipt');initial_known=bool(member(base,[d])[0]);req(initial_known==x['known_scope_protected'],'sealed initial known mask');new=bool(member(other,[d])[0]);req(bool(member(union,[d])[0]),'sealed path absent final union');c=sc[gid];c['original_retained']+=1;c['initial_known']+=initial_known;c['new_test_hit_total']+=new;c['new_test_hit_previously_remaining']+=new and not initial_known;c['remaining_before_self_hold']+=not(initial_known or new)
 sample_summary=collections.Counter();sample_lost_all=0;sample_new_overlap_games=0
 with (out/'sealed-new-protection-review.jsonl').open('x')as f:
  for x in sealed_manifest:
   gid=x['gid'];c=sc[gid];req(c['original_retained']==x['original_retained_rows']and c['original_retained']-c['initial_known']==x['sealed_rows_after_known'],'sealed sample row conservation');sample_summary.update(c);sample_lost_all+=c['remaining_before_self_hold']==0;sample_new_overlap_games+=c['new_test_hit_previously_remaining']>0
   write_jsonl(f,dict(gid=gid,budget=x['budget'],rank=x['rank'],original_retained=c['original_retained'],initial_known_protected=c['initial_known'],initial_remaining=x['sealed_rows_after_known'],new_test_overlap_total=c['new_test_hit_total'],new_test_overlap_previous_remaining=c['new_test_hit_previously_remaining'],remaining_before_deliberate_self_hold=c['remaining_before_self_hold'],final_training_rows=0,eligibility='NATURAL_ELIGIBLE_AUDIT_ONLY_UNCHANGED',reselected=False))
 drop,initial_count=filter_orbit_inventory(initial/'retained-feature-orbits.bin',out/'retained-feature-orbits.bin',union);req(initial_count==r['final_quarantine_rows'],'initial orbit count')
 by_budget={};drop_budget={}
 for b in (10000,20000):
  hits,count=filter_orbit_inventory(initial/f'retained-n{b}-orbits.bin',out/f'retained-n{b}-orbits.bin',union);drop_budget[b]=hits;by_budget[str(b)]={'initial':count,'additional_held':len(hits),'retained':count-len(hits)}
 req(not(drop_budget[10000]&drop_budget[20000])and drop_budget[10000]|drop_budget[20000]==drop and sum(z['initial']for z in by_budget.values())==initial_count,'budget key conservation')
 rawmap=variant_map(drop);actual_hits=set();per_source=collections.Counter();files={};seen_original=set();allrows=0
 src={x['source_id']:x for x in r['source_files']}
 with (out/'supplemental-excluded-rows.jsonl').open('x')as removed:
  for n in sorted(initial.glob('QUARANTINE-*.btd')):
   bname=n.name;budget=int(bname.split('-n')[1].split('-')[0]);prv=initial/(bname+'.provenance.bin');ct=held=0
   with n.open('rb')as f,prv.open('rb')as pf,(out/bname).open('xb')as o,(out/(bname+'.provenance.bin')).open('xb')as op:
    while True:
     data=f.read(REC.size*8192);pv=pf.read(PROV.size*8192)
     if not data:req(not pv,'provenance trailing bytes');break
     req(len(data)%REC.size==0 and len(pv)==len(data)//REC.size*PROV.size,'row/provenance length')
     keep=[];keep_p=[]
     for i in range(len(data)//REC.size):
      row=data[i*REC.size:(i+1)*REC.size];prb=pv[i*PROV.size:(i+1)*PROV.size];sid,j,gid,ply=PROV.unpack(prb);ss=src[sid]
      req(ss['file']==bname and j<ss['source_rows']and REC.unpack(row)[-1]==gid and 8<=ply<=420 and (sid,j)not in seen_original,'source row binding');seen_original.add((sid,j));ct+=1
      k=rawmap.get(row[:24]+row[27:28])
      if k is None:keep.append(row);keep_p.append(prb);continue
      req(k in drop_budget[budget]and k not in actual_hits,'unexpected supplemental key');actual_hits.add(k);held+=1;per_source[sid]+=1
      write_jsonl(removed,dict(source_id=sid,row_index=j,gid=gid,source_ply=ply,mask=8,protected_orbit=k.hex(),row_sha256=hx(row)))
     o.write(b''.join(keep));op.write(b''.join(keep_p))
    o.flush();os.fsync(o.fileno());op.flush();os.fsync(op.fileno())
   files[bname]=dict(initial=ct,additional_held=held,retained=ct-held,initial_btd_sha=r['output'][bname]['sha256'],initial_provenance_sha=r['output'][bname+'.provenance.bin']['sha256'],btd_sha=sha(out/bname),provenance_sha=sha(out/(bname+'.provenance.bin')));allrows+=ct
 req(actual_hits==drop and allrows==initial_count and sum(x['additional_held']for x in files.values())==len(drop),'supplemental row conservation')
 for b in (10000,20000):req(sum(x['retained']for n,x in files.items()if '-n'+str(b)+'-'in n)==by_budget[str(b)]['retained'],'budget rows')
 source_counts=[]
 for sid,x in sorted(src.items()):
  n=per_source[sid];req(n<=x['kept'],'source hold count');source_counts.append(dict(source_id=sid,initial_kept=x['kept'],supplemental_held=n,final_kept=x['kept']-n))
 req(sum(x['final_kept']for x in source_counts)==initial_count-len(drop),'source conservation')
 outputs={p.name:dict(sha256=sha(p),bytes=p.stat().st_size)for p in sorted(out.iterdir())if p.is_file()}
 receipt=dict(status='V2_SUPPLEMENTAL_KNOWN_SCOPE_QUARANTINE_ONLY_NO_TRAINING',initial_path=str(initial),initial_receipt_sha=sha(initial/'receipt.json'),initial_independent_proof_sha=a.initial_proof_sha,base_union_sha=sha(basepath),base_union_digests=len(base),new_union_sha=outputs[up.name]['sha256'],new_union_digests=len(union),new_digests=added,source_key_counts=sources,distinct_added_source_orbits=len(allkeys),source_retained=r['source_retained'],initial_kept=initial_count,initial_held=r['source_retained']-initial_count,supplemental_held=len(drop),final_kept=initial_count-len(drop),mask_legend={'8':'new conservative protected digest on an originally retained row'},original_dispositions_sha=r['output']['excluded-rows.jsonl']['sha256'],sealed_unchanged={k:x for k,x in r['output'].items()if k.startswith('sealed-')},sealed_supplemental_review=dict(sample_games=len(smap),sample_rows=dict(sample_summary),games_with_new_overlap=sample_new_overlap_games,games_losing_all_pre_self_hold_rows=sample_lost_all,all_training_rows=0,reselected=False),initial_masks=r['exclusive_masks'],per_budget=by_budget,source_rows=source_counts,files=files,output=outputs,limitations='Composed after initial independent V2 validation. Initial exclusions and sealed full-history cohort unchanged, all original source positions and 32-byte rows immutable. Exact newly protected paths added, no training release; historical missing sets remain.')
 dump(out/'supplemental-receipt.json',receipt);print(json.dumps({k:v for k,v in receipt.items()if k not in ('source_rows','files','output','sealed_unchanged')},sort_keys=True))
if __name__=='__main__':main()
