#!/usr/bin/env python3
"""Compare exported BT-A1 networks on one frozen validation pack.

Uses the same target for every network, independent of its training lambda.
Only NumPy is required. This is a diagnostic, not an Elo or release gate.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np

QA, QB, SCALE = 255, 64, 400
PAD = 768


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_network(path):
    data = path.read_bytes()
    if len(data) < 128:
        raise ValueError("truncated BTNN")
    fields = struct.unpack_from("<4sIIIIIIIiiiIQ", data)
    magic, ver, arch, feat, n, h, buckets, act, qa, qb, scale, flags, plen = fields
    if (magic, ver, arch, feat, n, buckets, act, qa, qb, scale, flags) != (
            b"BTNN", 1, 1, 1, 768, 8, 1, QA, QB, SCALE, 0):
        raise ValueError("unsupported BTNN header")
    if not 16 <= h <= 512 or h % 16 or plen != 1570*h+32 or len(data) != 128+plen or any(data[120:128]):
        raise ValueError("invalid BTNN dimensions")
    if hashlib.sha256(data[:56]+data[88:120]+data[128:]).digest() != data[56:88]:
        raise ValueError("BTNN checksum mismatch")
    w0 = np.zeros((769,h), dtype=np.int64)
    offset = 128
    w0[:768] = np.frombuffer(data, "<i2", 768*h, offset).reshape(768,h)
    offset += 1536*h
    b0 = np.frombuffer(data, "<i2", h, offset).astype(np.int64)
    offset += 2*h
    w1 = np.frombuffer(data, "<i2", 16*h, offset).reshape(8,2*h).astype(np.int64)
    offset += 32*h
    b1 = np.frombuffer(data, "<i4", 8, offset).astype(np.int64)
    if np.any(abs(b0)+40*abs(w0).max(axis=0)>32767) or np.any(abs(w1)>128):
        raise ValueError("BTNN bounds violated")
    return w0,b0,w1,b1,data[88:120].hex()


def validation_batches(pack, batch):
    manifest = json.loads((pack/"manifest.json").read_text())
    if manifest.get("format") != "BTDATA1" or manifest.get("record_bytes") != 32:
        raise ValueError("unsupported pack")
    seen, total = set(), 0
    for f in manifest["files"]:
        if f["split"] != "validation":
            continue
        name = f["file"]
        if Path(name).name != name or name in seen or not name.startswith("validation-"):
            raise ValueError("invalid validation shard name")
        seen.add(name)
        path = pack/name
        if path.stat().st_size != f["rows"]*32 or digest(path) != f["sha256"]:
            raise ValueError("validation shard size/hash mismatch")
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(batch*32), b""):
                rows = np.frombuffer(chunk,np.uint8).reshape(-1,32)
                total += len(rows)
                yield rows
    if not total or total != manifest["rows"]["validation"]:
        raise ValueError("invalid validation row count")


def decode(rows):
    bits = np.unpackbits(rows[:,:8],axis=1,bitorder="little").astype(np.int64)
    pieces = bits.sum(axis=1)
    stm = rows[:,27].astype(np.int64)
    wdl = rows[:,26]
    if np.any((pieces<2)|(pieces>32)) or np.any(stm>1) or np.any(wdl>2):
        raise ValueError("invalid piece count, side to move or missing WDL")
    nib = np.stack((rows[:,8:24]&15,rows[:,8:24]>>4),axis=-1).reshape(-1,32)
    code = np.take_along_axis(nib,np.maximum(np.cumsum(bits,axis=1)-1,0),axis=1).astype(np.int64)
    if np.any((bits==1)&(code>11)):
        raise ValueError("invalid piece code")
    sq = np.arange(64)[None,:]
    def features(p):
        p = p[:,None]
        return np.where(bits,(code//6!=p)*384+(code%6)*64+(sq^(56*p)),PAD)
    score = (rows[:,24].astype(np.int32)+256*rows[:,25].astype(np.int32))
    score = np.where(score>=32768,score-65536,score)
    return features(stm),features(1-stm),np.clip((pieces-2)//4,0,7),score,wdl


def predict(net, f, g, bucket):
    w0,b0,w1,b1,_ = net
    a = np.clip(b0+w0[f].sum(axis=1),0,QA)
    b = np.clip(b0+w0[g].sum(axis=1),0,QA)
    h = a.shape[1]
    w = w1[bucket]
    t = ((a*a*w[:,:h]).sum(axis=1)+(b*b*w[:,h:]).sum(axis=1)+b1[bucket])*SCALE
    return np.clip(np.sign(t)*(np.abs(t)//(QA*QA*QB)),-20000,20000)


def sigmoid(cp):
    return 1/(1+np.exp(-np.clip(cp/SCALE,-50,50)))


def compare(pack, paths, batch=512):
    if batch < 1 or not paths:
        raise ValueError("positive batch and at least one net required")
    networks = [load_network(p) for p in paths]
    sums = np.zeros((len(paths),4),dtype=np.float64)
    n = 0
    for rows in validation_batches(pack,batch):
        f,g,bucket,score,wdl = decode(rows)
        soft = sigmoid(score)
        outcome = wdl.astype(np.float64)/2
        target = .75*soft+.25*outcome
        for i,network in enumerate(networks):
            cp = predict(network,f,g,bucket)
            prob = sigmoid(cp)
            sums[i] += [np.square(prob-target).sum(),np.square(prob-soft).sum(),
                        np.square(prob-outcome).sum(),np.abs(cp-score).sum()]
        n += len(rows)
    results = []
    for p,net,values in zip(paths,networks,sums/n):
        results.append(dict(network=str(p),sha256=digest(p),training_pack_sha256=net[-1],
                            common_loss=float(values[0]),score_loss=float(values[1]),
                            wdl_brier=float(values[2]),score_mae_cp=float(values[3])))
    return dict(validation_pack_sha256=digest(pack/"manifest.json"),rows=n,
                target="0.75 * sigmoid(score_cp/400) + 0.25 * WDL",
                results=sorted(results,key=lambda x:x["common_loss"]),
                warning="Validation diagnostic only; not an Elo measurement or automatic promotion rule.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack",type=Path,required=True)
    p.add_argument("--net",type=Path,action="append",required=True)
    p.add_argument("--batch",type=int,default=512)
    args = p.parse_args()
    print(json.dumps(compare(args.pack,args.net,args.batch),indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
