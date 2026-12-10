#!/usr/bin/env python3
"""Fit an ordered W/D/L calibration on own, hash-bound BTDATA1 labels.
Diagnostic only: never changes SCALE, model, labels or training recipes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def histograms(root):
    root=Path(root).resolve()
    raw=(root/"manifest.json").read_bytes()
    m=json.loads(raw)
    if (m.get("schema")!=1 or m.get("format")!="BTDATA1" or m.get("record_bytes")!=32
        or m.get("label_source")!="own" or m.get("teacher_manifest_sha256") is not None):
        raise ValueError("only own BTDATA1 pack accepted")
    names=[f["file"] for f in m["files"]]
    if len(set(names))!=len(names) or set(names)!={p.name for p in root.glob("*.btd")}:
        raise ValueError("missing, duplicate or extra shards")
    counts={s:np.zeros((65536,3),dtype=np.int64) for s in ("train","validation")}
    games={s:set() for s in counts}
    known_games={s:set() for s in counts}
    meta={s:dict(rows=0,known=0) for s in counts}
    dtype=np.dtype({"names":["cp","wdl","game"],"formats":["<i2","u1","<u4"],
                    "offsets":[24,26,28],"itemsize":32})
    for f in m["files"]:
        path=(root/f["file"]).resolve();s=f["split"]
        if path.parent!=root or s not in counts:raise ValueError("unsafe shard")
        h=hashlib.sha256();n=0
        with path.open("rb") as stream:
            while buf:=stream.read(32*65536):
                if len(buf)%32:raise ValueError("truncated record")
                h.update(buf);r=np.frombuffer(buf,dtype=dtype);n+=len(r)
                w=r["wdl"]
                if np.any((w>2)&(w!=255)):raise ValueError("invalid WDL")
                games[s].update(map(int,np.unique(r["game"])))
                k=w<=2
                known_games[s].update(map(int,np.unique(r["game"][k])))
                ix=(r["cp"][k].astype(np.int32)+32768)*3+w[k]
                counts[s]+=np.bincount(ix,minlength=65536*3).reshape(-1,3)
                meta[s]["known"]+=int(k.sum())
        if h.hexdigest()!=f["sha256"] or n!=f["rows"]:raise ValueError("shard mismatch")
        meta[s]["rows"]+=n
    if games["train"]&games["validation"]:raise ValueError("game ID leakage across splits")
    for s in counts:
        if meta[s]["rows"]!=m["rows"][s]:raise ValueError("manifest row mismatch")
        meta[s]["games"]=len(games[s])
        meta[s]["known_games"]=len(known_games[s])
        meta[s]["classes"]=counts[s].sum(axis=0).tolist()
    if (root/"manifest.json").read_bytes()!=raw:raise ValueError("manifest changed")
    return counts,meta,hashlib.sha256(raw).hexdigest()


def probabilities(cp,k,d):
    if k<=0 or d<=0:raise ValueError("positive scale and draw margin required")
    sig=lambda x:1/(1+np.exp(-np.clip(x,-60,60)))
    w=sig((cp-d)/k);l=sig((-cp-d)/k)
    p=np.stack((l,1-l-w,w),axis=-1)
    return np.maximum(p,1e-15)


def loss(hist,k,d):
    selected=hist.sum(axis=1)>0
    if not selected.any():raise ValueError("no known WDL labels")
    count=hist[selected]
    p=probabilities(np.arange(-32768,32768)[selected],k,d)
    return float(-(count*np.log(p)).sum()/count.sum())


def fit(hist, fixed_k=None):
    """Deterministic bounded search in log parameter space. No scipy needed."""
    if np.any(hist.sum(axis=0)==0):raise ValueError("all three WDL outcomes required")
    selected=hist.sum(axis=1)>0
    count=hist[selected];cp=np.arange(-32768,32768)[selected]
    def objective(k,d):
        return float(-(count*np.log(probabilities(cp,k,d))).sum()/count.sum())
    best=(float("inf"),400.,100.)
    for k in ([fixed_k] if fixed_k else np.geomspace(20,3000,32)):
        for d in np.geomspace(1,3000,32):
            val=objective(k,d)
            if val<best[0]:best=(val,float(k),float(d))
    for step in (.25,.1,.04,.016,.006,.002):
        _,k0,d0=best
        for dk in ([0] if fixed_k else (-2,-1,0,1,2)):
            for dd in (-2,-1,0,1,2):
                k=float(np.clip(k0*np.exp(step*dk),20,3000))
                d=float(np.clip(d0*np.exp(step*dd),1,3000))
                val=objective(k,d)
                if val<best[0]:best=val,k,d
    return dict(train_nll=best[0],scale_cp=best[1],draw_margin_cp=best[2])


def report(root,min_known=10000,min_games=100):
    h,meta,manifest=histograms(root)
    if any(v["known"]<min_known or v["known_games"]<min_games or min(v["classes"])==0 for v in meta.values()):
        raise ValueError("insufficient known WDL coverage/classes; do not activate blending")
    fitted=fit(h["train"]);base=fit(h["train"],fixed_k=400)
    for r in (fitted,base):
        r["validation_nll"]=loss(h["validation"],r["scale_cp"],r["draw_margin_cp"])
    return dict(pack_manifest_sha256=manifest,coverage=meta,fitted=fitted,fixed_400=base,
                validation_nll_improvement=base["validation_nll"]-fitted["validation_nll"],
                note="position-weighted diagnostic; game-grouped split; not a confidence interval or Elo result; no automatic recipe change")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--min-known",type=int,default=10000);p.add_argument("--min-games",type=int,default=100)
    a=p.parse_args()
    if a.min_known<1 or a.min_games<1:raise ValueError("positive sample gates required")
    r=report(a.pack,a.min_known,a.min_games)
    with a.out.open("x",encoding="utf-8") as f:json.dump(r,f,indent=2);f.write("\n")
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
