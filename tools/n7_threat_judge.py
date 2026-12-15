import argparse, csv, subprocess, re,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
p=argparse.ArgumentParser();p.add_argument('--engine',type=Path,required=True);p.add_argument('--suite',type=Path,required=True);p.add_argument('--nodes',type=int,default=20000000);p.add_argument('--output',type=Path,required=True);p.add_argument('--screens',nargs='*',type=Path);p.add_argument('--workers',type=int,default=2);a=p.parse_args()
fens={int(l.split('\t',1)[0]):l.strip().split('\t',1)[1] for l in a.suite.read_text().splitlines()}
cases={79:('b1b3','b1b6'),214:('e6f5','e6d7'),220:('g3f4','g3h4')}
if a.screens:
 if len(a.screens)%2:raise ValueError('screens must come in pairs')
 cases={}
 for aa,bb in zip(a.screens[::2],a.screens[1::2]):
  left={int(r['idx']):r['move'] for r in csv.DictReader(aa.open(),delimiter='\t')}
  right={int(r['idx']):r['move'] for r in csv.DictReader(bb.open(),delimiter='\t')}
  if left.keys()!=right.keys():raise ValueError('screen IDs mismatch')
  for i in left:
   if left[i]!=right[i]:cases.setdefault(i,set()).update([left[i],right[i]])
 cases={i:sorted(ms) for i,ms in sorted(cases.items())}
def run(task):
 i,m=task; e=subprocess.Popen([str(a.engine.resolve())],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
 def send(s):e.stdin.write(s+'\n');e.stdin.flush()
 def read(end):
  v=[]
  while True:
   s=e.stdout.readline()
   if not s:raise RuntimeError('engine exited')
   v.append(s.strip())
   if s.startswith(end):return v
 try:
  send('uci');read('uciok');send('setoption name Threads value 1');send('setoption name Hash value 128');send('isready');read('readyok');send('ucinewgame');send('position fen '+fens[i]);send('go nodes '+str(a.nodes)+(' searchmoves '+m if m else ''))
  lines=read('bestmove');last=[x for x in lines if x.startswith('info depth ')][-1]; cp=re.search(r'score (cp|mate) (-?\d+)',last)
  return dict(case=i,forced=m,best=lines[-1].split()[1],kind=cp[1],score=int(cp[2]),last=last,budget=a.nodes)
 finally:
  send('quit');e.wait(timeout=10)
with a.output.open('w') as f,ThreadPoolExecutor(max_workers=a.workers) as pool:
 for row in pool.map(run,[(i,m) for i,ms in cases.items() for m in (None,*ms)]):
  line=json.dumps(row);print(line,flush=True);f.write(line+'\n');f.flush()
