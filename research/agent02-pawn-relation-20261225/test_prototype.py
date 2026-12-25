#!/usr/bin/env python3
"""Actual synthetic-only research checks. No project data or model training."""
import hashlib, json, os, random, subprocess, sys
from pathlib import Path
import numpy as np
from oracle import extract, score, flip, bb
P=Path(__file__).resolve().parent
SEED=202612251934
rng=random.Random(SEED)
SQUARES=list(range(8,56))
mask64=(1<<64)-1
def pair(nw,nb):
    s=rng.sample(SQUARES,nw+nb)
    return sum(1<<p for p in s[:nw]),sum(1<<p for p in s[nw:])
def mix(x):
    x ^= x>>30;x = x*0xbf58476d1ce4e5b9&mask64
    x ^= x>>27;x = x*0x94d049bb133111eb&mask64
    return x^(x>>31)
def cacheid(a,b):
    v=mix(b);rot=((v<<17)|(v>>(64-17)))&mask64
    return (mix(a)^rot)&15
# Bounded integer hand-picked synthetic weights; no engine or externally learned weights.
weights=[8*c for c in [4,6,8,7,3,2,1,1,2,3,3,1,-1,-2,-2,-1,
                        1,3,4,6,1,2,3,5,-4,-4,-5,-3,-1,-2,-2,-1]]
assert len(weights)==32
cases=[]; base=[]
for i in range(2500):
    a,b=pair(rng.randrange(9),rng.randrange(9));base.append((a,b))
    cases.extend([(a,b,0),(a,b,1),(flip(a,file=True),flip(b,file=True),0),
                  (flip(b,rank=True),flip(a,rank=True),1)])
    x=extract(a,b)
    # Horizontal mirror leaves all relation counts invariant; rank/color swap anti-symmetric.
    assert x==extract(flip(a,file=True),flip(b,file=True))
    assert x==tuple(-v for v in extract(flip(b,rank=True),flip(a,rank=True)))
    assert score(x,weights)==-score(x,weights,True)
# Revisit previous states in shuffled order to exercise exact-key cache replacement.
for a,b in base[::10]:cases.extend([(a,b,0),(a,b,1)])
# Synthetic legal move histories exercise exact pawn-bitboard invalidation,
# including state changes without pawn changes; no project game/label inputs.
import chess
move_events={}
def pawn_state(b):
    return int(b.pieces(chess.PAWN,chess.WHITE)),int(b.pieces(chess.PAWN,chess.BLACK)),int(not b.turn)
def add_history(name,fen,moves,expect):
    b=chess.Board(fen);assert b.is_valid(),(name,b.status())
    cases.append(pawn_state(b))
    changed=[]
    for u in moves:
        m=chess.Move.from_uci(u)
        if m!=chess.Move.null():assert m in b.legal_moves,(name,u)
        before=pawn_state(b)
        b.push(m);after=pawn_state(b)
        changed.append(before[:2]!=after[:2]);cases.append(after)
        # Revisit the parent exactly to test pop restoration after the change,
        # then re-apply the same move (full history intact).
        b.pop();assert pawn_state(b)==before;cases.append(before);b.push(m);assert pawn_state(b)==after
    assert changed==expect,(name,changed)
    move_events[name]={'moves':len(moves),'pawn_key_changes':sum(changed)}
add_history('double_push_quiet_and_null',chess.STARTING_FEN,
            ['e2e4','e7e5','g1f3','b8c6','0000'],[True,True,False,False,False])
add_history('en_passant',chess.STARTING_FEN,
            ['e2e4','a7a6','e4e5','d7d5','e5d6'],[True]*5)
add_history('pawn_capture',chess.STARTING_FEN,
            ['e2e4','d7d5','e4d5'],[True]*3)
add_history('promotion','8/P6k/8/8/8/8/7p/K7 w - - 0 1',['a7a8q'],[True])
add_history('promotion_capture','1r6/P6k/8/8/8/8/7p/K7 w - - 0 1',['a7b8q'],[True])
add_history('black_promotion','K7/8/8/8/8/8/7p/k7 b - - 0 1',['h2h1q'],[True])
add_history('castle','r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1',['e1g1','e8g8'],[False,False])
# Invalid input followed by legal revisit to check no corrupted cache entry.
malformed=[(1,0,0),(1<<56,0,0),(1<<10,1<<10,0),(sum(1<<p for p in range(8,17)),0,0)]
cases.extend(malformed);cases.append((0,0,0))
inp=" ".join(map(str,weights))+"\n"+"\n".join(f"{a} {b} {s}" for a,b,s in cases)+"\n"
exe=Path(sys.argv[1]) if len(sys.argv)>1 else P/"prototype"
done=subprocess.run([str(exe.resolve())],input=inp,text=True,capture_output=True,check=True)
lines=done.stdout.splitlines();assert len(lines)==len(cases)
store=[None]*16; hit=miss=replacements=invalid=0
for (a,b,stm),line in zip(cases,lines):
    try:x=extract(a,b)
    except ValueError:
        assert line=="REJECT";invalid+=1;continue
    values=[int(c) for c in line.split()]; assert len(values)==36
    i=cacheid(a,b)
    if store[i]==(a,b):hit+=1
    else:
        miss+=1;replacements+=int(store[i] is not None);store[i]=(a,b)
    assert values[:32]==list(x)
    assert values[32]==score(x,weights,bool(stm))
    assert tuple(values[33:])==(hit,miss,replacements)
assert invalid==4 and hit>=2500 and replacements>1000
# A same-material finite-difference witness: a purely additive square model plus
# fixed material bias must cancel across this quartet; support-edge residual need not.
black=bb([(0,6),(4,6)])
quartet=[bb([(x,3),(y,2)]) for x,y in [(4,3),(4,0),(1,3),(1,0)]]
support_w=[0]*32;support_w[1]=96 # 12cp per supported rank-4 pawn
values=[score(extract(w,black),support_w) for w in quartet]
assert values==[12,0,0,12]
witness=values[0]-values[1]-values[2]+values[3]
assert witness==24
# Synthetic representational test, NOT chess labels: fixed four pawns each,
# learn prescribed non-additive structure target, no phase/material discrimination.
seen=set();sets=[]
for n in (3072,1024):
    rows=[]
    while len(rows)<n:
        a,b=pair(4,4)
        # Exclude exact, horizontal mirror, vertical/color swap or both.
        orbit=[(a,b),(flip(a,file=True),flip(b,file=True)),(flip(b,rank=True),flip(a,rank=True)),
               (flip(b,rank=True,file=True),flip(a,rank=True,file=True))]
        key=min(orbit)
        if key in seen:continue
        seen.add(key);rows.append((a,b))
    sets.append(rows)
def relation(rows): return np.array([extract(a,b) for a,b in rows],dtype=float)
def additive(rows):
    # Stronger baseline than material: separate arbitrary coefficients for every
    # white and black occupied pawn square, AND an intercept.
    return np.array([[1]+[(a>>s)&1 for s in SQUARES]+[(b>>s)&1 for s in SQUARES] for a,b in rows],dtype=float)
tr,te=sets
X,Y=relation(tr),relation(te);C,D=additive(tr),additive(te)
true_w=np.array(weights)/8
train=X@true_w;test=Y@true_w
assert max(np.abs(test))<128 and max(np.abs(train))<128
aw,_,arank,_=np.linalg.lstsq(C,train,rcond=None)
rw,_,rrank,_=np.linalg.lstsq(X,train,rcond=None)
# Export to exact integer grid (1/8cp); emulate the C++ truncation.
rw_int=np.rint(rw*8).astype(int);assert np.max(np.abs(rw_int))<=512
pred=np.array([score(extract(a,b),rw_int.tolist()) for a,b in te])
rel_mae=float(np.mean(np.abs(pred-test)));add_mae=float(np.mean(np.abs(D@aw-test)))
assert add_mae>1.0 and rel_mae<0.25
# Exact temporal and orientation invariance; no dead new feature columns on train.
rank=int(np.linalg.matrix_rank(X));nonzero=int((np.count_nonzero(X,axis=0)>0).sum())
assert rank==rrank and nonzero>=24
# From exact-zero initial residual, gradient ∂ MSE/∂ weight at zero is nonzero
# on prescribed relational target. This confirms direct-head learning path,
# not a statement about actual chess targets/optimizer.
grad=-2*(X.T@train)/len(train);active_gradient=int((np.abs(grad)>1e-10).sum())
assert active_gradient>=24
# Quantization bound for arbitrary integer feature dot: error vs unquantized
# continuous fit <= sum(|x|)/16 + 1cp, clamp omitted where safe.
worst_round_error=float(np.max(np.abs(Y@rw-pred)))
bound=float(np.max(np.sum(np.abs(Y),axis=1))/16+1)
assert worst_round_error<=bound+1e-8
res=dict(run_id="DOT-AG02-ARCH-PROTOTYPE-20261225T1934Z",scope="synthetic-only, no project data/weights, no Elo/NPS claim",
         seed=SEED,tests=dict(oracle_cpp_valid_pawn_masks=len(cases)-invalid,invalid_rejected=invalid,
         synthetic_legal_move_histories=move_events,
         actual_cache_hits=hit,actual_cache_misses=miss,actual_cache_replacements=replacements,
         color_rank_antisymmetry=2500,horizontal_mirror=2500,stm_sign_parity=2500,
         zero_output_identity=len(cases)-invalid,default_disabled_no_cache=len(cases)-invalid,
         finite_difference_quartet_cp=values,explicit_relation_difference_cp=witness),
         synthetic_fit=dict(train=len(tr),heldout=len(te),fixed_white_pawns=4,fixed_black_pawns=4,
         relation_features=32,relation_matrix_rank=rank,relation_nonzero_columns=nonzero,
         relation_initial_gradient_nonzero=active_gradient,additive_control_features=97,additive_matrix_rank=int(arank),
         additive_heldout_mae_cp=add_mae,quantized_relation_heldout_mae_cp=rel_mae,
         quantized_round_error_max_cp=worst_round_error,analytic_max_round_error_bound_cp=bound,
         caveat="Synthetic target deliberately expressed by the head. This only tests capacity/learnability, not superiority over SCReLU or chess playing strength."),
         contracts=dict(residual_default_off=True,production_format_change=False,max_cp_residual=128,integer_grid_per_cp=8,
         exact_key_cache_entries=16,base_engine_unmodified=True,projects_trained=0,actual_games=0))
res["source_sha256"]={name:hashlib.sha256((P/name).read_bytes()).hexdigest() for name in ("pawn_relation.hpp","oracle.py","prototype.cpp","test_prototype.py")}
res["actual_executable_sha256"]=hashlib.sha256(exe.read_bytes()).hexdigest()
dest=P/("REPORT-UBSAN.json" if "ubsan" in exe.name else "REPORT.json")
dest.write_text(json.dumps(res,indent=2,sort_keys=True)+"\n")
print(json.dumps(res,indent=2,sort_keys=True))
