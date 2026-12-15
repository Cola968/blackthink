import argparse, json, subprocess, re, pathlib, hashlib, collections
parser=argparse.ArgumentParser(description='Compare completed RC1 fixed-node UCI iterations against cold 100k prefix. Suite JSONL has idx, fen, baseline.H256/H512.move and .gross. Never use sealed holdout.')
for opt in ('engine','h256','h512','suite','output'): parser.add_argument('--'+opt, required=True,type=pathlib.Path)
args=parser.parse_args();exe=args.engine.resolve();rows=list(map(json.loads,args.suite.read_text().splitlines()))
pat=re.compile(r'^info depth (\d+) seldepth (\d+) score (cp|mate) (-?\d+) nodes (\d+).*? pv(?: (.*))?$')
res=[];summary=collections.Counter(); errors=[]
for net,filename in [('H256',args.h256.resolve()),('H512',args.h512.resolve())]:
 p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
 def send(line):p.stdin.write(line+'\n');p.stdin.flush()
 def read(end):
  a=[]
  while True:
   x=p.stdout.readline()
   if not x:raise RuntimeError('EOF '+str(a[-5:]))
   x=x.strip();a.append(x)
   if x.startswith(end):return a
 def run(fen,n):
  send('ucinewgame');send('position fen '+fen);send('go nodes '+str(n));out=read('bestmove'); a=[]
  for ln in out:
   if not ln.startswith('info depth '):continue
   m=pat.match(ln)
   if not m:raise RuntimeError(ln)
   a.append((int(m[1]),int(m[2]),m[3],int(m[4]),int(m[5]),m[6]))
  return a,out[-1].split()[1]
 send('uci');read('uciok');
 for name,v in [('Threads',1),('Hash',128),('Move Overhead',0),('OwnBook','false'),('EvalFile',str(filename))]:send(f'setoption name {name} value {v}')
 send('isready'); ready=read('readyok');assert not any('rejected' in x for x in ready),ready
 for row in rows:
  if not row['baseline'][net]['gross']:continue
  ix=row['idx'];ref,bm=run(row['fen'],100000);assert ref
  near=min((it for it in ref if it[0]>=5),key=lambda it:abs(it[4]-25000),default=ref[-1]); n=near[4]
  budgets=sorted(set([500,2000,10000,25000,n-1,n,n+1]))
  for b in budgets:
   if b<=0:continue
   cur,m=run(row['fen'],b);diff=cur!=ref[:len(cur)]; mismatch=not cur or not cur[-1][-1] or m!=cur[-1][-1].split()[0]; expected=(row['baseline'][net]['move'] if b==25000 else None); basebad=expected is not None and m!=expected
   summary['runs']+=1;summary['prefix_mismatch']+=diff;summary['bestmove_mismatch']+=mismatch;summary['baseline_mismatch']+=basebad;summary['depth1_budget_overrun']+=bool(cur and cur[0][4]>b);summary['baseline_checks']+=b==25000
   if diff or mismatch or basebad:errors.append((net,ix,b,diff,mismatch,basebad,cur[-1] if cur else None))
   res.append(dict(net=net,index=ix,budget=b,iterations=cur,bestmove=m,reference_iterations=ref,prefix_mismatch=diff,bestmove_mismatch=mismatch,baseline_mismatch=basebad))
 send('quit');p.wait(timeout=5)
print(json.dumps({'summary':dict(summary),'errors':errors,'engine_sha256':hashlib.sha256(exe.read_bytes()).hexdigest()},indent=2)); args.output.write_text(json.dumps(res))
raise SystemExit(1 if errors else 0)
