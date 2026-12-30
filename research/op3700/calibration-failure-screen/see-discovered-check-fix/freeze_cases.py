"""Existing actual six residual SEE errors and mirrors plus independent synthetic controls."""
import json,hashlib
from pathlib import Path
import chess
D=Path(__file__).parent;R=D.parents[2]/'endgame/see-independent-dynpin-opt-20261230/comparison-dynpin.jsonl'
# locate through failure-screen/calibration/ram72
R=D.parent.parent.parent/'endgame/see-independent-dynpin-opt-20261230/comparison-dynpin.jsonl'
assert hashlib.sha256(R.read_bytes()).hexdigest()=='8d64bd5b44232beaf7786037568aed5cdad0372948c225a3e0dec610c41cdf6d'
VAL={1:100,2:310,3:330,4:500,5:950,6:20000}
def immediate(b,m):return (100 if b.is_en_passant(m) else VAL[b.piece_type_at(m.to_square)] if b.is_capture(m) else 0)+(VAL[m.promotion]-100 if m.promotion else 0)
def reply(b,target):
 best=0
 for m in list(b.generate_legal_captures(to_mask=chess.BB_SQUARES[target])):
  gain=immediate(b,m);b.push(m);score=gain-reply(b,target);b.pop();best=max(best,score)
 return best
def oracle(b,m):
 g=immediate(b,m);b.push(m);v=g-reply(b,m.to_square);b.pop();return v
cases=[]
def add(b,m,kind,mirror=False):
 assert b.is_valid() and m in b.legal_moves,(b.fen(),m)
 cases.append(dict(fen=b.fen(),move=m.uci(),reference=oracle(b,m),kind=kind,mirror=mirror))
def both(fen,u,kind):
 b=chess.Board(fen);m=b.parse_uci(u);add(b,m,kind)
 q=b.mirror();z=chess.Move(chess.square_mirror(m.from_square),chess.square_mirror(m.to_square),promotion=m.promotion);add(q,z,kind,True)
for l in R.open():
 x=json.loads(l)
 if x['dynpin']!=x['oracle']:both(x['fen'],x['move'],'REAL_RESIDUAL_'+str(x['game'])+'_'+str(x['ply']))
assert len(cases)==12
for fen,u,k in [
 ('k2b4/8/1p6/8/N7/8/8/R6K w - - 0 1','a4b6','NEW_OFFTARGET_DISCOVERY'),
 ('k7/2b5/8/p7/R7/8/8/R6K w - - 0 1','a4a5','TARGET_ON_RAY_DIRECT_CHECK'),
 ('k2b4/8/1p6/8/N7/8/8/7K w - - 0 1','a4b6','NO_DISCOVERY_CONTROL'),
 ('4k3/4b3/8/3pP3/8/8/7K/4R3 w - d6 0 1','e5d6','EP_NEW_PIN'),
 ('4k3/8/8/8/8/8/4r3/4K3 w - - 0 1','e1e2','KING_CAPTURE'),
 ('1r6/p2pq3/2b3k1/8/2P2pPR/P4N2/3PP3/RNB1KB2 b Q - 1 23','c6f3','PINNED_GUARD_CONTROL')]:both(fen,u,k)
(D/'cases.json').write_text(json.dumps(cases,indent=2,sort_keys=True)+'\n');(D/'cases.tsv').write_text(''.join(f"{c['fen']}|{c['move']}|{c['reference']}|PROMO_RANDOM\n" for c in cases))
print(len(cases))
