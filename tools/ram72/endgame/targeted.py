"""Separate G3-E04 synthetic endgame-start selfplay, QUARANTINE ONLY.
No external labels, no protected starts, no general-controller changes.
"""
import argparse, collections, hashlib, json, os, random, re, time
from pathlib import Path
import chess, chess.engine, numpy as np
from verify_night_selfplay import sha, require, orbit
from produce_night_selfplay import telemetry, digest_hit

CLASSES=(('KBN-K','BN',''),('KBB-K','BB',''),('KQ-KR','Q','R'),('KPK','P',''),('KRP-KR','RP','R'),('KBP-KNP','BP','NP'),('KRP-KBP','RP','BP'),('KPPP-KPP','PPP','PP'))
PIECES={chess.piece_symbol(i).upper():i for i in range(1,7)}
OWNER='Sentinel_eac56af3d5208191b770d1288d8c9866'
GATE='8f925895d47405254d1747b5b78974139d571a4e4f41e17ecb472f90d6efa273'

def start(seed, class_index):
 rng=random.Random(seed); name,w,b=CLASSES[class_index]
 for _ in range(1000):
  board=chess.Board(None); board.turn=bool(rng.randrange(2)); board.fullmove_number=1
  # Random board positions are synthetic, NOT asserted to have a prior legal game history.
  squares=rng.sample(list(chess.SQUARES),2+len(w)+len(b)); wk,bk=squares[:2]
  board.set_piece_at(wk,chess.Piece(chess.KING,True));board.set_piece_at(bk,chess.Piece(chess.KING,False))
  for sq,sym,col in zip(squares[2:],w+b,[True]*len(w)+[False]*len(b)):board.set_piece_at(sq,chess.Piece(PIECES[sym],col))
  if not board.is_valid() or board.is_check() or board.is_game_over(claim_draw=False):continue
  if name=='KBB-K':
   bs=list(board.pieces(chess.BISHOP,True));
   if (bool(chess.BB_SQUARES[bs[0]]&chess.BB_LIGHT_SQUARES)==bool(chess.BB_SQUARES[bs[1]]&chess.BB_LIGHT_SQUARES)):continue
  # Avoid immediately hanging attacking material, trivial promotions next move, and captures in the opening of the probe.
  if any(board.is_capture(m) or m.promotion for m in board.legal_moves):continue
  if rng.randrange(2): board=board.mirror()
  return name,board
 raise RuntimeError('failed composition generator')

def gate_read(p):
 require(sha(p)==GATE,'unexpected frozen quarantine gate'); c=json.loads(p.read_text());require(c['quarantine_only'] and not c['p0_pass'] and c['own_only'],'bad gate')
 def checked(k):
  f=(p.parent/c[k]['path']).resolve();require(f.is_relative_to(p.parent) and sha(f)==c[k]['sha256'],'artifact mismatch '+k);return f
 exe,net,dig=[checked(k) for k in ('engine','network','known_all_digests')];checked('p0_receipt');checked('known_exact_exclusion');checked('known_abc_digests')
 return exe,net,np.memmap(dig,dtype='<u8',mode='r')

def play(eng,board,budget,gid,deadline):
 b=board.copy(); moves=[]; nodes=0
 for _ in range(300):
  if b.is_game_over(claim_draw=False): break
  if time.monotonic()>=deadline: return moves,nodes,'deadline',None
  r=eng.play(b,chess.engine.Limit(nodes=budget),game=gid,info=chess.engine.INFO_ALL)
  m=r.move;require(m is not None and m in b.legal_moves,'illegal move')
  n,cp,depth,aligned=telemetry(r.info,m,budget);nodes+=n
  moves.append(dict(uci=m.uci(),nodes=n,cp=cp,depth=depth,aligned=aligned));b.push(m)
 o=b.outcome(claim_draw=False)
 return moves,nodes,'terminal' if o else 'unresolved',o.result() if o else None

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--out',required=True);p.add_argument('--budget',type=int,choices=[10000,20000],required=True);p.add_argument('--seconds',type=int,required=True);p.add_argument('--seed-base',type=int,required=True);p.add_argument('--gid-base',type=int,required=True);a=p.parse_args()
 require(30<=a.seconds<=600 and 3900000000<=a.gid_base<=3999990000,'bounded isolated shard'); root=Path(a.root).resolve();out=Path(a.out);out.mkdir(exist_ok=False)
 exe,net,dig=gate_read(root/'quarantine-gate.json')
 t=time.monotonic(); deadline=t+a.seconds; totals=collections.Counter(); counts=collections.Counter(); seen=set()
 with (out/'games.jsonl').open('x') as f, chess.engine.SimpleEngine.popen_uci([str(exe)],timeout=20) as eng:
  eng.configure({'EvalFile':str(net),'Threads':1,'Hash':64})
  for i in range(10000):
   if time.monotonic()>=deadline:break
   seed=a.seed_base+i;gid=a.gid_base+i;name,b=start(seed,i%len(CLASSES));key=orbit(b);totals['proposals']+=1
   if key in seen or digest_hit(b,dig):totals['start_rejected']+=1;continue
   seen.add(key);m,n,reason,result=play(eng,b,a.budget,gid,deadline);totals['nodes']+=n;totals[reason]+=1;counts[name]+=1
   row=dict(owner=OWNER,origin='OWN_COMPOSED_FEN_NO_PRIOR_HISTORY',class_name=name,seed=seed,gid=gid,budget=a.budget,start=b.fen(),moves=m,nodes=n,reason=reason,result=result)
   f.write(json.dumps(row,separators=(',',':'))+'\n');f.flush();os.fsync(f.fileno())
 receipt=dict(status='QUARANTINE_ONLY',owner=OWNER,gate_sha=GATE,budget=a.budget,producer_sha=sha(__file__),totals=dict(totals),classes=dict(counts),seconds=time.monotonic()-t,ledger_sha=sha(out/'games.jsonl'))
 (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n');print(json.dumps(receipt),flush=True)
if __name__=='__main__':main()
