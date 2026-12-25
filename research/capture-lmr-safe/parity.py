import pathlib, subprocess, re, sys, json
P=pathlib.Path(__file__).resolve().parent
N=pathlib.Path(sys.argv[1]).resolve()
opts={'Threads':1,'Hash':64,'PawnHist':1,'ContHist':1,'CaptHist':1,'BadCaptOrder':2,'IIR':1,'TTEval':2,'Razor':1,'LmrAdapt':1,'LmrHist':1,'HistPrune':1,'FutLmr':1,'Singular':1}
class Engine:
 def __init__(self,path,enabled):
  self.p=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1);self.send('uci');self.until('uciok');self.send('setoption name EvalFile value '+str(N))
  for k,v in opts.items():self.send(f'setoption name {k} value {v}')
  if enabled:self.send('setoption name CaptureLMRSafe value 0')
  self.send('isready');ls=self.until('readyok');assert any('EvalFile loaded: hidden 512' in l for l in ls),ls
 def send(self,s):self.p.stdin.write(s+'\n');self.p.stdin.flush()
 def until(self,prefix):
  out=[]
  while True:
   l=self.p.stdout.readline().strip()
   if not l and self.p.poll() is not None:raise RuntimeError('engine exited')
   out.append(l)
   if l.startswith(prefix):return out
 def search(self,fen):
  self.send('ucinewgame');self.send('isready');self.until('readyok');self.send('position fen '+fen);self.send('go nodes 60000');out=self.until('bestmove ')
  rows=[m.groups() for l in out if (m:=re.search(r'depth (\d+).*?score (cp|mate) (-?\d+).*?nodes (\d+).*? pv (.*)',l))]
  assert rows
  return rows,out[-1]
 def close(self):self.send('quit');assert self.p.wait(timeout=10)==0
base=Engine(P/'base/build/blackthink',False);cand=Engine(P/'build/blackthink',True);out=[]
try:
 for i,line in enumerate((P/'openings.tsv').read_text().splitlines()[:16]):
  fen=line.split('\t')[0];x=base.search(fen);y=cand.search(fen);assert x==y,(i,x,y);out.append({'i':i,'result':x})
finally:base.close();cand.close()
(P/'parity.json').write_text(json.dumps(out));print('OFF PARITY 16/16')
