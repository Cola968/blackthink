"""Offline screen only. Requires numpy, no engine integration or test-suite fitting.
Metadata CSV: case,game_id,position_key,split,teacher_cp (STM centipawns).
Position keys must be canonical, including mirror policy, supplied by pack verifier.
Features CSV: output of n6_threat_probe NET --root, same unique numeric case IDs.
Only the independently reconciled training/validation pack may be supplied.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

FEATURES = [f"{side}_{f}" for side in ("us","them")
            for f in [*(f"{kind}_{p}" for kind in ("attacked","hanging") for p in "pnbrq"),
                      "king_ring","pinned_attacked"]]

def read_rows(path):
    rows = {}
    with open(path, newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            key = int(row["case"])
            if key in rows:
                raise ValueError(f"duplicate case {key}")
            rows[key] = row
    if not rows:
        raise ValueError("empty CSV")
    return rows

def metrics(y, pred):
    err = pred-y
    return {"n": len(y), "mae_cp": float(np.mean(abs(err))),
            "rmse_cp": float(np.sqrt(np.mean(err**2))),
            "abs_error_ge_150cp": float(np.mean(abs(err)>=150))}

def fit(x, y, tr, penalty=0.01):
    mean = x[tr].mean(axis=0)
    std = x[tr].std(axis=0)
    std[std<1e-8] = 1
    z = (x-mean)/std
    a = np.column_stack((np.ones(len(z)), z))
    p = np.eye(a.shape[1])*penalty*tr.sum()
    p[0,0] = 0
    w = np.linalg.solve(a[tr].T@a[tr]+p, a[tr].T@y[tr])
    beta = w[1:]/std
    intercept = w[0]-mean@beta
    return intercept+x@beta, {"intercept":float(intercept),"coefficients":beta.tolist()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--features",type=Path,required=True)
    parser.add_argument("--metadata",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    f,m = read_rows(args.features),read_rows(args.metadata)
    if f.keys()!=m.keys(): raise ValueError("feature/metadata ID mismatch")
    ids=sorted(m)
    if any(f[i]["move"]!="root" for i in ids): raise ValueError("requires root mode")
    if any(m[i]["split"] not in ("train","val") for i in ids): raise ValueError("only train/val allowed")
    tr=np.array([m[i]["split"]=="train" for i in ids])
    if tr.sum()<30 or (~tr).sum()<30: raise ValueError("at least 30 positions per split")
    for field in ("game_id","position_key"):
        a={m[i][field] for i,t in zip(ids,tr) if t}
        b={m[i][field] for i,t in zip(ids,tr) if not t}
        if "" in a|b or a&b: raise ValueError(f"missing/overlap: {field}")
    y=np.array([float(m[i]["teacher_cp"]) for i in ids])
    raw=np.array([float(f[i]["static_cp"]) for i in ids])
    x=np.array([[float(f[i][k]) for k in FEATURES] for i in ids])
    if not np.isfinite(np.r_[y,raw,x.ravel()]).all(): raise ValueError("nonfinite data")
    # Same fixed ridge policy; matched calibration control isolates added features.
    cal,cal_w=fit(raw[:,None],y,tr)
    threat,threat_w=fit(np.column_stack((raw,x)),y,tr)
    out={"status":"OFFLINE_SCREEN_ONLY","features":["static_cp",*FEATURES],
         "sha256":{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.features,args.metadata)},
         "models":{"calibration":cal_w,"threat":threat_w},
         "metrics":{split:{name:metrics(y[mask],pred[mask]) for name,pred in
                    (("raw",raw),("calibration",cal),("threat",threat))}
                   for split,mask in (("train",tr),("val",~tr))},
         "limitations":["Labels are searched STM scores, not exact static truth.",
                        "Canonical keys and exclusion of suites must be verified upstream.",
                        "No search performance, Elo, or release claim."]}
    args.output.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(out["metrics"],indent=2))

if __name__=="__main__":main()
