#!/usr/bin/env python3
"""Prospective separate selector; NEVER substitute E077 frozen rows.
Pre-label only. No raw-data access, labels or scores. Abstract fixtures only in selftest.
"""
import argparse,collections,hashlib,json,math
from fractions import Fraction
SCHEMA={"fen","canonical_sha256","phase","stm","legal_ep","repetition2","halfmove50","promo","forcing2","pawnonly",
        "reciprocal_rook","passed_pawn","index","ply","split","history_sha256","game_sha256","id"}
MINIMA={"legal_ep":.002,"repetition2":.02,"halfmove50":.03,"promo":.03,"forcing2":.50,"pawnonly":.01,"reciprocal_rook":.05,"passed_pawn":.20}
PHASES=("opening","middlegame","endgame")
COLORS=("white","black")
SPLITS=("train","validation")
def need(ok,msg):
    if not ok: raise ValueError(msg)
def rank(r):
    return hashlib.sha256(("AG05-PROSPECTIVE-RARE-V1:"+r["id"]).encode()).hexdigest()
def select(rows,goals):
    # Source replay/state/exclusion gates prerequisite. No data read, no labels.
    need(set(goals)==set(SPLITS) and all(type(n)is int and n>0 and n%8==0 for n in goals.values()),"invalid goals")
    by=collections.defaultdict(list);game_splits={};ids=set()
    for r in rows:
        need(set(r)==SCHEMA,"unexpected/label-derived fields")
        need(r["split"]in SPLITS and r["phase"]in PHASES and r["stm"]in COLORS,"invalid stratum")
        need(type(r["index"])is int and type(r["ply"])is int and r["ply"]>=1,"bad game/ply")
        need(r["id"]not in ids and all(type(r[k])is bool for k in MINIMA),"duplicate row or nonbool feature")
        ids.add(r["id"]);need(game_splits.setdefault(r["index"],r["split"])==r["split"],"game split crossover")
        by[r["split"],r["phase"],r["stm"]].append(r)
    used_keys=set();game_ply=collections.defaultdict(list);out=[];counts=collections.Counter();targeted=collections.Counter()
    status={};supplies={}
    for sp in SPLITS:
        n=goals[sp];cells={(sp,p,c):n//(4 if p=="middlegame" else 8)for p in PHASES for c in COLORS}
        target_limit=n//4;target_n=0
        mins={k:math.ceil(n*v)for k,v in MINIMA.items()};feats=collections.Counter()
        candidates=sorted([r for cell in cells for r in by[cell]],key=rank)
        # Multiple rows can represent one canonical key; supply counts distinct canonical IDs,
        # not raw positions, and do not guarantee simultaneous feasibility.
        supplies[sp]={k:len({r["canonical_sha256"]for r in candidates if r[k]})for k in MINIMA}
        def eligible(r):
            cell=(sp,r["phase"],r["stm"]);g=r["index"];p=r["ply"]
            return counts[cell]<cells[cell] and r["canonical_sha256"]not in used_keys and len(game_ply[g])<4 and all(abs(p-v)>=12 for v in game_ply[g])
        def add(r,t):
            cell=(sp,r["phase"],r["stm"]);out.append(r);counts[cell]+=1;used_keys.add(r["canonical_sha256"]);game_ply[r["index"]].append(r["ply"])
            feats.update(k for k in MINIMA if r[k])
            if t:targeted[sp]+=1
        # Rare priority: smallest available canonical supply / required deficit.
        # Only state features; deterministic ties and multi-deficit benefit.
        while target_n<target_limit:
            deficits={k:mins[k]-feats[k] for k in MINIMA if mins[k]>feats[k]}
            if not deficits:break
            eligible_rows=[r for r in candidates if eligible(r)]
            supply={k:len({r["canonical_sha256"]for r in eligible_rows if r[k]})for k in deficits}
            viable=[k for k in deficits if supply[k]>0]
            if not viable:break
            # Forcing/passers abundant; let representative part deliver them; prioritize rarity.
            k=min(viable,key=lambda k:(Fraction(supply[k],deficits[k]),k))
            possible=[r for r in eligible_rows if r[k]]
            best=min(possible,key=lambda r:(-sum(Fraction(deficits[f],max(1,supply[f]))for f in deficits if r[f]),rank(r)))
            add(best,True);target_n+=1
        # Representative hash rank in fixed cells, no score or test outcome.
        for r in candidates:
            if eligible(r):add(r,False)
        short_cells={str(k):v-counts[k]for k,v in cells.items()if counts[k]!=v}
        fail={k:v-feats[k]for k,v in mins.items()if feats[k]<v}
        status[sp]={"targeted":target_n,"representative":sum(counts[k]for k in cells)-target_n,"quota_counts":dict(feats),
                    "minima":mins,"short_cells":short_cells,"quota_shortfalls":fail,
                    "status":"FEASIBLE_SELECTION_NOT_RELEASE"if not short_cells and not fail else "BLOCK_GREEDY_OR_SUPPLY_SHORTFALL"}
    passed=all(x["status"]=="FEASIBLE_SELECTION_NOT_RELEASE"for x in status.values())
    return out,dict(status="PROSPECTIVE_SELECTOR_REVIEW_PENDING"if passed else"BLOCK_NO_PROMOTION",split_reports=status,
        canonical_supply_upper_bound=supplies,training_authorized=False,labels_authorized=False,active_E077_unchanged=True)
def selftest():
    # Abstract metadata fixtures; legal-state proof not claimed.
    def fixture(all_features=True):
        rs=[]
        for si,sp in enumerate(SPLITS):
            for pi,p in enumerate(PHASES):
                for ci,c in enumerate(COLORS):
                    for j in range(8 if p=="middlegame"else 4):
                        g=10000*si+1000*pi+100*ci+j; k=str(g)
                        r=dict(index=g,ply=24,split=sp,phase=p,stm=c,fen="synthetic",id=k,canonical_sha256=k,history_sha256=k,game_sha256=k)
                        r.update({f:all_features for f in MINIMA});rs.append(r)
        return rs
    rows=fixture();goals={"train":32,"validation":32}
    a,rep=select(rows,goals);need(len(a)==64 and rep["status"]=="PROSPECTIVE_SELECTOR_REVIEW_PENDING","feasible fixture")
    b,rep2=select(list(reversed(rows)),goals);need(a==b and rep==rep2,"not deterministic")
    _,fail=select(fixture(False),goals);need(fail["status"]=="BLOCK_NO_PROMOTION","infeasible fixture passed")
    bad=fixture();bad[0]["label20000"]=0
    try:select(bad,goals)
    except ValueError:pass
    else:raise RuntimeError("label field accepted")
    bad=fixture();bad[-1]["index"]=bad[0]["index"]
    try:select(bad,goals)
    except ValueError:pass
    else:raise RuntimeError("game split crossover")
    return dict(tests=5,status="PASS",actual_source_selection=False,active_E077_unchanged=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--selftest",action="store_true");a=p.parse_args()
    need(a.selftest,"only abstract fixture CLI supported; separate prereg needed for real candidates")
    print(json.dumps(selftest(),sort_keys=True))
