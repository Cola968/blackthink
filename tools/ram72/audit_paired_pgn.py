"""Read-only, fail-closed independent PGN audit. Actual evidence is mandatory.
Manifest is frozen externally, with complete expected pair assignment (not inferred
from observed Round). No engine execution or reconstruction of missing history.
"""
import argparse, collections, hashlib, io, json, math, pathlib
import chess, chess.pgn
import numpy as np

def require(v, msg):
    if not v: raise ValueError(msg)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def fit(points, counts, anchor):
    # Score model, not WDL likelihood or an official rating. No finite MLE at sweep.
    total=np.sum(points,axis=-1); n=np.sum(counts,axis=-1)
    if np.any((total<=0)|(total>=n)): raise ValueError("unbounded rating in sample")
    lo=np.full_like(total,float(min(anchor)-6000)); hi=np.full_like(total,float(max(anchor)+6000))
    for _ in range(60):
        m=(lo+hi)/2
        pred=np.sum(counts/(1+10**((anchor-m[...,None])/400)),axis=-1)
        lo=np.where(pred<total,m,lo); hi=np.where(pred>=total,m,hi)
    return (lo+hi)/2

def audit(raw, manifest):
    require(sha(raw)==manifest["pgn_sha256"], "PGN SHA mismatch")
    candidate=manifest["candidate"]; anchors=manifest["anchors"]
    require(candidate not in anchors and anchors, "participant alias overlap")
    expected={}; by_op=collections.Counter(); clusters={}; opening_to_cluster={}; cluster_to_opening={}; opponent_openings=set()
    for p in manifest["pairs"]:
        opp=p["opponent"]; pid=p["pair_id"]; cid=p["cluster_id"]
        require(opp in anchors and pid and cid, "invalid expected pair")
        require((opp,pid) not in clusters, "duplicate manifest pair")
        opening=sha(json.dumps([p["start_fen"],p["opening_uci"]],separators=(",",":")).encode())
        require((opp,opening) not in opponent_openings,"duplicate opening for opponent")
        require(opening_to_cluster.get(opening,cid)==cid and cluster_to_opening.get(cid,opening)==opening,"inconsistent shared opening cluster")
        opponent_openings.add((opp,opening)); opening_to_cluster[opening]=cid; cluster_to_opening[cid]=opening
        clusters[opp,pid]=cid; by_op[opp]+=1
        for color in ("white","black"):
            key=(opp,str(p["round_"+color]),color)
            require(key not in expected, "ambiguous manifest round/color mapping")
            expected[key]=p
    require(by_op==collections.Counter(manifest["pairs_per_opponent"]), "unexpected fixture count")
    require(set(by_op)==set(anchors), "missing opponent")
    counts=collections.Counter(); paired=collections.defaultdict(list); term=collections.Counter()
    seen=set(); plies=0; game_hashes=set()
    fh=io.StringIO(raw.decode("utf-8-sig"))
    allow=set(manifest.get("allowed_adjudication_headers",[]))
    while True:
        game=chess.pgn.read_game(fh)
        if game is None: break
        require(not game.errors, "PGN parser errors")
        h=game.headers; w,b=h["White"],h["Black"]
        require((w==candidate) != (b==candidate), "unexpected participant")
        opp=b if w==candidate else w; color="white" if w==candidate else "black"
        key=(opp,h.get("Round"),color)
        require(key in expected and key not in seen, "unexpected or repeated round/color: "+repr(key))
        seen.add(key); p=expected[key]
        board=game.board(); start=board.fen(en_passant="fen")
        require(start==p["start_fen"], "start position mismatch")
        moves=[]
        for m in game.mainline_moves():
            require(m in board.legal_moves, "illegal ply")
            moves.append(m.uci());board.push(m)
        require(moves[:len(p["opening_uci"])]==p["opening_uci"],"full opening prefix mismatch")
        require(len(moves)>=len(p["opening_uci"]), "truncated opening")
        plies+=len(moves)
        result=h["Result"]; t=h.get("Termination","").strip().lower()
        reason=t+" "+h.get("TerminationDetails","").lower()
        require(result in ("1-0","0-1","1/2-1/2"), "unfinished or invalid result")
        require(not any(x in reason for x in ("time forfeit","time loss","timeout","disconnect","abandon","illegal","crash","unterminated","error","stall")), "fault: "+reason)
        out=board.outcome(claim_draw=True)
        if out is not None:
            require(out.result()==result, "natural termination result mismatch")
            term["natural:"+out.termination.name]+=1
        else:
            require(t in allow, "nonterminal result without authorized adjudication header: "+repr(t))
            term["adjudicated_unverified:"+t]+=1
        # Identical transcript across different explicit fixture IDs is possible in
        # deterministic engines; report it, never silently count duplicated IDs.
        gh=sha(json.dumps([w,b,start,moves,result],separators=(",",":")).encode())
        counts["duplicate_transcripts"]+=gh in game_hashes;game_hashes.add(gh)
        pts=.5 if result=="1/2-1/2" else float((result=="1-0")== (color=="white"))
        paired[opp,p["pair_id"]].append((color,pts))
        counts["games"]+=1
    require(seen==set(expected), "missing expected games")
    require(all(len(v)==2 and {c for c,_ in v}=={"white","black"} for v in paired.values()),"incomplete color pair")
    names=sorted(anchors); ix={x:i for i,x in enumerate(names)}
    report={}; block=collections.defaultdict(lambda: np.zeros((2,len(names))))
    for opp in names:
        vals=[v for (o,p),v in paired.items() if o==opp]
        scores=[x for v in vals for _,x in v]
        penta=[0]*5
        for v in vals:penta[round(2*sum(x for _,x in v))]+=1
        report[opp]={"wdl":[scores.count(1),scores.count(.5),scores.count(0)],"penta":penta,"points":sum(scores),"games":len(scores)}
    for (opp,pid),v in paired.items():
        a=block[clusters[opp,pid]]
        a[0,ix[opp]]+=sum(x for _,x in v);a[1,ix[opp]]+=2
    mats=np.array(list(block.values())); points=mats[:,0,:].sum(0); ns=mats[:,1,:].sum(0); A=np.array([anchors[o] for o in names])
    point=float(fit(points,ns,A))
    # Stratify shared cluster blocks by actual opponent-count vector; shared
    # openings are resampled jointly while fixed per-opponent budgets stay fixed.
    strata=collections.defaultdict(list)
    for row in mats:strata[tuple(row[1])].append(row)
    rng=np.random.default_rng(271828); pboot=np.zeros((10000,len(names))); nboot=np.zeros_like(pboot)
    for rows in strata.values():
        a=np.array(rows)
        # small chunks cap memory
        for start in range(0,10000,250):
            ix2=rng.integers(0,len(a),size=(min(250,10000-start),len(a)))
            s=a[ix2].sum(1)
            pboot[start:start+len(s)]+=s[:,0,:];nboot[start:start+len(s)]+=s[:,1,:]
    # Swept bootstrap samples can have infinite MLE. Report unbounded rather
    # than omit samples or invent precision; the structural audit remains valid.
    unbounded=int(np.sum((pboot.sum(1)==0)|(pboot.sum(1)==nboot.sum(1))))
    valid=np.array([j for j in range(len(pboot)) if 0<pboot[j].sum()<nboot[j].sum()],dtype=int)
    dist=np.full(len(pboot),np.nan)
    dist[pboot.sum(1)==0]=-np.inf;dist[pboot.sum(1)==nboot.sum(1)]=np.inf
    if len(valid):dist[valid]=fit(pboot[valid],nboot[valid],A)
    ci=np.quantile(dist,[.025,.975],method="nearest")
    def finite(x):return float(x) if math.isfinite(float(x)) else None
    loo={}
    if len(names)>1:
        for i,name in enumerate(names):
            keep=np.arange(len(names))!=i
            try:loo[name]=float(fit(points[keep],ns[keep],A[keep]))
            except ValueError:loo[name]=None
    return {"scope":"PGN_STRUCTURE_ONLY_NOT_OFFICIAL_RATING","pgn_sha256":sha(raw),"games":counts["games"],"pairs":len(paired),"legal_plies":plies,"duplicate_transcripts":counts["duplicate_transcripts"],"termination":dict(term),"per_opponent":report,"rating_score_model":point,"conditional_cluster_bootstrap_ci95":[finite(x) for x in ci],"unbounded_boot_samples":unbounded,"leave_one_out":loo,"shared_clusters":len(block),"warning":"conditional on provided frozen manifest and anchors; adjudication score/effective clock/network provenance require separate audit; no official rating"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--pgn",required=True);p.add_argument("--manifest",required=True);p.add_argument("--manifest-sha256",required=True)
    a=p.parse_args();raw=pathlib.Path(a.pgn).read_bytes();m=pathlib.Path(a.manifest).read_bytes()
    require(sha(m)==a.manifest_sha256,"manifest SHA mismatch");print(json.dumps(audit(raw,json.loads(m)),sort_keys=True,allow_nan=False))
if __name__=="__main__":main()
