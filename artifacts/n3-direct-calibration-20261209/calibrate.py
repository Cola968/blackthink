#!/usr/bin/env python3
"""Project paired gauntlet results onto documented CCRL Blitz anchors.

Not an official CCRL rating; differing hardware/time control can introduce systematic bias.
"""
import argparse
import collections
import json
import math
from pathlib import Path
import random
import sys

def expected(d):
    return 1 / (1 + 10 ** (-d / 400))

def solve(points, ratings, counts):
    if sum(points) <= 0: return -math.inf
    if sum(points) >= sum(counts): return math.inf
    lo, hi = -1000., 6000.
    for _ in range(60):
        mid = (lo+hi)/2
        if sum(n*expected(mid-r) for n,r in zip(counts,ratings)) < sum(points):
            lo=mid
        else: hi=mid
    return (lo+hi)/2

def estimate(groups, ratings):
    return solve([sum(groups[o])*2 for o in groups], [ratings[o] for o in groups],
                 [len(groups[o])*2 for o in groups])

def prepare(records, reference, manifest, min_games=100, min_pairs=10):
    by_opp = {r["id"]:r for r in reference}
    opponents = {r["id"]:r for r in manifest["opponents"]}
    versions = set(manifest["versions"])
    games = collections.defaultdict(dict)
    forfeits = collections.Counter()
    for row in records:
        v,o,idx,c = row["version"],row["opponent"],row["pair"],row["blackthink_white"]
        if v not in versions or o not in opponents or type(idx) != int or not 0 <= idx < manifest["pairs"]:
            raise ValueError("game outside preregistered manifest")
        if type(c) != bool or row["tc"] != manifest["tc"] or row["blackthink_points"] not in (0,.5,1):
            raise ValueError("invalid game record")
        color_points={"1-0":1,"0-1":0,"1/2-1/2":.5}[row["result"]]
        if row["blackthink_points"] != (color_points if c else 1-color_points):
            raise ValueError("result inconsistent with color and score")
        key=(v,o,idx,c)
        if key in games[v]: raise ValueError("duplicate color game")
        games[v][key]=row
        if row.get("forfeit"): forfeits[v,row["forfeit"]]+=1
    grouped={}
    for v in sorted(versions):
        groups={}
        opening_by_pair={}
        for o, installed in opponents.items():
            r=by_opp.get(o,{})
            if not r.get("rating_source_verified") or not all(r.get(k) for k in
                ("rating","error","games","list","list_date","source_url","engine_version","commit","licence","binary_sha256")):
                raise ValueError(f"{o}: unverified or incomplete anchor metadata")
            if r["binary_sha256"] != installed["sha256"]:
                raise ValueError(f"{o}: binary SHA mismatch")
            if not 0 < r["rating"] < 5000 or not 0 < r["error"] < 1000 or r["games"] < 300:
                raise ValueError(f"{o}: invalid/insufficient reference rating")
            scores=[]
            for i in range(manifest["pairs"]):
                pair=[games[v].get((v,o,i,c)) for c in (True,False)]
                if any(x is None for x in pair): raise ValueError(f"{v}/{o}: incomplete pair {i}")
                if pair[0]["opening"] != pair[1]["opening"]:
                    raise ValueError("opening mismatch within color pair")
                opening_by_pair.setdefault(i,pair[0]["opening"])
                if opening_by_pair[i] != pair[0]["opening"]:
                    raise ValueError("opening mismatch between opponents")
                scores.append(sum(x["blackthink_points"] for x in pair)/2)
            if len(scores)<min_pairs: raise ValueError(f"{v}/{o}: too few pairs")
            groups[o]=scores
        if len(set(opening_by_pair.values())) != len(opening_by_pair):
            raise ValueError("duplicate opening pairs")
        if sum(len(x)*2 for x in groups.values()) < min_games:
            raise ValueError(f"{v}: too few games")
        informative=[o for o,s in groups.items() if .05 <= sum(s)/len(s) <= .95]
        if len(informative)<5:
            raise ValueError(f"{v}: only {len(informative)} informative opponents (need at least 5); pilot a wider pool")
        grouped[v]=groups
    return grouped, forfeits

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--games",required=True)
    ap.add_argument("--ratings",required=True)
    ap.add_argument("--manifest")
    ap.add_argument("--min-games",type=int,default=100)
    ap.add_argument("--min-pairs",type=int,default=10)
    ap.add_argument("--boot",type=int,default=10000)
    ap.add_argument("--seed",type=int,default=20261207)
    a=ap.parse_args()
    if a.boot<1000 or a.min_games<100 or a.min_pairs<10: ap.error("minimum 100 games, 10 pairs/opponent, 1000 bootstraps")
    try:
        records=[json.loads(line) for line in Path(a.games).read_text().splitlines() if line.strip()]
        refs=json.loads(Path(a.ratings).read_text())
        manifest=json.loads(Path(a.manifest or Path(a.games).with_name("manifest.json")).read_text())
        groups,forfeits=prepare(records,refs,manifest,a.min_games,a.min_pairs)
    except (ValueError,KeyError,OSError,TypeError) as ex:
        print(f"NO ELO REPORTED: {ex}",file=sys.stderr); return 2
    rng=random.Random(a.seed)
    ref={r["id"]:r for r in refs}
    ratings={o:r["rating"] for o,r in ref.items()}
    for v,d in groups.items():
        boot=[]
        for _ in range(a.boot):
            # Resample entire color pairs, retaining their correlation. The same sampled
            # opening indices are used for every opponent to retain opening correlations.
            indices=rng.choices(range(len(next(iter(d.values())))),k=len(next(iter(d.values()))))
            sampled={o:[g[i] for i in indices] for o,g in d.items()}
            anchors={o:rng.gauss(ratings[o],ref[o]["error"]/1.96) for o in d}
            boot.append(estimate(sampled,anchors))
        boot.sort()
        n=sum(len(x)*2 for x in d.values())
        print(f"{v}: {estimate(d,ratings):.1f} Elo, 95% paired bootstrap CI [{boot[int(.025*a.boot)]:.1f}, {boot[int(.975*a.boot)-1]:.1f}], {n} games")
        for o,s in d.items():
            print(f"  {o}: {len(s)*2} games, {sum(s)/len(s):.1%}, reference {ratings[o]}")
        print(f"  time forfeits: candidate {forfeits[v,'candidate']}, reference {forfeits[v,'baseline']}")
    print("Self-measured CCRL-Blitz-anchored experimental estimate; not an official rating; time/hardware mismatch not in CI.")
    return 0

if __name__=="__main__": sys.exit(main())
