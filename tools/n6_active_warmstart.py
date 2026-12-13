#!/usr/bin/env python3
"""Teacher-exact widening with cancelling pairs of active feature neurons.

Copy learned feature neurons. Add pairs with identical features and opposite
nonzero output weights. Initial contribution is exactly zero in integer
inference; opposite gradients can immediately specialize the new features.
Can construct a fresh QAT checkpoint directly from the actual deployed
teacher BNN, avoiding a stale or mismatched floating checkpoint.
"""
import argparse,hashlib,json,struct
from pathlib import Path
import numpy as np
from n6_widen_nnue import read_bnn

def active_arrays(w0,b0,w1,b1,new,seed,pair_weight=4):
    old=len(b0)
    if not (16<=old<=new<=1024 and old%16==new%16==0 and 1<=pair_weight<=16):
        raise ValueError("width or pair weight out of range")
    if w1.shape!=(8,old*2) or w0.ndim!=2 or w0.shape[1]!=old or b1.shape!=(8,):
        raise ValueError("invalid shape")
    rng=np.random.default_rng(seed)
    n=(new-old)//2
    # Cover all old units as uniformly as possible; seed only controls permutation.
    chosen=np.concatenate([rng.permutation(old) for _ in range((n+old-1)//old)])[:n] if n else np.empty(0,dtype=int)
    indices=np.repeat(chosen,2)
    nw0=np.concatenate([w0,w0[:,indices]],axis=1)
    nb0=np.concatenate([b0,b0[indices]])
    nw1=np.zeros((8,2*new),dtype=w1.dtype)
    for half in range(2):
        nw1[:,half*new:half*new+old]=w1[:,half*old:(half+1)*old]
        sign=rng.choice(np.array([-1,1]),(8,n))
        nw1[:,half*new+old:half*new+new:2]=sign*pair_weight
        nw1[:,half*new+old+1:half*new+new:2]=-sign*pair_weight
    return nw0,nb0,nw1,b1.copy()

def converted(src,new,seed,pair_weight):
    raw,info,w0,b0,w1,b1=read_bnn(src)
    return raw,info,active_arrays(w0,b0,w1,b1,new,seed,pair_weight)

def bnn_image(raw,arrays,new):
    payload=b"".join(a.astype("<i4" if i==3 else "<i2",copy=False).tobytes() for i,a in enumerate(arrays))
    h=bytearray(raw[:128]);struct.pack_into("<I",h,20,new);struct.pack_into("<Q",h,48,len(payload))
    h[56:88]=hashlib.sha256(h[:56]+h[88:120]+payload).digest()
    return bytes(h)+payload

def float_arrays(arrays):
    w0,b0,w1,b1=arrays
    raw=(np.vstack([w0,np.zeros((1,w0.shape[1]),dtype=w0.dtype)]),b0,w1,b1)
    scales=(255,255,64,255*255*64)
    values=[(x.astype(np.float64)/s).astype(np.float32) for x,s in zip(raw,scales)]
    for x,y,s in zip(raw,values,scales):
        if not np.array_equal(np.rint(y.astype(np.float64)*s),x):
            raise ValueError("teacher weights do not round-trip exactly to float32")
    return values

def write_active(src,dst,new,seed,pair_weight=4):
    raw,info,arr=converted(src,new,seed,pair_weight)
    ver,arch,nf,old,scheme=info
    pin=hashlib.sha256(raw).hexdigest()
    if dst.suffix==".bnn":
        image=bnn_image(raw,arr,new)
        with dst.open("xb") as f:f.write(image)
        read_bnn(dst)
    elif dst.suffix==".pt":
        import torch
        values=float_arrays(arr)
        # Native teacher quantized weights are exactly representable on the
        # QAT grid. This is a new optimizer/schedule, not a resumed run.
        state=dict(model={k:torch.from_numpy(v) for k,v in zip(("ft.weight","b0","w1","b1"),values)},
                   config=dict(arch=f"BT-A{arch}",hidden=new,bucket_scheme=scheme,qat=True),step=0,
                   teacher_bnn_sha256=pin,active_pair_weight=pair_weight)
        with dst.open("xb") as f:torch.save(state,f)
    else:raise ValueError("output must be .bnn or .pt")
    return dict(teacher_bnn_sha256=pin,output_sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),
                old_hidden=old,new_hidden=new,pairs=(new-old)//2,scheme=scheme,pair_weight_qb=pair_weight,
                training_performed=False,release_approved=False)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--hidden",type=int,required=True);p.add_argument("--seed",type=int,default=6);p.add_argument("--pair-weight",type=int,default=4);a=p.parse_args()
    print(json.dumps(write_active(a.source,a.out,a.hidden,a.seed,a.pair_weight),indent=2))
if __name__=="__main__":main()
