#!/usr/bin/env python3
"""Read-only streaming audit of one same-split pair of BTDATA1 depth arms.

Require ordered, strictly increasing original source row IDs (one uint64 NPY
per arm), not post-filter indices. A pinned common source manifest is
required for provenance; the tool cannot prove those IDs map to its rows.
All non-CP bytes must agree. No data admission, holdout clearance, replay,
training, or new BTDATA1 files. Run separately for train and validation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

CHUNK = 65536

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def ids(path, n):
    x = np.load(path, mmap_mode="r", allow_pickle=False)
    if not isinstance(x,np.ndarray) or x.dtype != np.dtype("<u8") or x.shape != (n,):
        raise ValueError(f"{path.name}: expected {n} little-endian uint64 IDs")
    return x

def verify(a, b, ia, ib, source_manifest, expected_sha, chunk=CHUNK):
    if chunk <= 0 or chunk > 1_000_000:
        raise ValueError("invalid chunk size")
    paths = (a,b,ia,ib,source_manifest)
    start = {p: (p.stat().st_size,p.stat().st_mtime_ns) for p in paths}
    if sha(source_manifest) != expected_sha.lower():
        raise ValueError("source-manifest SHA mismatch")
    size = start[a][0]
    if not size or size % 32 or start[b][0] != size:
        raise ValueError("empty, truncated or unequal BTDATA1 files")
    n=size//32; aa=ids(ia,n); bb=ids(ib,n)
    dig_a=hashlib.sha256();dig_b=hashlib.sha256()
    last=None;changed=0;sum_abs=0;max_abs=0;white=0;wdl_unknown=0
    with a.open("rb") as fa,b.open("rb") as fb:
        for i in range(0,n,chunk):
            count=min(chunk,n-i);x=aa[i:i+count];y=bb[i:i+count]
            if not np.array_equal(x,y):
                raise ValueError(f"source membership differs in chunk {i}")
            if (last is not None and int(x[0])<=last) or np.any(x[1:]<=x[:-1]):
                raise ValueError(f"duplicate or unsorted source IDs at chunk {i}")
            last=int(x[-1])
            ba,bc=fa.read(count*32),fb.read(count*32)
            if len(ba)!=count*32 or len(bc)!=count*32:
                raise ValueError("file changed/truncated during read")
            dig_a.update(ba);dig_b.update(bc)
            ra=np.frombuffer(ba,dtype=np.uint8).reshape(-1,32)
            rb=np.frombuffer(bc,dtype=np.uint8).reshape(-1,32)
            if not np.array_equal(ra[:,:24],rb[:,:24]) or not np.array_equal(ra[:,26:],rb[:,26:]):
                raise ValueError(f"non-score bytes differ in chunk {i}")
            if np.any(ra[:,27]>1) or not np.isin(ra[:,26],(0,1,2,255)).all():
                raise ValueError(f"invalid STM/WDL byte in chunk {i}")
            cp_a=np.frombuffer(ba,dtype="<i2").reshape(-1,16)[:,12].astype(np.int32)
            cp_b=np.frombuffer(bc,dtype="<i2").reshape(-1,16)[:,12].astype(np.int32)
            delta=np.abs(cp_b-cp_a)
            changed+=int(np.count_nonzero(delta));sum_abs+=int(delta.sum(dtype=np.int64));max_abs=max(max_abs,int(delta.max()))
            white+=int(np.count_nonzero(ra[:,27]==0));wdl_unknown+=int(np.count_nonzero(ra[:,26]==255))
        if fa.read(1) or fb.read(1):
            raise ValueError("file grew during read")
    hashes={"a":dig_a.hexdigest(),"b":dig_b.hexdigest(),"ids_a":sha(ia),"ids_b":sha(ib),"source_manifest":sha(source_manifest)}
    if hashes["source_manifest"]!=expected_sha.lower() or any((p.stat().st_size,p.stat().st_mtime_ns)!=start[p] for p in paths):
        raise ValueError("input changed during audit")
    return {"status":"PAIR_BYTES_MATCH_EXCEPT_CP","rows":n,"hashes":hashes,"cp_changed":changed,
            "cp_mean_abs_difference":sum_abs/n,"cp_max_abs_difference":max_abs,"white_to_move_rows":white,
            "unknown_wdl_rows":wdl_unknown,"holdout_verified":False,"replay_verified":False,
            "source_id_mapping_verified":False,"training_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("a","b","ids_a","ids_b","source_manifest"):
        p.add_argument(name,type=Path)
    p.add_argument("--source-manifest-sha",required=True)
    p.add_argument("--chunk",type=int,default=CHUNK)
    z=p.parse_args()
    print(json.dumps(verify(z.a,z.b,z.ids_a,z.ids_b,z.source_manifest,z.source_manifest_sha,z.chunk),indent=2))
if __name__=="__main__":
    main()
