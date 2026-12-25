#!/usr/bin/env python3
"""Derive nested whole-game train subsets from a real strict-gated pack.
Validation bytes remain identical. Never operates on a quarantine receipt."""
import argparse,collections,hashlib,json,pathlib,shutil
import numpy as np
import gen17_warmtrain_v9 as g
def select_groups(counts,targets,seed):
 g.need(counts and all(x>0 for x in counts.values()),'no training games')
 g.need(targets==sorted(set(targets)) and all(0<t<=sum(counts.values()) for t in targets),'invalid train targets')
 ranked=sorted(counts,key=lambda gid:hashlib.sha256(f'GEN17-NESTED-GAME-V1:{seed}:{gid}'.encode()).digest())
 selected=set();n=0;idx=0;result={}
 for target in targets:
  while idx<len(ranked) and n+counts[ranked[idx]]<=target:
   gid=ranked[idx];selected.add(gid);n+=counts[gid];idx+=1
  g.need(n>0 and n<=target and target-n<max(counts.values()),'whole-game prefix underflow')
  result[target]=(frozenset(selected),n)
 return result
def main():
 a=argparse.ArgumentParser();a.add_argument('--tools',type=pathlib.Path,required=True);a.add_argument('--holdout',type=pathlib.Path,required=True);a.add_argument('--gate',type=pathlib.Path,required=True);a.add_argument('--gate-sha',required=True);a.add_argument('--out',type=pathlib.Path,required=True);a.add_argument('--target',type=int,action='append',required=True);a.add_argument('--seed',type=int,default=244600079);z=a.parse_args()
 hm,pk=g.setup(z);g.need(g.sha(z.gate)==z.gate_sha,'original gate SHA mismatch')
 r=g.read(z.gate);base=z.gate.parent;m=g.read(base/'manifest.json')
 g.need(r['status']=='RESEARCH_GATE_PASSED' and r['training_authorized'] is True and r['research_only'] and len(r['additional_receipts'])==2 and r.get('static_technical_reserve_sha256')==g.STATIC_RESERVE and m.get('static_technical_reserve_sha256')==g.STATIC_RESERVE and r['pack_manifest_sha256']==g.sha(base/'manifest.json') and m['train_authorization'] is True and m['research_only'] and m['wdl_policy']=='prospective_claim_unknown_v2','strict source gate required')
 g.require_external_metadata(r,m);g.need(pk.verify_pack(base)['rows']==m['rows'],'source pack verification')
 counts=collections.Counter();validation_games=set();train_keys=set()
 for f in m['files']:
  b=np.fromfile(base/f['file'],np.uint8).reshape(-1,32);ids=np.frombuffer(b[:,28:32].copy().tobytes(),dtype='<u4')
  if f['split']=='train':counts.update(map(int,ids))
  else:validation_games.update(map(int,ids))
 g.need(not set(counts)&validation_games,'source game leakage')
 choices=select_groups(counts,sorted(z.target),z.seed)
 g.need(not z.out.exists(),'fresh output required');z.out.mkdir(parents=True)
 index=[];last=set()
 for target,(selected,n) in choices.items():
  g.need(last<=selected,'prefix not nested');last=selected;d=z.out/f'train-target-{target}';d.mkdir()
  files=[];tot=collections.Counter();src_val=[]
  for f in m['files']:
   src=base/f['file'];dest=d/f['file']
   if f['split']=='validation':
    shutil.copyfile(src,dest);g.need(g.sha(dest)==f['sha256'],'validation mutated');files.append(dict(f));tot['validation']+=f['rows'];src_val.append(f['sha256'])
   else:
    b=np.fromfile(src,np.uint8).reshape(-1,32);ids=np.frombuffer(b[:,28:32].copy().tobytes(),dtype='<u4');mask=np.isin(ids,np.fromiter(selected,dtype='<u4'))
    if mask.any():
     dest.write_bytes(b[mask].tobytes());files.append({'file':f['file'],'split':'train','rows':int(mask.sum()),'sha256':g.sha(dest)});tot['train']+=int(mask.sum())
  g.need(tot['train']==n and tot['validation']==m['rows']['validation'],'subset count')
  membership=hashlib.sha256(np.array(sorted(selected),dtype='<u4').tobytes()).hexdigest()
  manifest={**m,'files':files,'rows':dict(tot),'source_manifest_sha256':r['pack_manifest_sha256'],'subset_selection':{'method':'prefix whole-game SHA256 ranking','seed':z.seed,'train_target':target,'actual_train_rows':n,'train_game_count':len(selected),'selected_game_ids_sha256':membership,'validation_original_sha256s':src_val,'parent_gate_sha256':z.gate_sha}}
  g.write(d/'manifest.json',manifest);g.need(pk.verify_pack(d)['rows']==dict(tot),'derived pack verify')
  rr={**r,'pack_manifest_sha256':g.sha(d/'manifest.json'),'counts':dict(tot),'parent_gate_sha256':z.gate_sha,'subset_selection':manifest['subset_selection']}
  g.write(d/'GEN17_GATE.json',rr);index.append({'target':target,'rows':dict(tot),'gate_sha256':g.sha(d/'GEN17_GATE.json'),'selected_game_ids_sha256':membership})
 g.write(z.out/'NESTED_INDEX.json',{'status':'NESTED_STRICT_DERIVATION_RESEARCH_ONLY','source_gate_sha256':z.gate_sha,'subsets':index,'validation_byte_identical':True,'research_only':True})
 print(g.sha(z.out/'NESTED_INDEX.json'))
if __name__=='__main__':main()
