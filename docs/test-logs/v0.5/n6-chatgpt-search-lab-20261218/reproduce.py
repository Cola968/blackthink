"""Reproduce the N6 isolated option-comparison experiments. Requires python-chess.
Example:
  python reproduce.py --exe /path/blackthink --net /path/H512.bnn --book tools/openings/balanced_8ply_confirm.txt --candidate-option LMRDiv --control-value 225 --candidate-value 175 --pairs 160 --skip 120 --nodes 25000 --workers 8 --output lmrdiv-confirm.jsonl
The source run used the same algorithm with a local vendored python-chess module.
"""
"""Paired fixed-node UCI screening; a cap is explicitly scored as a draw."""
import argparse, concurrent.futures, json, os, random, re, subprocess, sys, time
from pathlib import Path
import chess
P=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--pairs',type=int,default=50)
ap.add_argument('--skip',type=int,default=0)
ap.add_argument('--nodes',type=int,default=5000)
ap.add_argument('--movetime',type=int,default=0)
ap.add_argument('--workers',type=int,default=8)
ap.add_argument('--seed',type=int,default=181226)
ap.add_argument('--output',default='counter-screen.jsonl')
ap.add_argument('--exe',required=True)
ap.add_argument('--net',required=True)
ap.add_argument('--book',required=True)
ap.add_argument('--candidate-option',default='CounterMove')
ap.add_argument('--candidate-value',default='1')
ap.add_argument('--control-value',default='0')
ap.add_argument('--singular',type=int,default=1)
a=ap.parse_args()
a.exe=str(Path(a.exe).resolve()); a.net=str(Path(a.net).resolve())
openings=[x.strip() for x in Path(a.book).read_text().splitlines() if x.strip() and not x.startswith('#')]
random.Random(a.seed).shuffle(openings)
class Engine:
 def __init__(self,val):
  self.p=subprocess.Popen([a.exe],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
  try:
   self.send('uci'); opts=self.until('uciok')
   for k,v in [('Threads',1),('Hash',64),('Move Overhead',0),('Singular',a.singular),(a.candidate_option,val)]:
    if not any(x.startswith('option name '+k+' type') for x in opts): raise RuntimeError('missing option '+k)
    self.send(f'setoption name {k} value {v}')
   self.send('setoption name EvalFile value '+a.net)
   self.send('isready'); reply=self.until('readyok')
   if not any('EvalFile loaded: hidden 512' in x for x in reply): raise RuntimeError('net not loaded '+str(reply))
   self.send('ucinewgame'); self.send('isready'); self.until('readyok')
  except BaseException:
   self.close(); raise
 def send(self,s): self.p.stdin.write(s+'\n'); self.p.stdin.flush()
 def until(self,prefix):
  lines=[]
  while True:
   x=self.p.stdout.readline()
   if not x: raise RuntimeError('EOF '+str(self.p.poll()))
   lines.append(x.strip())
   if x.startswith(prefix): return lines
 def play(self,b):
  self.send('position startpos moves '+' '.join(m.uci() for m in b.move_stack))
  t=time.monotonic()
  self.send('go movetime '+str(a.movetime) if a.movetime else 'go nodes '+str(a.nodes))
  lines=self.until('bestmove')
  self.ms=(time.monotonic()-t)*1000
  nodes=[int(x) for line in lines for x in re.findall(r'\bnodes (\d+)',line)]
  self.nodes=nodes[-1] if nodes else 0
  m=chess.Move.from_uci(lines[-1].split()[1])
  if m not in b.legal_moves: raise RuntimeError('illegal '+str(m)+' '+b.fen())
  return m
 def close(self):
  if self.p.poll() is None:
   try: self.send('quit'); self.p.wait(timeout=3)
   except Exception:self.p.kill();self.p.wait()
def game(i,c):
 b=chess.Board()
 for m in openings[i].split(): b.push_uci(m)
 engines={}
 ms={True:[],False:[]}; nodes={True:[],False:[]}
 try:
  engines[c]=Engine(a.candidate_value); engines[not c]=Engine(a.control_value)
  for ply in range(320):
   if b.is_game_over(claim_draw=True):break
   mover=b.turn; engine=engines[mover]; b.push(engine.play(b)); ms[mover].append(engine.ms); nodes[mover].append(engine.nodes)
  result=b.result(claim_draw=True); reason='board' if result!='*' else 'cap'
  if result=='*':result='1/2-1/2'
  score=.5 if result=='1/2-1/2' else int((result=='1-0')==c)
  return dict(pair=i,color='white' if c else 'black',score=score,result=result,reason=reason,moves=' '.join(m.uci() for m in b.move_stack),plies=len(b.move_stack),candidate_mean_ms=sum(ms[c])/max(1,len(ms[c])),control_mean_ms=sum(ms[not c])/max(1,len(ms[not c])),candidate_mean_last_info_nodes=sum(nodes[c])/max(1,len(nodes[c])),control_mean_last_info_nodes=sum(nodes[not c])/max(1,len(nodes[not c])))
 finally:
  for e in engines.values():e.close()
def pair(i):return [game(i,True),game(i,False)]
if __name__=='__main__':
 t=time.monotonic(); done=0
 with open(a.output,'w',buffering=1) as f, concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
  futures=[pool.submit(pair,i) for i in range(a.skip,a.skip+a.pairs)]
  for future in concurrent.futures.as_completed(futures):
   games=future.result()
   for g in games:f.write(json.dumps(g)+'\n')
   done+=1
   print(f'{done}/{a.pairs} pair={games[0]["pair"]} scores={[g["score"] for g in games]} {time.monotonic()-t:.1f}s',flush=True)
