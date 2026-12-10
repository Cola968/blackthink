#!/usr/bin/env python3
"""Fit symmetric ordered-logistic WDL on own BTDATA1 train rows; score on validation."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

DTYPE = np.dtype([("board","V24"),("cp","<i2"),("wdl","u1"),("stm","u1"),("game","<u4")])
assert DTYPE.itemsize == 32

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def histogram(pack):
    manifest = json.loads((pack/"manifest.json").read_text())
    if manifest["format"] != "BTDATA1" or manifest["record_bytes"] != 32:
        raise ValueError("wrong pack format")
    hist = {s: np.zeros((65536,3), dtype=np.int64) for s in ("train","validation")}
    rows = dict.fromkeys(hist, 0)
    games = {s:set() for s in hist}
    seen = set()
    for entry in manifest["files"]:
        name, split = entry["file"], entry["split"]
        if Path(name).name != name or name in seen or split not in hist:
            raise ValueError("invalid shard manifest")
        seen.add(name)
        path = pack/name
        if digest(path) != entry["sha256"] or path.stat().st_size != 32*entry["rows"]:
            raise ValueError("shard checksum or length mismatch")
        with path.open("rb") as f:
            while len(a := np.fromfile(f, dtype=DTYPE, count=262144)):
                if np.any((a["wdl"]>2)&(a["wdl"]!=255)) or np.any(a["stm"]>1):
                    raise ValueError("invalid WDL/stm")
                rows[split] += len(a)
                games[split].update(np.unique(a["game"]).tolist())
                known = a[a["wdl"] != 255]
                idx = (known["cp"].astype(np.int32)+32768)*3+known["wdl"]
                hist[split] += np.bincount(idx,minlength=65536*3).reshape(-1,3)
    if rows != manifest["rows"] or games["train"] & games["validation"]:
        raise ValueError("split leakage or wrong row totals")
    return hist

def probabilities(cp, k, d):
    # k in centipawns, not Elo; d is symmetric draw threshold in centipawns.
    loss = expit((-cp-d)/k)
    win = expit((cp-d)/k)
    draw = np.maximum(0., 1.-loss-win)
    return np.stack((loss,draw,win),axis=-1)

def metrics(h, k, d):
    mask = h.sum(1)>0
    counts = h[mask]
    if not counts.sum():
        raise ValueError("no known result rows")
    p = probabilities(np.arange(-32768,32768)[mask],k,d)
    return float(-(counts*np.log(np.maximum(p,1e-15))).sum()/counts.sum())

def fit(train, validation):
    if np.any(train.sum(0)==0):
        raise ValueError("need every WDL class in train")
    result = minimize(lambda x: metrics(train,*np.exp(x)), np.log([250.,80.]),
                      method="L-BFGS-B", bounds=[(np.log(10),np.log(4000)),(np.log(.01),np.log(4000))])
    if not result.success:
        raise RuntimeError(result.message)
    k,d = np.exp(result.x)
    return {"K_cp":float(k),"draw_margin_cp":float(d),"train_nll":metrics(train,k,d),
            "validation_nll":metrics(validation,k,d),"train_known_rows":int(train.sum()),
            "validation_known_rows":int(validation.sum()),"fit_unit":"position; games correlated; no row-level CI",
            "model":"ordered logistic; p_loss=sigmoid((-cp-d)/K), p_win=sigmoid((cp-d)/K)"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pack",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--own-data-confirmed",action="store_true",required=True)
    a=p.parse_args()
    before=digest(a.pack/"manifest.json")
    h=histogram(a.pack)
    report=fit(h["train"],h["validation"])
    if before!=digest(a.pack/"manifest.json"):
        raise ValueError("pack manifest changed")
    report["pack_manifest_sha256"]=before
    with a.out.open("x") as f:
        json.dump(report,f,indent=2)
        f.write("\n")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
