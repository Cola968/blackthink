#!/usr/bin/env python3
"""Partition verified training jobs into deterministic, representative stages.
No labels are changed. All IDs are preserved and each stage is sorted by ID.
Uses bounded memory and sequential source I/O, no global in-RAM shuffle.
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import tempfile
from n6_label_blocks import block_iter,sha,durable,replace_retry

def stages(source,out,count,seed=910417):
    if not 2<=count<=32:raise ValueError("stages must be between 2 and 32")
    source=source.resolve();out=out.resolve()
    if out.exists():raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    before=sha(source)
    with tempfile.TemporaryDirectory(prefix=out.name+".",dir=out.parent) as tmp:
        tmp=Path(tmp);work=tmp/"staging";work.mkdir()
        counts=[0]*count;hard=[0]*count;easy=[0]*count
        paths=[work/f"stage-{i:02}.tsv" for i in range(count)]
        with ExitStack() as stack:
            files=[stack.enter_context(p.open("wb",buffering=1024*1024)) for p in paths]
            for _,_,raw in block_iter(source,2000):
                for line in raw.splitlines(keepends=True):
                    i,rest=line.split(b"\t",1)
                    fields=rest.rstrip(b"\r\n").split(b"\t",1)
                    tier=fields[0] if len(fields)==2 else None
                    if tier is not None and tier not in (b"easy",b"hard"):raise ValueError("bad tier")
                    fen=fields[-1]
                    if len(fen.split())!=6:raise ValueError("expected full FEN")
                    # All duplicates of the identical full FEN go to the
                    # same stage, even if their input IDs differ.
                    bucket=int.from_bytes(hashlib.blake2b(fen,digest_size=8,key=str(seed).encode()).digest(),"big")%count
                    files[bucket].write(line);counts[bucket]+=1
                    hard[bucket]+=tier==b"hard";easy[bucket]+=tier==b"easy"
            for f in files:f.flush();os.fsync(f.fileno())
        if not sum(counts) or sha(source)!=before:raise ValueError("empty or changed source")
        manifest={"schema":"n6-stage-jobs-v1","input_sha256":before,"seed":seed,"rows":sum(counts),
                  "stages":[{"path":p.name,"rows":counts[i],"hard":hard[i],"easy":easy[i],"sha256":sha(p)}
                            for i,p in enumerate(paths)]}
        durable(work/"manifest.json",(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode())
        replace_retry(work,out)
    return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--stages",type=int,default=5);p.add_argument("--seed",type=int,default=910417)
    p.add_argument("--train-only-confirmed",action="store_true")
    a=p.parse_args()
    if not a.train_only_confirmed:p.error("input must be verified own training rows")
    print(json.dumps(stages(a.input,a.out,a.stages,a.seed),indent=2))
if __name__=="__main__":main()
