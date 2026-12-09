"""Mirrored mate regressions and nonmate controls, independently validated with python-chess."""
import chess,subprocess,re
from pathlib import Path
root=Path(__file__).resolve().parent
base=chess.Board("3bk3/3p1p2/4r3/7Q/2B5/8/8/K3R3 b - - 0 1")
def transform(s,h,v):
 if h:s^=7
 if v:s^=56
 return s
def transmove(uci,h,v):
 m=chess.Move.from_uci(uci)
 return chess.Move(transform(m.from_square,h,v),transform(m.to_square,h,v))
def search(board,m,cap,flag):
 p=subprocess.Popen([str(root/'v18search/blackthink')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
 def send(line):p.stdin.write(line+'\n');p.stdin.flush()
 def wait(prefix):
  while True:
   l=p.stdout.readline()
   if not l:raise RuntimeError('engine exited')
   if l.startswith(prefix):return l.strip()
 try:
  send('uci');wait('uciok')
  send('setoption name EvalFile value '+str(root/'n3-best-verified.bnn'));wait('info string EvalFile loaded')
  send('setoption name QCheckCapture value '+str(flag))
  send('isready');wait('readyok')
  send('position fen '+board.fen()+' moves '+m.uci());send('see '+cap.uci())
  see=int(wait('info string see ').split()[-1]);assert see<0
  send('position fen '+board.fen());send('go depth 1 searchmoves '+m.uci())
  info=wait('info depth 1 ');assert wait('bestmove ')=='bestmove '+m.uci()
  return re.search(r'score (cp|mate) (-?\d+)',info).groups()
 finally:send('quit');p.wait(timeout=5)
for mate in (True,False):
 for h in (False,True):
  for v in (False,True):
   b=base.copy()
   if not mate:b.remove_piece_at(chess.D7)
   if v:b=b.mirror()
   if h:b=b.transform(chess.flip_horizontal)
   m=transmove('e6e7',h,v);cap=transmove('h5f7',h,v)
   z=b.copy();assert z.is_legal(m);z.push(m);assert z.is_legal(cap) and z.is_capture(cap)
   z.push(cap);assert z.is_checkmate()==mate
   r0=search(b,m,cap,0);r1=search(b,m,cap,1)
   assert r0[0]=='cp',(mate,h,v,r0)
   assert r1==('mate','-1') if mate else r1[0]=='cp',(mate,h,v,r1)
   print(mate,h,v,r0,r1,flush=True)
