#!/usr/bin/env python3
"""Combine only independently strict-gated cohorts of the same teacher with identical exclusion receipts, preserving validation priority and provenance."""
import argparse,json,hashlib,sys
from pathlib import Path
from collections import Counter
import numpy as np
import gen17_warmtrain_v9 as g

WDL_POLICY="prospective_claim_unknown_v2"
def validate_wdl_policy(r,m):
 g.need(r.get("wdl_policy")==WDL_POLICY and m.get("wdl_policy")==WDL_POLICY,"legacy/missing WDL policy forbidden")

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--tools',type=Path,required=True);p.add_argument('--holdout',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--receipt',action='append',required=True,help='absolute/path/GEN17_GATE.json=sha256');z=p.parse_args();hm,pk=g.setup(z)
 gates=[];teacher=None;new=None;engine=None;proof=None;keysets=set();games={};shards=[];drop=Counter();counts=Counter()
 for n,e in enumerate(z.receipt):
  path,h=e.rsplit('=',1);path=Path(path);g.need(g.sha(path)==h,'receipt hash');r=g.read(path);m=g.read(path.parent/'manifest.json');g.need(r['status']=='RESEARCH_GATE_PASSED' and r['training_authorized'] and r['research_only'] and r['pack_manifest_sha256']==g.sha(path.parent/'manifest.json'),'strict gate only');validate_wdl_policy(r,m);ep=g.require_external_metadata(r,m);g.need(r.get('static_technical_reserve_sha256')==g.STATIC_RESERVE and m.get('static_technical_reserve_sha256')==g.STATIC_RESERVE,'missing new technical exclusion proof');g.need(pk.verify_pack(path.parent)['rows']==m['rows'],'pack verify');t=m['teacher_sha256'];nex=r['additional_receipts'];en=m['source_label_provenance'].get('producer_reference_engine_sha256');
  if teacher is None:teacher=t;new=nex;engine=en;proof=ep
  g.need(t==teacher and nex==new and en==engine and ep==proof,'teacher/exclusion/reference engine mismatch');gates.append({'gate_sha256':h,'pack_sha256':r['pack_manifest_sha256'],'source_manifest_sha256':m['source_manifest_sha256']})
  for f in m['files']:shards.append((f['split'],path.parent/f['file'],f,n))
 g.need(len({r['gate_sha256'] for r in gates})==len(gates),'repeat gate');g.need(not z.out.exists(),'fresh out');z.out.mkdir(parents=True);files=[]
 for i,(split,src,meta,n) in enumerate(sorted(shards,key=lambda x:(x[0]!='validation',x[3],x[1].name))):
  a=np.fromfile(src,np.uint8).reshape(-1,32);b,stm=hm.record_boards(a);keys=hm.canon_digests(b,stm);out=[]
  for row,k in zip(a,keys):
   gid=int.from_bytes(row[28:32],'little');g.need(games.setdefault(gid,(split,n))==(split,n),'game repeated across cohorts/splits');k=int(k)
   if k in keysets:drop['conservative_canonical_u64_duplicate']+=1;continue
   keysets.add(k);out.append(row.tobytes())
  dest=z.out/f'{split}-{i:03d}.btd';dest.write_bytes(b''.join(out));counts[split]+=len(out);files.append({'file':dest.name,'split':split,'rows':len(out),'sha256':g.sha(dest)})
 g.need(counts['train']>0 and counts['validation']>0,'empty split');m={'schema':1,'format':'BTDATA1','record_bytes':32,'label_source':'own','wdl_policy':WDL_POLICY,'source_manifest_sha256':hashlib.sha256(json.dumps(gates,sort_keys=True).encode()).hexdigest(),'teacher_sha256':teacher,'static_technical_reserve_sha256':g.STATIC_RESERVE,'external_path_proof':proof,'files':files,'dedup':'network','rows':dict(counts),'research_only':True,'release_approved':False,'train_authorization':True,'source_label_provenance':{'producer_reference_engine_sha256':engine,'MAX_commit':'39f631be163c849088ffe4aa9b77fdf59b7fd0fe','MAX_source_pins_sha256':'52ff505cd9991e700ca0008b7df4055d1c23a9dbdab9095d72f271bb7eab7c5d'},'source_gates':gates};g.write(z.out/'manifest.json',m);pk.verify_pack(z.out);r={'status':'RESEARCH_GATE_PASSED','training_authorized':True,'wdl_policy':WDL_POLICY,'pack_manifest_sha256':g.sha(z.out/'manifest.json'),'counts':dict(counts),'exclusions':dict(drop),'additional_receipts':new,'static_technical_reserve_sha256':g.STATIC_RESERVE,'external_path_proof':proof,'local_holdouts_missing':8,'cross_cloud_join_pending':True,'research_only':True,'source_gates':gates};g.write(z.out/'GEN17_GATE.json',r);print('GEN17_COMBINED',g.sha(z.out/'GEN17_GATE.json'),json.dumps(r),flush=True)
if __name__=='__main__':main()
