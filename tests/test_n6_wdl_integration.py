"""Integration: legal forced moves from >3 pieces into independently scored table positions."""
import json, random, sys, re, subprocess, threading, queue, time
from pathlib import Path
import chess, chess.syzygy
assert len(sys.argv) in (3,4), "usage: test_n6_wdl_integration.py engine tabledir [net]"
engine=Path(sys.argv[1]).resolve(); tables=Path(sys.argv[2]).resolve()
opts={'Threads':1,'Hash':64,'Move Overhead':0,'TM07':0,'NodeTM':0,
      'HistGravity':1,'Futility':1,'SEEPrune':1,'ThreatOrdering':1,'ThreatLMR':1}
if len(sys.argv)==4: opts['EvalFile']=str(Path(sys.argv[3]).resolve())
class UCI:
 def __init__(self, path, opts):
  self.p=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1)
  self.q=queue.Queue()
  def reader():
   for l in self.p.stdout:self.q.put(l.strip())
   self.q.put(None)
  threading.Thread(target=reader,daemon=True).start()
  self.send('uci'); self.until('uciok',15)
  for k,v in opts.items():self.send(f'setoption name {k} value {v}')
  self.send('isready');lines=self.until('readyok',30)
  if 'EvalFile' in opts: assert any('evalfile loaded' in l.lower() for l in lines),lines
 def send(self,s):self.p.stdin.write(s+'\n');self.p.stdin.flush()
 def until(self,t,timeout):
  end=time.monotonic()+timeout;out=[]
  while True:
   x=self.q.get(timeout=max(0,end-time.monotonic()))
   if x is None:raise EOFError(t)
   out.append(x)
   if x.startswith(t):return out
 def close(self):
  try:self.send('quit');self.p.wait(5)
  except Exception:self.p.kill();self.p.wait()
rng=random.Random(222177)
rows=[];counts={-1:0,0:0,1:0}
with chess.syzygy.open_tablebase(str(tables)) as tb:
 for _ in range(50000):
  mat=rng.choice(['KQkr','KQkp','KPkq','Kkqp','KQkpp','KPPkr','KRPkq','KNPkr'])
  b=chess.Board.empty()
  for sq,sym in zip(rng.sample(range(64),len(mat)),mat):
   b.set_piece_at(sq,chess.Piece.from_symbol(sym))
  b.turn=rng.choice([True,False])
  if not b.is_valid() or b.is_game_over(): continue
  for m in list(b.legal_moves):
   if not b.is_capture(m):continue
   child=b.copy();child.push(m)
   if child.is_game_over():continue
   if len(child.piece_map())>4:continue
   try: wdl=tb.probe_wdl(child)
   except KeyError:continue
   val=-1 if wdl==2 else 1 if wdl==-2 else 0
   if counts[val]>=20: continue
   counts[val]+=1
   rows.append((b.fen(),m.uci(),val))
  if min(counts.values())==20:break
assert min(counts.values())==20,counts
rx=re.compile(r'\bscore (cp|mate) (-?\d+)')
def run(e,fen,m,depth):
 e.send('ucinewgame');e.send('position fen '+fen);e.send(f'go depth {depth} searchmoves {m}')
 lines=e.until('bestmove',30)
 infos=[x for x in lines if x.startswith('info depth ') and rx.search(x)]
 match=rx.search(infos[-1]);return lines[-1].split()[1],match[1],int(match[2])
def setpath(e,path):
 e.send('setoption name SyzygyPath value '+path);e.send('isready');lines=e.until('readyok',30)
 return [l for l in lines if 'Syzygy WDL loaded' in l]
e=UCI(engine,opts)
bad=[];n=0
try:
 print('loaded',setpath(e,str(tables)),flush=True)
 for fen,m,v in rows:
  for d in (1,3):
   move,kind,score=run(e,fen,m,d);n+=1
   # Known nonterminal tablebase leaf: no false mate, exact WDL outcome class.
   if move!=m or kind!='cp' or score!=v*20000:bad.append((fen,m,v,d,move,kind,score))
 print(json.dumps({'total':n,'by_outcome':counts,'errors':len(bad),'examples':bad[:8]}),flush=True)
 print('missing',setpath(e,str(tables/'__missing_directory__')),flush=True)
 print('disabled',setpath(e,'<empty>'),flush=True)
finally:e.close()
assert not bad
