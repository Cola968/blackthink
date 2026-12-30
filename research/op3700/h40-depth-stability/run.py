import collections,hashlib,json,multiprocessing as mp,os,pathlib,re,selectors,signal,subprocess,time,statistics,shutil
import chess,numpy as np
from verify_night_selfplay import orbit,sha
N=pathlib.Path('blackthink-audit/ram72/night').resolve();D=N/'g4-h40-depth-stability-20261230';F=D/'freeze';R=D/'run';H=N/'handover-g3';BASE=H/'build/blackthink-ram72';NET=H/'g3-e04.bnn'
ESHA='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa';NSHA='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
MF='762ef80ba06ec51e485c6e6f4cab7942b267a8c09c16ad525cae4a6f63c18879';FR='201635fd43ea49facbc14948af48d89a5f9018b8233b4a8a36c2ca81325381ec'
GID_SHA='64ecac2035e9db8cd77073bcd2427eece53e7a348ab0a96b82611bae74ac32d0';PATH_SHA='5a3cba5547b8e4f6b1b1960a17b39c49a5ade28e580492f741e905350b314451'
BUDGETS=(2500,5000,10000,20000,40000,200000);CAP=40000000;BOOT=202612309950;REPS=10000
def emit(f,x):f.write(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n');f.flush()
def ck(v,m):
 if not v:raise RuntimeError(m)
def protect(keys,b):
 k=orbit(b).hex()
 if k not in keys[0]:keys[0].add(k);keys[1].write(k+'\n');keys[1].flush()
class Engine:
 def __init__(self,raw,end,keys):
  self.raw=raw;self.end=end;self.keys=keys;self.n=0;self.buf=b'';self.pending=[]
  self.p=subprocess.Popen([str(BASE)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ)
  try:
   self.send('uci');ls=self.until('uciok')
   ck('option name Hash type spin default 16 min 1 max 65536'in ls and 'option name Threads type spin default 1 min 1 max 64'in ls,'native defaults')
   for x in ('Threads value 1','EvalFile value '+str(NET),'EvalMode value nnue','OwnBook value false'):self.send('setoption name '+x)
   self.send('isready');ls=self.until('readyok');ck('info string EvalFile loaded: hidden 768'in ls,'H768 load')
  except BaseException:self.close();raise
 def send(self,s):
  self.raw.write('>> '+s+'\n');self.raw.flush();x=(s+'\n').encode();ck(os.write(self.p.stdin.fileno(),x)==len(x),'write')
 def until(self,prefix):
  out=[];deadline=min(self.end,time.monotonic()+20)
  while True:
   while self.pending:
    l=self.pending.pop(0);out.append(l)
    if l.startswith(prefix):return out
   r=deadline-time.monotonic()
   if r<=0 or not self.sel.select(r):raise RuntimeError('deadline')
   x=os.read(self.p.stdout.fileno(),65536);ck(bool(x),'native EOF')
   self.buf+=x;parts=self.buf.split(b'\n');self.buf=parts.pop()
   for y in parts:
    l=y.rstrip(b'\r').decode('utf8');self.raw.write(l+'\n');self.raw.flush();self.pending.append(l)
 def query(self,b,h,budget,static):
  self.send('ucinewgame');self.send('setoption name Clear Hash');self.send('position startpos moves '+' '.join(h));self.send('d');self.send('eval');self.send('isready');ls=self.until('readyok')
  fen=[x.removeprefix('info string fen ')for x in ls if x.startswith('info string fen ')];st=[re.fullmatch(r'info string eval (-?\d+) \(side to move, NNUE\)',x)for x in ls];st=[x for x in st if x]
  ck(len(fen)==1 and fen[0]in(b.fen(),b.fen(en_passant='fen'))and len(st)==1 and int(st[0].group(1))==static,'frozen FEN/static parity')
  start=time.monotonic();self.send('go nodes '+str(budget));ls=self.until('bestmove ');wall=time.monotonic()-start
  tele=[x for x in ls if x.startswith('info string ram72 nodes ')];ck(len(tele)==1,'native telemetry')
  f=dict(zip(tele[0].split()[3::2],tele[0].split()[4::2]));n=int(f['nodes']);self.n+=n
  mv=b.parse_uci(ls[-1].split()[1]);ck(f['hidden']=='768' and f['played']==mv.uci(),'native legal move')
  complete=[];pv_count=0;protect(self.keys,b);q=b.copy();q.push(mv);protect(self.keys,q)
  for l in ls:
   if not l.startswith('info depth ')or ' pv 'not in l:continue
   z=l.split();q=b.copy();pv=z[z.index('pv')+1:]
   for u in pv:q.push(q.parse_uci(u));protect(self.keys,q)
   pv_count+=1
   if 'seldepth'in z:complete.append(dict(depth=int(z[2]),kind=z[z.index('score')+1],score=int(z[z.index('score')+2]),nodes=int(z[z.index('nodes')+1]),pv=pv))
  d1=[z['nodes']for z in complete if z['depth']==1];ck(len(d1)==1 and 0<d1[0]<=budget and d1[0]<=n<=budget+1 and (d1[0]<budget or n==budget),('native bound',n,d1,budget))
  z=complete[-1];ck(z['depth']==int(f['depth']) and z['kind']in('cp','mate')and (z['kind']!='cp'or z['score']==int(f['score'])),'completed score/depth')
  aligned=f['completed']==f['played'] and z['pv'][0]==mv.uci()
  return dict(nodes=n,budget=budget,depth=z['depth'],kind=z['kind'],score=z['score'],reported_score=int(f['score']),completed=f['completed'],played=mv.uci(),aligned=aligned,pv_count=pv_count,d1=d1[0],exact=n==budget,valid_budget=n>=budget,static_cp=static,wall_seconds=wall,complete=complete)
 def close(self):
  try:
   if self.p.poll()is None:
    try:self.send('quit');self.p.wait(timeout=.5)
    except Exception:self.p.kill();self.p.wait(timeout=2)
  finally:self.sel.close();self.p.stdin.close();self.p.stdout.close()
def resources():
 ck(shutil.disk_usage(D).free>=3050000000,'disk floor')
 mem=int(next(l.split()[1]for l in open('/proc/meminfo')if l.startswith('MemAvailable:')))*1024;ck(mem>=2*1024**3,'memory reserve')
def worker(cpu,slot,end,rows):
 os.sched_setaffinity(0,{cpu});ck(os.sched_getaffinity(0)=={cpu},'affinity')
 def stop(*x):raise KeyboardInterrupt('worker stop')
 signal.signal(signal.SIGTERM,stop)
 with(R/f'worker-{cpu}.raw').open('x')as raw,(R/f'worker-{cpu}.jsonl').open('x')as ledger,(R/f'worker-{cpu}.hex').open('x')as k:
  keys=set(),k;e=Engine(raw,end,keys)
  try:
   for i,x in enumerate(rows):
    if i%2!=slot:continue
    resources();b=chess.Board()
    for u in x['history']:b.push(b.parse_uci(u))
    ck(b.fen()==x['fen']and orbit(b).hex()==x['key'],'frozen root')
    order=BUDGETS[(i//2)%6:]+BUDGETS[:(i//2)%6]
    for budget in order:
     raw.write(f'@@ query {i} {x["gid"]} {budget}\n');raw.flush()
     q=e.query(b,x['history'],budget,x['static_cp']);emit(ledger,dict(event='query',index=i,gid=x['gid'],id=x['id'],**q))
     if budget==40000:
      ck(q['exact']and q['aligned']and q['kind']=='cp'and (q['score'],q['depth'],q['played'],q['pv_count'])==(x['new_cp'],x['h40_depth'],x['h40_bestmove'],x['h40_pv_count']),('H40 40k parity mismatch',i,q['score'],x['new_cp'],q['depth'],x['h40_depth'],q['played'],x['h40_bestmove']))
    print(cpu,i,e.n,flush=True)
   emit(ledger,dict(event='terminal',cpu=cpu,nodes=e.n))
  finally:e.close()
def bootstrap(vals,groups):
 vals=np.asarray(vals,dtype=float);strata=sorted(set(groups));rng=np.random.default_rng(BOOT)
 cells=[vals[np.array([g==s for g in groups]) & np.isfinite(vals)]for s in strata]
 if any(len(x)==0 for x in cells):return dict(n=int(np.isfinite(vals).sum()),stratum_n=[len(x)for x in cells],mean=None,ci95=None)
 means=np.zeros(REPS)
 for x in cells:means+=x[rng.integers(0,len(x),size=(REPS,len(x)))].mean(axis=1)/len(cells)
 return dict(n=int(np.isfinite(vals).sum()),stratum_n=[len(x)for x in cells],mean=float(np.mean([x.mean()for x in cells])),ci95=[float(v)for v in np.quantile(means,[.025,.975])])
def metrics(rows,res):
 groups=[f'{r["role"]}|{r["budget"]}'for r in rows];ref=[res[i][200000]for i in range(len(rows))]
 def usable(q):return q['aligned']and q['valid_budget']and q['kind']=='cp'
 def sign(q):return (q['score']>0)-(q['score']<0)
 def err(q,r):return q['score']-r['score']if usable(q)and usable(r)else float('nan')
 rr={};common=[]
 for i in range(len(rows)):
  if all(usable(res[i][b])for b in BUDGETS):common.append(i)
 for b in BUDGETS:
  q=[res[i][b]for i in range(len(rows))];e=[err(x,y)for x,y in zip(q,ref)];ma=[abs(x)for x in e]
  ss=[int(sign(x)==sign(y))if x['aligned']and y['aligned']and x['valid_budget']and y['valid_budget']else float('nan') for x,y in zip(q,ref)]
  mv=[int(x['played']==y['played'])if x['aligned']and y['aligned']and x['valid_budget']and y['valid_budget']else float('nan') for x,y in zip(q,ref)]
  rr[str(b)]=dict(mae=bootstrap(ma,groups),bias=bootstrap(e,groups),sign_agreement=bootstrap(ss,groups),bestmove_agreement=bootstrap(mv,groups),all_128_played_agreement=sum(x['played']==y['played']for x,y in zip(q,ref)),aligned=sum(x['aligned']for x in q),mate=sum(x['kind']=='mate'for x in q),short=sum(not x['valid_budget']for x in q),exact_nodes=sum(x['exact']for x in q),native_nodes=sum(x['nodes']for x in q),wall_seconds=sum(x['wall_seconds']for x in q),median_query_seconds=statistics.median(x['wall_seconds']for x in q),mean_depth=statistics.mean(x['depth']for x in q),common_complete_mae=None if not common else statistics.mean(ma[i]for i in common))
 olde=[r['old_cp']-q['score']if usable(q)else float('nan')for r,q in zip(rows,ref)];newe=[r['new_cp']-q['score']if usable(q)else float('nan')for r,q in zip(rows,ref)];state=[r['static_cp']-q['score']if usable(q)else float('nan')for r,q in zip(rows,ref)]
 gain=[abs(x)-abs(y)for x,y in zip(olde,newe)]
 freshgain=[abs(err(res[i][r['budget']],ref[i]))-abs(err(res[i][40000],ref[i])) for i,r in enumerate(rows)]
 old_vs_fresh=[rows[i]['old_cp']-res[i][r['budget']]['score']if usable(res[i][r['budget']])else float('nan')for i,r in enumerate(rows)]
 strata={}
 for g in sorted(set(groups)):
  ix=[i for i,x in enumerate(groups)if x==g];finite=[i for i in ix if np.isfinite(gain[i])];strata[g]=dict(n=len(ix),numeric_n=len(finite),old_mae=None if not finite else statistics.mean(abs(olde[i])for i in finite),h40_mae=None if not finite else statistics.mean(abs(newe[i])for i in finite),old_to_h40_gain=None if not finite else statistics.mean(gain[i]for i in finite),fresh_mae={str(b):None if not any(usable(res[i][b])and usable(ref[i])for i in ix)else statistics.mean(abs(err(res[i][b],ref[i]))for i in ix if usable(res[i][b])and usable(ref[i]))for b in BUDGETS})
 return dict(per_budget=rr,common_aligned_cp_exact_all_six=len(common),old_stored_mae=bootstrap([abs(v)for v in olde],groups),h40_stored_mae=bootstrap([abs(v)for v in newe],groups),static_mae=bootstrap([abs(v)for v in state],groups),old_stored_bias=bootstrap(olde,groups),h40_stored_bias=bootstrap(newe,groups),primary_old_minus_h40_abs_error=bootstrap(gain,groups),paired_fresh_same_ori_budget_minus40k_abs_error=bootstrap(freshgain,groups),old_vs_fresh_origin_budget_abs_delta=bootstrap([abs(v)for v in old_vs_fresh],groups),old_vs_fresh_origin_budget_exact_cp=sum(np.isfinite(x)and x==0 for x in old_vs_fresh),strata=strata,reference_aligned_cp_exact=sum(usable(x)for x in ref),bootstrap_reps=REPS,bootstrap_seed=BOOT)
def main():
 ck(os.sched_getaffinity(0)=={4,5} and not R.exists(),'affinity/fresh')
 ck(sha(BASE)==ESHA and sha(NET)==NSHA and sha(F/'manifest.json')==MF and sha(F/'receipt.json')==FR and sha(F/'eval-only-source-gids.txt')==GID_SHA and sha(F/'source-full-paths.hex')==PATH_SHA,'frozen pins')
 rows=json.loads((F/'manifest.json').read_text());ck(len(rows)==128 and collections.Counter((r['role'],r['budget'])for r in rows)=={('hard',10000):32,('hard',20000):32,('random',10000):32,('random',20000):32},'strata')
 R.mkdir();start=time.monotonic();end=start+500
 with(R/'setup.json').open('x')as f:emit(f,dict(status='EVAL_ONLY',runner_sha=sha(pathlib.Path(__file__)),manifest_sha=MF,freeze_receipt_sha=FR,source_gid_sha=GID_SHA,full_path_sha=PATH_SHA,engine_sha=ESHA,net_sha=NSHA,budgets=BUDGETS,cap=CAP,cpus=[4,5],bootstrap=REPS,seed=BOOT,primary='paired stored old vs exact40k absolute CP error vs aligned full-budget 200k own G3, equal stratum means, percentile paired bootstrap; numeric excludes mate, unfinished/misaligned or short, reports denominator, common all-six sensitivity. Match bestmove/sign reference only proxy. H40 40k all128 exact CP/depth/played/PV count and static FEN required. No training release/Elo.'))
 ps=[mp.Process(target=worker,args=(c,i,end,rows))for i,c in enumerate((4,5))]
 for p in ps:p.start()
 fail=None
 try:
  while any(p.is_alive()for p in ps):
   time.sleep(.5);resources()
   if time.monotonic()>=end:fail='LEASE_CAP';break
   if any(p.exitcode not in(None,0)for p in ps):fail='WORKER_FAILURE';break
 finally:
  if fail:
   for p in ps:
    if p.is_alive():p.terminate()
  for p in ps:p.join(timeout=3)
  for p in ps:
   if p.is_alive():p.kill();p.join()
 with(R/'terminal.json').open('x')as f:emit(f,dict(codes=[p.exitcode for p in ps],failure=fail,wall_seconds=time.monotonic()-start,files={x.name:sha(x)for x in R.iterdir()if x.name!='terminal.json'}))
 ck(fail is None and all(p.exitcode==0 for p in ps),'worker terminal')
 res=collections.defaultdict(dict);nodes=0
 for cpu in (4,5):
  for l in(R/f'worker-{cpu}.jsonl').open():
   x=json.loads(l)
   if x['event']=='terminal':nodes+=x['nodes']
   else:
    ck(x['budget']not in res[x['index']],'duplicate query');res[x['index']][x['budget']]=x
 ck(len(res)==128 and all(set(x)==set(BUDGETS)for x in res.values())and nodes==sum(x['nodes']for r in res.values()for x in r.values())and nodes<=CAP,'actual node cap/complete')
 result=dict(status='COMPLETE_EVAL_ONLY_REFERENCE_PROXY',actual_native_nodes=nodes,queries=768,h40_exact_40k_parity=128,**metrics(rows,res))
 (R/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True),flush=True)
if __name__=='__main__':main()

