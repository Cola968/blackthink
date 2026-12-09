"""Regression: SEE ignores the pinned rook, but Qxf7# is legal."""
import subprocess,sys,re
from pathlib import Path
import chess
root=Path(__file__).resolve().parent
fen="3bk3/3p1p2/4r3/7Q/2B5/8/8/K3R3 b - - 0 1"
b=chess.Board(fen)
b.push_uci('e6e7'); m=chess.Move.from_uci('h5f7')
assert b.is_legal(m) and b.is_capture(m)
b.push(m);assert b.is_checkmate()
def check(binary,flag,network):
 p=subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
 def send(line):p.stdin.write(line+'\n');p.stdin.flush()
 def wait(prefix):
  while True:
   l=p.stdout.readline()
   if not l:raise RuntimeError('engine exited')
   if l.startswith(prefix):return l.strip()
 try:
  send('uci');wait('uciok')
  if network:
   send('setoption name EvalFile value '+str(network));wait('info string EvalFile loaded')
  send('setoption name QCheckCapture value '+str(flag))
  send('isready');wait('readyok')
  send('position fen '+fen+' moves e6e7');send('see h5f7')
  see=int(wait('info string see ').split()[-1]);assert see<0
  send('position fen '+fen);send('go depth 1 searchmoves e6e7')
  info=wait('info depth 1 ');best=wait('bestmove ')
  assert best=='bestmove e6e7'
  score=re.search(r'score (cp|mate) (-?\d+)',info).groups()
  return see,score,info
 finally:send('quit');p.wait(timeout=5)
for network in [None,root/'n3-best-verified.bnn']:
 if network and not network.exists():raise FileNotFoundError(network)
 results=[check(root/'v18search/blackthink',flag,network) for flag in (0,1)]
 print('N3' if network else 'classical',results,flush=True)
 assert results[0][1][0]=='cp',results
 assert results[1][1]==('mate','-1'),results
