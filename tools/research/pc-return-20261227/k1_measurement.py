#!/usr/bin/env python3
"""Offline K1 measurement-plan generator and paired opening-cluster analysis.

Implements the frozen concept in MESSPROTOKOLL-V2.md, not a match runner.
Plan takes 250 already verified, unique position IDs (one per line). Source
license, holdout disjointness and engine/rating provenance remain separate
required evidence. Does not read FENs or run engines. Analyze only complete
crossed cells, including forfeits; never discard individual games.
"""
import argparse,csv,hashlib,json,random
from itertools import combinations
from pathlib import Path
import numpy as np

OPPONENTS={
    "Stash 33.0":3273,"Black Marlin 5.0":3283,"Cadie 2.1":3284,
    "Alexandria 3.5":3404,"Stash 37.0":3421,"RubiChess 2.1":3454,"Berserk 6":3461,
    "Stockfish 11":3564,"Obsidian 7.0":3573,"Koivisto 8.0":3592,
}
SUBJECTS=("blackthink","control")

def plan(ids,seed):
    if len(ids)!=250 or len(set(ids))!=250 or any(not x or x.strip()!=x for x in ids):
        raise ValueError("need exactly 250 distinct nonempty opening IDs")
    rng=random.Random(seed); ids=sorted(ids); rng.shuffle(ids)
    opp=list(OPPONENTS);rng.shuffle(opp)
    # All 210 four-opponent subsets give equal coverage (84 cells/opponent)
    # and equal pair co-occurrence (28). Add four full cyclic orbits of ten
    # distinct subsets, greedily balancing pair overlap. Every added orbit
    # advances each opponent by four exposures, reaching exactly 100.
    subsets=list(combinations(range(10),4))
    pair_ids=list(combinations(range(10),2))
    overlap={pair:28 for pair in pair_ids}
    orbits={}
    for subset in subsets:
        orbit=tuple(sorted({tuple(sorted((x+i)%10 for x in subset)) for i in range(10)}))
        if len(orbit)==10:
            orbits[orbit]=None
    available=sorted(orbits)
    rng.shuffle(available)
    for k in range(4):
        target=28+(k+1)*60/45
        def penalty(orbit):
            return sum((overlap[pair]+sum(set(pair)<=set(x) for x in orbit)-target)**2
                       for pair in pair_ids)
        chosen=min(available,key=penalty)
        available.remove(chosen)
        subsets.extend(chosen)
        for subset in chosen:
            for pair in combinations(subset,2):overlap[pair]+=1
    rng.shuffle(subsets)
    cells=[(o,opp[j]) for o,subset in zip(ids,subsets) for j in subset]
    rng.shuffle(cells)
    return cells

def validate_plan(cells):
    if len(cells)!=1000 or len(set(cells))!=1000:
        raise ValueError("plan must contain 1000 unique opening/opponent cells")
    by_o={};by_e={e:0 for e in OPPONENTS}
    for o,e in cells:
        if e not in by_e or not o:raise ValueError("unknown opponent or empty opening")
        by_o[o]=by_o.get(o,0)+1;by_e[e]+=1
    if len(by_o)!=250 or set(by_o.values())!={4} or set(by_e.values())!={100}:
        raise ValueError("imbalanced cell allocation")
    return sorted(by_o)

def expected_games(cells):
    return {(o,e,s,c) for o,e in cells for s in SUBJECTS for c in ("white","black")}

def parse_games(cells,records):
    required=expected_games(cells);seen={}
    for r in records:
        key=tuple(r[k] for k in ("opening_id","opponent","subject","color"))
        if key not in required or key in seen:raise ValueError("unexpected or duplicate game: "+str(key))
        pts=float(r["points"])
        if pts not in (0.,.5,1.):raise ValueError("invalid result points")
        if r["termination"] not in ("normal","subject_forfeit","opponent_forfeit"):
            raise ValueError("unknown or unresolved termination")
        if (r["termination"]=="subject_forfeit" and pts!=0) or (r["termination"]=="opponent_forfeit" and pts!=1):
            raise ValueError("forfeit inconsistent with awarded points")
        seen[key]=(pts,r["termination"])
    if set(seen)!=required:raise ValueError(f"incomplete crossed results: {len(seen)}/{len(required)}")
    return seen

def elo(points,counts,ratings):
    # Logistic score model, fixed opponent ratings. Boundary perfect scores
    # do not have a finite MLE and are rejected rather than clipped.
    total=float(points.sum());n=float(counts.sum())
    if not 0<total<n:raise ValueError("no finite rating MLE for boundary score")
    lo=float(ratings.min()-2000);hi=float(ratings.max()+2000)
    for _ in range(48):
        mid=(lo+hi)/2
        expected=np.sum(counts/(1+10**((ratings-mid)/400)))
        if expected<total:lo=mid
        else:hi=mid
    return (lo+hi)/2

def evaluate(cells,records,bootstrap=1000,seed=28):
    openings=validate_plan(cells);seen=parse_games(cells,records)
    if bootstrap<20:raise ValueError("need at least 20 bootstrap draws (2000 recommended for reporting)")
    names=list(OPPONENTS);ratings=np.array(list(OPPONENTS.values()),dtype=float)
    points=np.zeros((250,2,10));counts=np.zeros((250,2,10));idx={o:i for i,o in enumerate(openings)}
    forfeits={s:{"subject_forfeit":0,"opponent_forfeit":0} for s in SUBJECTS}
    for (o,e,s,c),(p,t) in seen.items():
        i,j,k=idx[o],SUBJECTS.index(s),names.index(e);points[i,j,k]+=p;counts[i,j,k]+=1
        if t!="normal":forfeits[s][t]+=1
    low=ratings<3500;high=~low
    def metrics(p,n,keep=np.ones(10,dtype=bool)):
        l=low & keep; h=high & keep
        all_=np.array([elo(p[j,keep],n[j,keep],ratings[keep]) for j in range(2)])
        gap=np.array([elo(p[j,l],n[j,l],ratings[l])-elo(p[j,h],n[j,h],ratings[h]) for j in range(2)])
        return np.r_[all_,gap,gap[0]-gap[1]]
    center=metrics(points.sum(axis=0),counts.sum(axis=0))
    rng=np.random.default_rng(seed);draws=[];failed=0
    for _ in range(bootstrap):
        ix=rng.integers(0,250,250)
        try:draws.append(metrics(points[ix].sum(axis=0),counts[ix].sum(axis=0)))
        except ValueError:failed+=1
    if failed:raise ValueError(f"{failed} nonfinite bootstrap draws; cannot report reliable interval")
    # Two-look concept uses 97.5% intervals; no automatic stopping decisions.
    bounds=np.quantile(draws,[.0125,.9875],axis=0)
    keys=("blackthink_rating","control_rating","blackthink_low_minus_high","control_low_minus_high","delta_gap")
    loo={}
    for i,name in enumerate(names):
        keep=np.arange(10)!=i
        loo[name]=dict(zip(keys,map(float,metrics(points.sum(axis=0),counts.sum(axis=0),keep))))
    penta={s:{e:[0]*5 for e in names} for s in SUBJECTS}
    for o,e in cells:
        for subject in SUBJECTS:
            pair_points=sum(seen[o,e,subject,c][0] for c in ("white","black"))
            penta[subject][e][int(2*pair_points)]+=1
    return {"games":len(seen),"opening_clusters":250,"draws":bootstrap,"interval":.975,
            "forfeits":forfeits,"pentanomial_per_opponent":penta,"leave_one_opponent_out":loo,"metrics":{k:{"estimate":float(center[i]),"lo":float(bounds[0,i]),"hi":float(bounds[1,i])} for i,k in enumerate(keys)},
            "rating_source":"MESSPROTOKOLL-V2.md snapshot 2026-12-25; not live CCRL",
            "limitations":["fixed opponent ratings: list rating uncertainty not included","no two-way opponent/opening cluster bootstrap yet","no official CCRL rating","not a match or holdout authorization"]}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("plan");a.add_argument("opening_ids",type=Path);a.add_argument("--sha256",required=True);a.add_argument("--seed",type=int,required=True)
    b=sub.add_parser("analyze");b.add_argument("plan",type=Path);b.add_argument("results",type=Path);b.add_argument("--plan-sha256",required=True);b.add_argument("--bootstrap",type=int,default=2000);b.add_argument("--seed",type=int,default=28)
    z=p.parse_args()
    if z.cmd=="plan":
        if sha(z.opening_ids)!=z.sha256.lower():p.error("opening list pin differs")
        cells=plan(z.opening_ids.read_text().splitlines(),z.seed);validate_plan(cells)
        print(json.dumps({"opening_id_file_sha256":z.sha256.lower(),"seed":z.seed,"cells":cells,"games_per_subject":2000,"approval":False},indent=2))
    else:
        if sha(z.plan)!=z.plan_sha256.lower():p.error("plan pin differs")
        cells=[tuple(x) for x in json.loads(z.plan.read_text())["cells"]]
        with z.results.open(newline="") as f: r=list(csv.DictReader(f))
        result=evaluate(cells,r,z.bootstrap,z.seed);result.update(plan_sha256=sha(z.plan),results_sha256=sha(z.results))
        print(json.dumps(result,indent=2))
if __name__=="__main__":main()
