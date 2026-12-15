#!/usr/bin/env python3
"""Fixed-node candidate screen on a supplied manifest. No production changes."""
import argparse, concurrent.futures, hashlib, json, pathlib, queue, re, subprocess, threading
NET_SHA='38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9'
ARMS={'base':{},'rfp100':{'RFPMargin':100},'rfp120':{'RFPMargin':120},
      'lmr_early':{'QuietLMRRelief':1},'scale80':{'EvalScalePct':80},'scale85':{'EvalScalePct':85}}
def read(path):
 with open(path) as f:return [json.loads(x) for x in f if x.strip()]
def sha(path):
 return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
class UCI:
 def __init__(self,binary,opts,net=False):
  self.p=subprocess.Popen([str(pathlib.Path(binary).resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
  self.q=queue.Queue()
  def reader():
   for l in self.p.stdout:self.q.put(l.rstrip())
   self.q.put(None)
  threading.Thread(target=reader,daemon=True).start()
  self.send('uci');r=self.until('uciok')
  adv={l.split(' type ')[0][12:] for l in r if l.startswith('option name ')}
  for n,v in opts.items():
   if n not in adv:raise ValueError('Unadvertised option '+n)
   self.send(f'setoption name {n} value {v}')
  self.send('isready');r=self.until('readyok')
  if net and not any(l.startswith('info string EvalFile loaded:') for l in r):raise ValueError('Net load not confirmed')
 def send(self,s):
  self.p.stdin.write(s+'\n');self.p.stdin.flush()
 def until(self,t):
  out=[]
  while True:
   l=self.q.get(timeout=120)
   if l is None:raise RuntimeError('Engine terminated: '+str(out[-5:]))
   out.append(l)
   if l.startswith(t):return out
 def run(self,case,budget,move=None):
  self.send('ucinewgame');self.send('isready');self.until('readyok')
  pos=case.get('position','position fen '+case['fen'])
  assert pos.startswith('position ') and '\n' not in pos
  self.send(pos);self.send(f'go nodes {budget}'+(' searchmoves '+move if move else ''))
  lines=self.until('bestmove ')
  info=next((x for x in reversed(lines) if x.startswith('info depth ')),None)
  if not info:raise RuntimeError('No completed PV')
  m=re.search(r'score (cp|mate) (-?\d+)',info)
  if not m:raise RuntimeError('No score')
  v=int(m[2]);score=v if m[1]=='cp' else (10000 if v>0 else -10000)
  return dict(move=lines[-1].split()[1],info=info,score=score,depth=int(re.search(r'\bdepth (\d+)',info)[1]),nodes=int(re.search(r'\bnodes (\d+)',info)[1]))
 def close(self):
  try:self.send('quit');self.p.wait(timeout=3)
  except Exception:self.p.kill();self.p.wait()
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--engine',required=True);p.add_argument('--net',required=True)
 p.add_argument('--manifest',required=True);p.add_argument('--output',required=True)
 p.add_argument('--budget',type=int,default=25000);p.add_argument('--workers',type=int,default=8)
 p.add_argument('--shards',type=int,default=8);p.add_argument('--arms',default=json.dumps(ARMS));p.add_argument('--limit',type=int)
 a=p.parse_args()
 if sha(a.net)!=NET_SHA:raise ValueError('Wrong network')
 cases=read(a.manifest)[:a.limit];arms=json.loads(a.arms)
 tasks=[(name,opts,cases[i::a.shards]) for i in range(a.shards) for name,opts in arms.items()]
 def work(t):
  name,opts,rows=t
  e=UCI(a.engine,{'Threads':1,'Hash':128,'Move Overhead':0,'OwnBook':'false','EvalFile':str(pathlib.Path(a.net).resolve()),'RootTrace':0,'BadCaptOrder':0,**opts},net=True)
  try:
   for c in rows:
    r=e.run(c,a.budget);yield dict(id=c.get('idx',c.get('id')),arm=name,budget=a.budget,**r)
  finally:e.close()
 # Flush rows as each worker finishes a position, not at shard completion.
 lock=threading.Lock();count=0
 with open(a.output,'x') as out, concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
  def run(t):
   nonlocal count
   for r in work(t):
    with lock:
     out.write(json.dumps(r)+'\n');out.flush();count+=1
     if count%100==0:print(count,len(cases)*len(arms),flush=True)
  list(pool.map(run,tasks))
 assert count==len(cases)*len(arms)
 print('COMPLETE',count,flush=True)
if __name__=='__main__':main()
