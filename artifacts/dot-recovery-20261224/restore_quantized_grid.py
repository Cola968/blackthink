#!/usr/bin/env python3
'''Recover exact quantization-grid model weights from a verified BTNN v2 inference file.
Never claims original float checkpoint, optimizer state or training-resume identity.
No code or network from other engines. No training. Optional PyTorch export uses our own tensors.
'''
import argparse, hashlib, json, struct
from pathlib import Path
import numpy as np


def decode(blob):
    if len(blob)<128: raise ValueError('short header')
    m,v,arch,feat,n,h,nb,act,qa,qb,scale,bucket,plen=struct.unpack_from('<4sIIIIIIIiiiIQ',blob)
    if (m,v,arch,n,nb,act,qa,qb,scale)!=(b'BTNN',2,2,6144,8,1,255,64,400) or feat not in (2,3) or bucket not in (0,1) or h not in (256,512): raise ValueError('unsupported header')
    payload=blob[128:]
    if len(payload)!=plen or plen!=(2*n+34)*h+32 or any(blob[120:128]): raise ValueError('length or reserved bytes')
    if hashlib.sha256(blob[:56]+blob[88:120]+payload).digest()!=blob[56:88]: raise ValueError('internal checksum')
    o=0; raw={}; model={}; packed=[]
    for key,shape,dt,f in [('ft.weight',(n,h),'<i2',qa),('b0',(h,),'<i2',qa),('w1',(nb,2*h),'<i2',qb),('b1',(nb,),'<i4',qa*qa*qb)]:
        count=int(np.prod(shape)); a=np.frombuffer(payload,dt,count,o).reshape(shape);o+=a.nbytes
        raw[key]=a.astype(np.int64)
        x=(a.astype(np.float64)/f).astype(np.float32)
        b=np.rint(x.astype(np.float64)*f).astype(dt)
        if not np.array_equal(a,b): raise ValueError(f'float32 grid roundtrip failed: {key}')
        packed.append(b.tobytes());model[key]=x
    if np.max(np.abs(raw['b0'])+40*np.abs(raw['ft.weight']).max(axis=0))>32767 or np.abs(raw['w1']).max()>128 or any(np.abs(raw[k]).max()>32767 for k in ('ft.weight','b0','w1')) or np.abs(raw['b1']).max()>2**31-1: raise ValueError('bound')
    model['ft.weight']=np.concatenate((model['ft.weight'],np.zeros((1,h),dtype=np.float32)),axis=0)
    rebuilt=blob[:128]+b''.join(packed)
    if rebuilt!=blob: raise ValueError('full byte roundtrip')
    return model,{'architecture':f'BT-A{feat}','hidden':h,'bucket_scheme':bucket,'qat':True,'residual':False,'original_pack_provenance':blob[88:120].hex(),'inference_sha256':hashlib.sha256(blob).hexdigest(),'roundtrip_sha256':hashlib.sha256(rebuilt).hexdigest(),'quantized_weight_mismatches':0,'optimizer_present':False,'exact_training_resume':False,'research_only':True}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('bnn',type=Path);p.add_argument('--expect-sha256',required=True);p.add_argument('--output-pt',type=Path);a=p.parse_args()
    blob=a.bnn.read_bytes()
    if hashlib.sha256(blob).hexdigest()!=a.expect_sha256: raise SystemExit('expected SHA mismatch')
    m,r=decode(blob)
    if a.output_pt:
        import torch
        if a.output_pt.exists(): raise FileExistsError(a.output_pt)
        # compatible weights-only trainer initialization; no optimizer or invented original training step.
        cfg={'arch':r['architecture'],'hidden':r['hidden'],'qat':True,'residual':False,'bucket_scheme':r['bucket_scheme'],'pack_manifest_sha256':r['original_pack_provenance']}
        with a.output_pt.open('xb') as f: torch.save({'model':{k:torch.from_numpy(v.copy()) for k,v in m.items()},'config':cfg,'step':0,'recovery_manifest':r},f)
        saved=torch.load(a.output_pt,map_location='cpu',weights_only=True)
        for k,v in m.items():
            if not np.array_equal(saved['model'][k].numpy(),v): raise ValueError('checkpoint readback mismatch')
        r['derived_checkpoint_sha256']=hashlib.sha256(a.output_pt.read_bytes()).hexdigest()
    print(json.dumps(r,sort_keys=True))
if __name__=='__main__':main()
