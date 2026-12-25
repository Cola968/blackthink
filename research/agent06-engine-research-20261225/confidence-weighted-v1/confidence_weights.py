"""Private proposed Blackthink fixed-label confidence weights, synthetic-only module.
No CLI, no data/materialization/training imports. Caller needs a separately admitted pack.
"""
from bisect import bisect_right
from collections import defaultdict
from hashlib import sha256
from math import exp, fsum
import json

VERSION = "AG06-CONFIDENCE-WEIGHT-V1"
Q = 1 << 20
CP_CUTS = (-300, -100, -30, 30, 100, 300)
MIN_STRATUM = 16
MIN_ADMITTED_TRAIN = 12000
MIN_ADMITTED_DEV = 3000
MIN_SELECTED_TRAIN = 11776
SCALE = 400
MAX_BUCKET_PROB_SHIFT = .003

class Block(ValueError):
    pass

def strict_int(x):
    return type(x) is int

def clip(v):
    if not strict_int(v):
        raise Block("noninteger cp")
    return max(-1000, min(1000, v))

def raw_q(cp20, cp80):
    """Fixed-point nearest half-up to exact formula .25+.75/(1+(d/100)^2)."""
    d = abs(clip(cp80) - clip(cp20))
    denom = 4 * (10000 + d*d)
    numer = 40000 + d*d
    return (2*Q*numer + denom) // (2*denom)

def sigmoid_cp(v):
    return 1/(1+exp(-clip(v)/SCALE))

def check_counts(admitted_train, admitted_dev, selected_train):
    if any(not strict_int(v) for v in (admitted_train, admitted_dev, selected_train)):
        raise Block("noninteger count")
    if admitted_train < MIN_ADMITTED_TRAIN or admitted_dev < MIN_ADMITTED_DEV:
        raise Block("12k/3k fresh minimum absent")
    if selected_train < MIN_SELECTED_TRAIN or selected_train>admitted_train or selected_train%128:
        raise Block("actual frozen selected rows not admissible/full batch")

def weight_rows(rows):
    """Return original row order and fixed-point Q20 weights.
    IDs are unique strings, rows are dicts exactly id,bucket,cp20,cp80.
    No dev/test or 200k reference field can be passed; do not use on any unadmitted cohort.
    """
    strata = defaultdict(list); seen = set(); raw = []; rowlist = list(rows)
    if not rowlist:
        raise Block("empty")
    for i, row in enumerate(rowlist):
        if set(row) != {"id","bucket","cp20","cp80"}:
            raise Block("unexpected/missing train field")
        rid = row["id"]; bucket = row["bucket"]
        if not isinstance(rid,str) or not rid or rid in seen:
            raise Block("empty/duplicate row id")
        if not strict_int(bucket) or not 0<=bucket<8:
            raise Block("invalid output bucket")
        seen.add(rid)
        raw.append(raw_q(row["cp20"],row["cp80"]))
        strata[bucket,bisect_right(CP_CUTS,clip(row["cp80"]))].append(i)
    normalized = [Q]*len(rowlist)
    for indices in strata.values():
        n=len(indices)
        if n<MIN_STRATUM:
            continue
        mass = n*Q
        total_raw = sum(raw[i] for i in indices)
        remainders=[]
        for i in indices:
            v,rem = divmod(raw[i]*mass,total_raw)
            normalized[i]=v
            remainders.append((rem,rowlist[i]["id"],i))
        left=mass-sum(normalized[i] for i in indices)
        if not 0<=left<n:
            raise AssertionError("apportionment arithmetic")
        # Hamilton largest remainder; stable ID breaks exact ties independently of row order.
        for _,_,i in sorted(remainders,key=lambda x:(-x[0],x[1]))[:left]:
            normalized[i]+=1
        if sum(normalized[i] for i in indices)!=mass:
            raise AssertionError("stratum mass")
    if sum(normalized)!=len(rowlist)*Q or min(normalized)<=0 or max(normalized)>4*Q:
        raise AssertionError("mass/weight bound")
    return normalized

def guard_report(rows, weights):
    rows=list(rows)
    if weights!=weight_rows(rows):
        raise Block("weights not exact deterministic frozen result")
    n=len(rows)
    total=sum(weights); sq=sum(w*w for w in weights)
    bucket_indices=defaultdict(list)
    for i,r in enumerate(rows):
        bucket_indices[r["bucket"]].append(i)
    shifts={}
    for b,indices in sorted(bucket_indices.items()):
        ps=[sigmoid_cp(rows[i]["cp80"]) for i in indices]
        unweighted=fsum(ps)/len(indices)
        weighted=fsum(weights[i]*p for i,p in zip(indices,ps))/sum(weights[i] for i in indices)
        shifts[str(b)]=weighted-unweighted
    ess=total*total/sq
    digest=sha256(json.dumps([[r["id"],w] for r,w in zip(rows,weights)],
        ensure_ascii=True,separators=(",",":")).encode("ascii")).hexdigest()
    failures=[]
    if 4*total*total < 3*n*sq:
        failures.append("ESS_BELOW_75_PERCENT")
    if any(abs(x)>MAX_BUCKET_PROB_SHIFT for x in shifts.values()):
        failures.append("BUCKET_PROBABILITY_MEAN_SHIFT")
    return {"version":VERSION,"selected":n,"mass_q20":total,
            "ess_fraction":ess/n,"bucket_probability_mean_shifts":shifts,
            "weights_order_sha256":digest,"failures":failures,"pass_weight_gate":not failures}
