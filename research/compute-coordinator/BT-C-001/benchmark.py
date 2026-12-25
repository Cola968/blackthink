"""One worker, parity gate then fixed-work interleaved timed speed screen with A/A control. No strength claim."""
import pathlib,subprocess,re,json,os,time,hashlib,random,statistics,math
P=pathlib.Path(__file__).resolve().parent
R=P.parents[1];N=R/'gen17-recovery/gen13-c0.bnn'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert sha(N)=='134fc41cd6585f69e22526b54495b3f47343e2b4539fcc48efaaaae1072d2f96'
F=R/'gen17-night/static-tech-fresh-20261225/fens.json'
fens=sorted(json.loads(F.read_text()),key=lambda r:r['key'])
assert len(fens)>=100
fens=[r['fen'] for r in fens[:100]]
opts={'Threads':1,'Hash':64,'PawnHist':1,'ContHist':1,'CaptHist':1,'BadCaptOrder':2,'IIR':1,'TTEval':2,'Razor':1,'LmrAdapt':1,'LmrHist':1,'HistPrune':1,'FutLmr':1,'Singular':1}
class Engine:
 def __init__(self,arm,profile):
  self.p=subprocess.Popen([str(P/arm/'build/blackthink')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
  self.send('uci');self.until('uciok')
  self.send('setoption name EvalFile value '+str(N))
  for k,v in profile.items():self.send(f'setoption name {k} value {v}')
  self.send('isready');ls=self.until('readyok');assert any('EvalFile loaded: hidden 512' in l for l in ls),ls
 def send(self,s): self.p.stdin.write(s+'\n');self.p.stdin.flush()
 def until(self,prefix):
  out=[]
  while True:
   l=self.p.stdout.readline().strip()
   if not l and self.p.poll() is not None:raise RuntimeError('engine exited')
   out.append(l)
   if l.startswith(prefix):return out
 def search(self,fen,nodes):
  self.send('ucinewgame');self.send('isready');self.until('readyok')
  self.send('position fen '+fen);start=time.perf_counter_ns();self.send(f'go nodes {nodes}')
  out=self.until('bestmove ');elapsed=time.perf_counter_ns()-start
  rows=[]
  for line in out:
   m=re.search(r'depth (\d+).*?score (cp|mate) (-?\d+).*?nodes (\d+).*? pv (.*)',line)
   if m:rows.append(m.groups())
  assert rows and out[-1].startswith('bestmove ')
  return [rows,out[-1]],elapsed
 def close(self):self.send('quit');self.p.wait(timeout=10)
def pair(profile,indices,nodes,phase):
 a=Engine('base',profile);b=Engine('candidate',profile)
 try:
  with (P/'parity.jsonl').open('a') as f:
   for i in indices:
    x,_=a.search(fens[i],nodes);y,_=b.search(fens[i],nodes)
    assert x==y,(i,phase,x,y)
    f.write(json.dumps({'phase':phase,'i':i,'result':x})+'\n');f.flush()
    if i%10==0:print('PARITY',phase,i,flush=True)
 finally:a.close();b.close()
def summary(vals):
 rng=random.Random(274)
 means=[statistics.mean(rng.choices(vals,k=len(vals))) for _ in range(10000)]
 z=sorted(means)
 return {'pairs':len(vals),'geomean_pct':100*math.expm1(statistics.mean(vals)),'ci95_pct':[100*math.expm1(z[250]),100*math.expm1(z[9749])]}
if __name__=='__main__':
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 assert not (P/'parity.jsonl').exists()
 pair(opts,range(100),200000,'MAX-A2-cont2')
 pair({**opts,'ContHist4':1},range(24),100000,'cont4')
 pair({**opts,'ContHist':0},range(24),100000,'contoff')
 print('PARITY ALL 148 PASS',flush=True)
 a=Engine('base',opts);b=Engine('candidate',opts)
 ab=[];aa=[]
 try:
  with (P/'timing.jsonl').open('w') as f:
   # fixed 400k nodes on 24 predetermined FENs, A/A plus A/B counterbalanced; no simultaneous engines searching
   for i in range(24):
    seq=[a,b,a,a] if i%2==0 else [a,a,b,a]
    times=[];res=[]
    for e in seq:
     r,t=e.search(fens[i],400000);times.append(t);res.append(r)
    assert all(r==res[0] for r in res)
    first,second,third,fourth=times
    if i%2==0:ab.append(math.log(first/second));aa.append(math.log(third/fourth))
    else:aa.append(math.log(first/second));ab.append(math.log(fourth/third))
    f.write(json.dumps({'i':i,'times_ns':times,'sequence':'ABAA' if i%2==0 else 'AABA','ab_log':ab[-1],'aa_log':aa[-1]})+'\n');f.flush();print('TIMING',i,flush=True)
 finally:a.close();b.close()
 report={'job_id':'BT-C-001','base_commit':'39f631be163c849088ffe4aa9b77fdf59b7fd0fe','net_sha256':sha(N),'fen_sha256':sha(F),'base_binary_sha256':sha(P/'base/build/blackthink'),'candidate_binary_sha256':sha(P/'candidate/build/blackthink'),'opts':opts,'patch_sha256':sha(P/'feature.patch'),'parity_count':148,'parity_sha256':sha(P/'parity.jsonl'),'timing_sha256':sha(P/'timing.jsonl'),'candidate_ab':summary(ab),'control_aa':summary(aa),'elo_claim':False,'notes':'CPU affinity one logical; shared host effective quota unknown; warm local searches alternate; no independently verified physical isolation from other tenants.'}
 (P/'REPORT.json').write_text(json.dumps(report,indent=2,sort_keys=True));print('REPORT',json.dumps(report),flush=True)
