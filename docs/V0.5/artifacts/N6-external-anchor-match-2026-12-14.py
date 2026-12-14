import sys, subprocess, threading, queue,time,json,math,random,os,traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import chess
here=Path(os.environ.get('BT_BENCH_ROOT', str(Path(__file__).resolve().parent))).resolve()
net=Path(os.environ.get('BT_EVALFILE', str(here.parent/'upload/h512-scratch-25m.bnn'))).resolve()
class UCI:
 def __init__(self,exe,opts,require_net=False):
  self.p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1,cwd=exe.parent);self.q=queue.Queue();threading.Thread(target=self.read,daemon=True).start();self.send('uci');lines=self.until('uciok',10);self.name=next((x[8:] for x in lines if x.startswith('id name ')),'?'); names={x.split(' type ')[0][12:] for x in lines if x.startswith('option name ')}
  for k,v in opts.items():
   if k in names:self.send(f'setoption name {k} value {v}')
   elif k not in ('Ponder','OwnBook','Move Overhead','SyzygyPath'):raise RuntimeError('missing option '+k+' in '+self.name)
  self.send('isready');lines=self.until('readyok',10)
  if require_net and not any('evalfile loaded' in x.lower() for x in lines):raise RuntimeError('network not confirmed: '+repr(lines))
  self.send('ucinewgame');self.send('isready');self.until('readyok',10)
 def read(self):
  for l in self.p.stdout:self.q.put(l.strip())
  self.q.put(None)
 def send(self,s):self.p.stdin.write(s+'\n');self.p.stdin.flush()
 def until(self,t,timeout):
  end=time.monotonic()+timeout;lines=[]
  while True:
   x=self.q.get(timeout=max(0,end-time.monotonic()));
   if x is None:raise EOFError(t)
   lines.append(x)
   if x.startswith(t):return lines
 def close(self):
  try:self.send('quit');self.p.wait(1)
  except Exception:self.p.kill();self.p.wait()
openingstrings=[
'e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6',
'd2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5 f8e7',
'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6',
'c2c4 e7e5 b1c3 g8f6 g2g3 d7d5 c4d5 f6d5',
'e2e4 e7e6 d2d4 d7d5 b1c3 g8f6 c1g5 f8e7',
'd2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6',
'e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5',
'd2d4 d7d5 c2c4 c7c6 g1f3 g8f6 b1c3 d5c4',
'g1f3 d7d5 g2g3 g8f6 f1g2 g7g6 e1g1 f8g7',
'e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8c5',
'd2d4 g8f6 c2c4 e7e6 b1c3 f8b4 e2e3 e8g8',
'e2e4 d7d5 e4d5 d8d5 b1c3 d5a5 d2d4 g8f6']
common={'Threads':1,'Hash':64,'Ponder':'false','OwnBook':'false','Move Overhead':20}
bt_opts={**common,'EvalFile':str(net),'HistGravity':1,'Futility':1,'SEEPrune':1,'TM07':1,'ThreatOrdering':1,'ThreatLMR':1,'NodeTM':0}
engines={'BT':(here/'blackthink_ref_exact',bt_opts),'Weiss 1.0':(here/'anchors/weiss10/src/weiss',common),'Weiss 1.3':(here/'anchors/weiss13/src/weiss',common),'Laser 1.3':(here/'anchors/laser13/laser',common),'Stockfish 11':(here/'sf11/src/stockfish',common),'Stash 27.0':(here/'anchors/stash27/src/stash',common)}
def game(t):
 opp,i,flip,base,inc=t;board=chess.Board();moves=openingstrings[i].split();orig=list(moves)
 for m in moves:board.push_uci(m)
 players=[opp,'BT'] if flip else ['BT',opp];es=[];clocks=[float(base),float(base)];elapsed=[];result=None;reason=None;error=None
 try:
  for nm in players:
   path,opts=engines[nm];es.append(UCI(path,opts,nm=='BT'))
  while len(moves)<360:
   out=board.outcome(claim_draw=True)
   if out:result=out.result();reason=out.termination.name;break
   side=0 if board.turn else 1;e=es[side];e.send('position startpos moves '+' '.join(moves));start=time.monotonic();e.send(f'go wtime {max(1,int(clocks[0]*1000))} btime {max(1,int(clocks[1]*1000))} winc {int(inc*1000)} binc {int(inc*1000)}')
   try:x=e.until('bestmove',clocks[side]+0.3)[-1]
   except queue.Empty:result='0-1' if side==0 else '1-0';reason='timeout';break
   except EOFError:result='0-1' if side==0 else '1-0';reason='crash';break
   dt=time.monotonic()-start;clocks[side]-=dt;elapsed.append((side,round(dt*1000,3),round(clocks[side]*1000,3)))
   if clocks[side]<=0:result='0-1' if side==0 else '1-0';reason='time';break
   m=x.split()[1]
   try:board.push_uci(m)
   except ValueError:result='0-1' if side==0 else '1-0';reason='illegal';error=m;break
   moves.append(m);clocks[side]+=inc
  if result is None:result='*';reason='ply_cap_unscored'
 except Exception as e:result='*';reason='setup_or_harness_error';error=str(e)
 finally:
  for e in es:e.close()
 bt_score=None if result=='*' else 0.5 if result=='1/2-1/2' else int((result=='1-0') != flip)
 r={'opponent':opp,'opening':i,'candidate_color':'black' if flip else 'white','time':f'{base}+{inc}','result':result,'score':bt_score,'reason':reason,'remaining_ms':[round(c*1000,2)for c in clocks],'plies':len(moves),'moves':moves,'elapsed':elapsed,'error':error};print(json.dumps(r),flush=True);return r
if __name__=='__main__':
 base=float(sys.argv[1]);inc=float(sys.argv[2]);opps=sys.argv[3:] or ['Weiss 1.3','Laser 1.3','Stockfish 11'];tasks=[(o,i,f,base,inc)for i in range(6)for o in opps if o not in ('Stockfish 11','Weiss 1.0','Stash 27.0') or i<4 for f in (False,True)];random.Random(20261214).shuffle(tasks)
 with ThreadPoolExecutor(max_workers=int(os.environ.get('BT_BENCH_WORKERS','7')))as pool:list(pool.map(game,tasks))
