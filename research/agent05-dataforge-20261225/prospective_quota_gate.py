#!/usr/bin/env python3
"""Prospective coverage gate on *pre-label* frozen rows for a new Fresh contract.
This gate deliberately does not read teacher labels or protected tests. It does NOT
replace the full replay/original game, known exclusion/holdout and label binding gate.
No data generation, no training or production permission.
"""
import argparse,collections,hashlib,json,math,sys
from pathlib import Path
import chess
from quality_gate import network_key
from storage_preflight import STAGES
# Rare minima deliberately provisional: freeze before generating new games.
# If bounded prescreen cannot reach them => BLOCK; never quietly change the threshold.
MIN_RATE={"legal_ep":.002,"repetition2":.02,"halfmove50":.03,
          "legal_promotion":.03,"pawn_endgame":.01,
          "passed_pawn":.20,"forcing_ge2":.50,"mutually_rook_endgame":.05}
PHASE_WEIGHTS={"opening":.125,"middlegame":.25,"endgame":.125}
TARGETED={"legal_ep","repetition2","halfmove50","legal_promotion","pawn_endgame","mutually_rook_endgame","forcing_ge2"}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def attrs(b):
    ls=list(b.legal_moves)
    pawn_only=not any(b.pieces(p,c) for p in (chess.KNIGHT,chess.BISHOP,chess.ROOK,chess.QUEEN) for c in (chess.WHITE,chess.BLACK))
    rook_only=bool(b.pieces(chess.ROOK,chess.WHITE) and b.pieces(chess.ROOK,chess.BLACK)) and not any(b.pieces(p,c) for p in (chess.KNIGHT,chess.BISHOP,chess.QUEEN) for c in (chess.WHITE,chess.BLACK))
    passed=any(all(not(abs(chess.square_file(x)-chess.square_file(y))<=1 and ((chess.square_rank(y)>chess.square_rank(x)) if c else (chess.square_rank(y)<chess.square_rank(x)))) for y in b.pieces(chess.PAWN,not c)) for c in (chess.WHITE,chess.BLACK) for x in b.pieces(chess.PAWN,c))
    return dict(legal_ep=b.has_legal_en_passant(),repetition2=b.is_repetition(2),halfmove50=b.halfmove_clock>=50,legal_promotion=any(m.promotion for m in ls),pawn_endgame=pawn_only,passed_pawn=passed,forcing_ge2=sum(bool(b.is_capture(m) or m.promotion or b.gives_check(m))for m in ls)>=2,mutually_rook_endgame=rook_only)
def assess(counts,goal):
    fail=[]
    for split,target in goal.items():
        c=counts[split]
        if c["rows"]!=target: fail.append(split+":count")
        if not math.ceil(.70*target)<=c["representative"]<=math.floor(.75*target):fail.append(split+":representative_ratio")
        for ph,weight in PHASE_WEIGHTS.items():
            for stm in ("white","black"):
                # <=2 percentage-point absolute discrepancy per phase/color cell
                if not math.ceil((weight-.02)*target)<=c[ph+"/"+stm]<=math.floor((weight+.02)*target):
                    fail.append(split+":"+ph+"/"+stm)
        for k,r in MIN_RATE.items():
            if c[k]<math.ceil(r*target):fail.append(split+":rare_min:"+k)
    return dict(status="COVERAGE_OK_NOT_RELEASE" if not fail else "BLOCK_COVERAGE",fail=fail,
                training_authorized=False,production_gate_approved=False,
                global_historical_clearance=False,generation_permitted=False,
                scope="prelabel state/strata gate only; original provenance/exclusion and label gates still required")
def evaluate(path,stage,namespace):
    need(namespace.startswith("FRESH-") and len(namespace)>=12,"coordinator-issued namespace required")
    counts=collections.defaultdict(collections.Counter);keys=set();game_split={};game_plies=collections.defaultdict(list)
    with path.open()as f:
        for i,line in enumerate(f):
            r=json.loads(line);need(type(r["id"]) is int and r["id"]==i,"ordered row identity broken")
            # No teacher outputs/timing/reward-dependent selection fields prior to freeze.
            need(not any(k.startswith(("actual","best","label","teacher","score","reward","wdl")) for k in r),"prelabel freeze contains label-derived data")
            gid=r["game_id"];need(gid.startswith(namespace+"-"),"unexpected namespace")
            split="validation" if hashlib.sha256((namespace+"-SPLIT:"+gid).encode()).digest()[0]<52 else "train"
            need(r["split"]==split and game_split.setdefault(gid,split)==split,"game split changed")
            b=chess.Board()
            need(len(r["history_moves"])==r["ply"],"ply mismatch")
            for u in r["history_moves"]:
                m=chess.Move.from_uci(u);need(m in b.legal_moves,"illegal move");b.push(m)
            need(not b.is_check() and not b.is_game_over() and not b.is_repetition(3),"not a valid static eval sample")
            need(b.fen(en_passant="fen")==r["true_fen"],"true FEN mismatch")
            k=network_key(b);need(k==r["canonical_sha256"] and k not in keys,"canonical duplicate or mismatch");keys.add(k)
            need(len(game_plies[gid])<4 and all(abs(r["ply"]-v)>=12 for v in game_plies[gid]),"game spacing/cap")
            game_plies[gid].append(r["ply"])
            phase="endgame" if len(b.piece_map())<=12 else "middlegame" if len(b.piece_map())<=24 else "opening"
            stm="white" if b.turn else "black"
            need(r["phase"]==phase and r["stm"]==stm,"phase or STM mismatch")
            c=counts[split];c["rows"]+=1;c[phase+"/"+stm]+=1
            a=attrs(b)
            if r["tier"]=="representative": c["representative"]+=1
            else:
                need(r["tier"] in TARGETED and a[r["tier"]],"targeted tier lacks its declared state attribute")
                c["targeted"]+=1
            for key,val in a.items():c[key]+=int(val)
    t,d=STAGES[stage];res=assess(counts,{"train":t,"validation":d});res["counts"]={k:dict(v)for k,v in counts.items()};res["frozen_sha256"]=hashlib.file_digest(path.open("rb"),"sha256").hexdigest()
    return res
def selftest():
    goals={"train":12000,"validation":3000};c=collections.defaultdict(collections.Counter)
    for s,target in goals.items():
        c[s]["rows"]=target;c[s]["representative"]=int(.72*target)
        for ph,w in PHASE_WEIGHTS.items():
            for stm in ("white","black"):c[s][ph+"/"+stm]=round(target*w)
        for k,r in MIN_RATE.items():c[s][k]=math.ceil(target*r)
    need(assess(c,goals)["status"]=="COVERAGE_OK_NOT_RELEASE","positive fixture")
    # Change exactly one count so each independent guard must stop.
    for split,k in (("train","legal_ep"),("validation","representative"),
                    ("validation","rows"),("train","opening/white"),("validation","pawn_endgame")):
        old=c[split][k];c[split][k]=0
        need(assess(c,goals)["status"]=="BLOCK_COVERAGE","negative fixture "+k);c[split][k]=old
    b=chess.Board()
    for u in ["e2e4","a7a6","e4e5","d7d5"]:b.push_uci(u)
    need(attrs(b)["legal_ep"],"synthetic legal EP")
    return {"status":"PASS","tests":7,"production_gate_approved":False,"training_authorized":False}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--selftest",action="store_true");p.add_argument("--frozen",type=Path);p.add_argument("--stage",choices=STAGES);p.add_argument("--namespace");a=p.parse_args()
    res=selftest() if a.selftest else evaluate(a.frozen,a.stage,a.namespace)
    print(json.dumps(res,sort_keys=True));sys.exit(2 if res["status"].startswith("BLOCK") else 0)
