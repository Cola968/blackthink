#!/usr/bin/env python3
"""Function-preserving expansion of BTNN and own NNUE checkpoints, no training.
Original feature weights and both perspective halves of output weights are
unchanged. New feature neurons are seeded nonzero; new output weights zero.
The engine supports up to H1024. This does not claim an Elo increase.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import numpy as np


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read_bnn(path):
    raw=Path(path).read_bytes()
    if len(raw)<128 or raw[:4]!=b"BTNN": raise ValueError("not BTNN")
    ver,arch,feat,nf,h,buckets,act,qa,qb,scale,scheme=struct.unpack_from("<11I",raw,4)
    if (ver,arch,feat,nf) not in ((1,1,1,768),(2,2,2,6144)) or not (16<=h<=1024 and h%16==0):
        raise ValueError("unsupported BTNN architecture")
    if (buckets,act,qa,qb,scale)!=(8,1,255,64,400) or scheme not in ((0,) if ver==1 else (0,1)):
        raise ValueError("bad quantization/bucket scheme")
    payload=struct.unpack_from("<Q",raw,48)[0]
    if payload!=(2*nf+34)*h+32 or len(raw)!=128+payload or any(raw[120:128]):
        raise ValueError("bad payload/header")
    if hashlib.sha256(raw[:56]+raw[88:120]+raw[128:]).digest()!=raw[56:88]:
        raise ValueError("BTNN checksum mismatch")
    w0=np.frombuffer(raw,"<i2",nf*h,128).reshape(nf,h)
    b0=np.frombuffer(raw,"<i2",h,128+nf*h*2)
    w1=np.frombuffer(raw,"<i2",16*h,128+(nf+1)*h*2).reshape(8,2*h)
    b1=np.frombuffer(raw,"<i4",8,128+(nf+17)*h*2)
    if np.any(np.abs(b0.astype("i4"))+40*np.max(np.abs(w0.astype("i4")),axis=0)>32767) or np.any(np.abs(w1.astype("i4"))>128):
        raise ValueError("unsafe accumulator/weight bound")
    return raw,(ver,arch,nf,h,scheme),w0,b0,w1,b1


def widen_arrays(w0,b0,w1,b1,new,seed,integer=False,pad=False):
    old=len(b0)
    if not (old<new<=1024 and old%16==0 and new%16==0): raise ValueError("only increasing widths aligned to 16 up to H1024")
    if w0.ndim!=2 or w0.shape[1]!=old or w1.shape!=(8,2*old) or b1.shape!=(8,):
        raise ValueError("unexpected network shapes")
    rng=np.random.default_rng(seed)
    extra=rng.normal(0,.08,(w0.shape[0],new-old))
    if integer: extra=np.rint(extra*255)
    extra=extra.astype(w0.dtype)
    if pad: extra[-1]=0
    nw0=np.concatenate((w0,extra),axis=1)
    nb0=np.zeros(new,dtype=b0.dtype); nb0[:old]=b0
    nw1=np.zeros((8,2*new),dtype=w1.dtype)
    nw1[:,:old]=w1[:,:old]
    nw1[:,new:new+old]=w1[:,old:]
    return nw0,nb0,nw1,b1.copy()


def widen_bnn(src,dst,new,seed):
    raw,info,w0,b0,w1,b1=read_bnn(src)
    _,_,nf,old,_=info
    nw0,nb0,nw1,nb1=widen_arrays(w0,b0,w1,b1,new,seed,integer=True)
    payload=b"".join(x.tobytes() for x in (nw0,nb0,nw1,nb1))
    header=bytearray(raw[:128])
    struct.pack_into("<I",header,20,new); struct.pack_into("<Q",header,48,len(payload))
    header[56:88]=hashlib.sha256(header[:56]+header[88:120]+payload).digest()
    with Path(dst).open("xb") as f: f.write(header+payload)
    read_bnn(dst)
    return {"source_sha256":digest(raw),"output_sha256":digest(header+payload),"old_hidden":old,
            "new_hidden":new,"seed":seed,"arch":info[1],"scheme":info[-1],"training_performed":False}


def widen_pt(src,dst,new,seed):
    # Load trusted own checkpoint, never arbitrary pickled foreign model.
    import torch
    ck=torch.load(src,map_location="cpu",weights_only=True)
    cfg=ck["config"]; model=ck["model"]
    old=cfg["hidden"]
    if cfg["arch"] not in ("BT-A1","BT-A2") or cfg.get("residual",False):
        raise ValueError("unsupported checkpoint arch/residual")
    scheme=cfg.get("bucket_scheme",0)
    if scheme not in ((0,) if cfg["arch"]=="BT-A1" else (0,1)):
        raise ValueError("unknown bucket scheme")
    if set(model)!={"ft.weight","b0","w1","b1"}: raise ValueError("unexpected model keys")
    if any(v.dtype!=torch.float32 or not torch.isfinite(v).all() for v in model.values()):
        raise ValueError("require finite float32 weights")
    rows=769 if cfg["arch"]=="BT-A1" else 6145
    if tuple(model["ft.weight"].shape)!=(rows,old) or torch.count_nonzero(model["ft.weight"][-1]):
        raise ValueError("bad feature/pad shape")
    arrays=[model[k].detach().numpy() for k in ("ft.weight","b0","w1","b1")]
    result=widen_arrays(*arrays,new,seed,pad=True)
    # Weights only, fresh optimizer, no pretend continuation of an existing run.
    output={"model":{k:torch.from_numpy(v) for k,v in zip(("ft.weight","b0","w1","b1"),result)},
            "config":{**cfg,"hidden":new},"step":0,
            "widened_from_sha256":digest(Path(src).read_bytes())}
    with Path(dst).open("xb") as f: torch.save(output,f)
    return {"source_sha256":output["widened_from_sha256"],"output_sha256":digest(Path(dst).read_bytes()),
            "old_hidden":old,"new_hidden":new,"seed":seed,"training_performed":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True); p.add_argument("--out",type=Path,required=True)
    p.add_argument("--hidden",type=int,default=512);p.add_argument("--seed",type=int,default=6)
    a=p.parse_args()
    if a.source.suffix!=a.out.suffix or a.source.suffix not in (".bnn",".pt"):
        p.error("matching .bnn or .pt suffix required")
    x=(widen_bnn if a.source.suffix==".bnn" else widen_pt)(a.source,a.out,a.hidden,a.seed)
    print(json.dumps(x,indent=2))


if __name__=="__main__": main()
