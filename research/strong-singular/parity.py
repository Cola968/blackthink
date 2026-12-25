import pathlib,sys,subprocess,re,json
P=pathlib.Path(__file__).resolve().parent
R=P.parents[1];sys.path.insert(0,str(R/'compute-coordinator-20261225/BT-C-001'))
from benchmark import Engine,opts,fens,N
class Pinned(Engine):
 def __init__(self,path,profile):
  self.p=subprocess.Popen([str(path)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1);self.send('uci');ls=self.until('uciok');self.send('setoption name EvalFile value '+str(N))
  for k,v in profile.items():self.send(f'setoption name {k} value {v}')
  self.send('isready');ls=self.until('readyok');assert any('EvalFile loaded: hidden 512' in l for l in ls),ls
base=Pinned(R/'compute-coordinator-20261225/BT-C-001/base/build/blackthink',opts);cand=Pinned(P/'build/blackthink',{**opts,'StrongSingular':0});out=[]
try:
 for i in range(16):
  x,_=base.search(fens[i],60000);y,_=cand.search(fens[i],60000);assert x==y,(i,x,y);out.append({'i':i,'result':x})
finally:base.close();cand.close()
(P/'parity.json').write_text(json.dumps(out));print('OFF PARITY 16/16')
