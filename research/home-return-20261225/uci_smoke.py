"""Portable stdlib UCI smoke, exact expected weight pin. No GPU or training; no official rating claims."""
import subprocess,threading,queue,time,hashlib,json,sys
from pathlib import Path
exe=Path(sys.argv[1]).resolve();net=Path(sys.argv[2]).resolve();expected=sys.argv[3].lower()
assert hashlib.sha256(net.read_bytes()).hexdigest()==expected,'WEIGHT SHA MISMATCH'
assert exe.is_file()and net.is_file()
q=queue.Queue();p=subprocess.Popen([str(exe)],cwd=exe.parent,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
def read():
 for line in p.stdout:q.put(line.rstrip())
 q.put(None)
threading.Thread(target=read,daemon=True).start();lines=[]
def send(s):p.stdin.write(s+'\n');p.stdin.flush()
def until(prefix,timeout=20):
 t=time.monotonic()+timeout
 while True:
  line=q.get(timeout=max(.01,t-time.monotonic()))
  assert line is not None,'engine terminated';lines.append(line)
  if line.startswith(prefix):return line
opts={'EvalFile':str(net),'Threads':'1','Hash':'64','EvalMode':'nnue','Ponder':'false','OwnBook':'false','Move Overhead':'30','PawnHist':'1','ContHist':'1','CaptHist':'1','BadCaptOrder':'2','IIR':'1','TTEval':'2','Razor':'1','LmrAdapt':'1','LmrHist':'1','HistPrune':'1','FutLmr':'1','Singular':'1','NodeTM':'0'}
try:
 send('uci');until('uciok')
 for k,v in opts.items():
  assert any(x.startswith('option name '+k+' type')for x in lines),'missing option '+k
  send('setoption name '+k+' value '+v)
 send('isready');until('readyok');send('position startpos');send('eval');send('isready');until('readyok')
 assert any('nnue' in x.lower() and ('eval' in x.lower() or 'score' in x.lower()) for x in lines),'NNUE eval not confirmed'
 send('go nodes 5000');move=until('bestmove ',30).split()[1]
 legal={'a2a3','a2a4','b2b3','b2b4','c2c3','c2c4','d2d3','d2d4','e2e3','e2e4','f2f3','f2f4','g2g3','g2g4','h2h3','h2h4','b1a3','b1c3','g1f3','g1h3'};assert move in legal
 send('quit');assert p.wait(timeout=10)==0
 print(json.dumps(dict(status='TECHNICAL_UCI_SMOKE_PASS',weight_sha256=expected,engine_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),legal_startpos_bestmove=move,official_rating_claim=False,champion_approved=False),indent=2))
finally:
 if p.poll() is None:p.kill();p.wait()
