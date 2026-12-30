import collections,hashlib,json,multiprocessing as mp,os,pathlib,re,selectors,signal,subprocess,time,statistics,shutil
import chess,numpy as np
from verify_night_selfplay import orbit,sha
N=pathlib.Path('blackthink-audit/ram72/night').resolve();D=N/'g4-h40-warm-replay-20261230';F=D/'freeze';R=D/'run';H=N/'handover-g3';BASE=H/'build/blackthink-ram72';NET=H/'g3-e04.bnn';PRE=N/'g4-h40-depth-stability-20261230'
ESHA='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa';NSHA='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
MF='69fafa1fdeaba7bdd40e07abe7e462fd7cf65168c7553e168f45446bbd01d957';FR='1efb565be2da726a0a98fb74c67d818dce60d3500b88dd24fcc9711d71f98796'
CAP=35000000
def emit(f,x):f.write(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n');f.flush()
def ck(v,m):
 if not v:raise RuntimeError(m)
def protect(keys,b):
 k=orbit(b).hex()
 if k not in keys[0]:keys[0].add(k);keys[1].write(k+'\n');keys[1].flush()
class Engine:
 def __init__(self,mode,raw,end,keys):
  self.mode=mode;self.raw=raw;self.end=end;self.keys=keys;self.n=0;self.buf=b'';self.pending=[]
  self.p=subprocess.Popen([str(BASE)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ)
  try:
   self.send('uci');ls=self.until('uciok');ck('option name Hash type spin default 16 min 1 max 65536'in ls and 'option name Threads type spin default 1 min 1 max 64'in ls,'native defaults')
   if mode=='warm64':
    # Original python-chess configure: EvalFile, Threads1(default), Hash64. No extra per-search reset.
    self.send('setoption name EvalFile value '+str(NET));self.send('setoption name Hash value 64')
    self.send('ucinewgame');self.send('isready');ls=self.until('readyok')
   else:
    # Same cold-reset diagnostic config as previous EVAL-only study; only Hash64 vs16 differs.
    for x in ('Threads value 1','EvalFile value '+str(NET),'EvalMode value nnue','OwnBook value false'):self.send('setoption name '+x)
    if mode=='cold64':self.send('setoption name Hash value 64')
    self.send('isready');ls=self.until('readyok')
   ck('info string EvalFile loaded: hidden 768'in ls,'H768 load')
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
 def query(self,b,h,budget,static=None):
  if self.mode!='warm64':
   self.send('ucinewgame');self.send('setoption name Clear Hash')
  self.send('position startpos moves '+' '.join(h))
  if self.mode!='warm64':
   self.send('d');self.send('eval');self.send('isready');ls=self.until('readyok')
   fen=[x.removeprefix('info string fen ')for x in ls if x.startswith('info string fen ')];st=[re.fullmatch(r'info string eval (-?\d+) \(side to move, NNUE\)',x)for x in ls];st=[x for x in st if x]
   ck(len(fen)==1 and fen[0]in(b.fen(),b.fen(en_passant='fen'))and len(st)==1 and int(st[0].group(1))==static,'frozen FEN/static parity')
  self.send('go nodes '+str(budget));ls=self.until('bestmove ')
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
  return dict(nodes=n,budget=budget,depth=z['depth'],kind=z['kind'],score=z['score'],reported_score=int(f['score']),completed=f['completed'],played=mv.uci(),aligned=aligned,pv_count=pv_count,d1=d1[0],exact=n==budget,valid_budget=n>=budget,static_cp=static,complete=complete)
 def close(self):
  try:
   if self.p.poll()is None:
    try:self.send('quit');self.p.wait(timeout=.5)
    except Exception:self.p.kill();self.p.wait(timeout=2)
  finally:self.sel.close();self.p.stdin.close();self.p.stdout.close()
def resources():
 ck(shutil.disk_usage(D).free>=3050000000,'disk floor')
 mem=int(next(l.split()[1]for l in open('/proc/meminfo')if l.startswith('MemAvailable:')))*1024;ck(mem>=2*1024**3,'memory reserve')
def hist_fields(q):
 return dict(uci=q['played'],cp=q['reported_score']if abs(q['reported_score'])<31999 else None,nodes=q['nodes'],completed_depth=q['depth'],aligned=q['aligned'])
def worker(cpu,slot,end,rows):
 os.sched_setaffinity(0,{cpu});ck(os.sched_getaffinity(0)=={cpu},'affinity')
 def stop(*x):raise KeyboardInterrupt('worker stop')
 signal.signal(signal.SIGTERM,stop)
 with(R/f'worker-{cpu}.raw').open('x')as raw,(R/f'worker-{cpu}.jsonl').open('x')as ledger,(R/f'worker-{cpu}.hex').open('x')as k:
  keys=set(),k;total=0
  for i,r in enumerate(rows):
   if i%2!=slot:continue
   resources();budget=r['budget'];b=chess.Board();h=list(r['original_prefix'])
   for u in h:b.push(b.parse_uci(u));protect(keys,b)
   raw.write(f'@@ game {i} {r["gid"]} warm64\n');raw.flush();warm=Engine('warm64',raw,end,keys);first_mismatch=None;target=None
   try:
    for j,old in enumerate(r['original_queries']):
     raw.write(f'@@ query {i} {j} warm64\n');raw.flush()
     q=warm.query(b,h,budget);actual=hist_fields(q);expected={x:old[x]for x in actual};dif=[x for x in actual if actual[x]!=expected[x]]
     if dif and first_mismatch is None:first_mismatch=j
     target=q
     emit(ledger,dict(event='warm',index=i,gid=r['gid'],step=j,fields_match=not dif,differences=dif,exact_context_before=first_mismatch is None or first_mismatch==j,expected=expected,**q))
     b.push_uci(old['uci']);h.append(old['uci']);protect(keys,b)
   finally:total+=warm.n;warm.close()
   ck(h[:-1]==r['history'],'historical selected history');b.pop();h.pop();ck(b.fen()==r['fen']and orbit(b).hex()==r['key'],'selected root')
   out={'warm64':target};order=['cold64','cold16']if i//2%2==0 else['cold16','cold64']
   for mode in order:
    raw.write(f'@@ game {i} {r["gid"]} {mode}\n');raw.flush();e=Engine(mode,raw,end,keys)
    try:
     raw.write(f'@@ query {i} {r["selected_search_index"]} {mode}\n');raw.flush();q=e.query(b,h,budget,r['static_cp']);out[mode]=q
     emit(ledger,dict(event='cold',index=i,gid=r['gid'],mode=mode,**q))
     if mode=='cold16':
      old=r['cold16_prior'];ck(all(q[z]==old[z]for z in ('nodes','budget','depth','kind','score','reported_score','completed','played','aligned','pv_count','d1','exact','valid_budget','static_cp','complete')),('cold16 independent parity',i))
    finally:total+=e.n;e.close()
   emit(ledger,dict(event='row',index=i,gid=r['gid'],first_mismatch=first_mismatch,full_parity=first_mismatch is None,historical_queries=len(r['original_queries']),arms=out))
   print(cpu,i,total,'first mismatch',first_mismatch,flush=True)
  emit(ledger,dict(event='terminal',cpu=cpu,nodes=total))
def metrics(rows,res,fields):
 def usable(x):return x['kind']=='cp'and x['aligned']and x['valid_budget']
 def summary(indices):
  groups=collections.Counter();errs=collections.defaultdict(list);bias=collections.defaultdict(list);sign=collections.defaultdict(list);move=collections.defaultdict(list);d0=[];d1=[];d2=[]
  for i in indices:
   r=rows[i];x=res[i]['arms'];ref=r['reference200k'];groups[f'{r["role"]}|{r["budget"]}']+=1
   for mode,q in x.items():
    if q['aligned']and q['valid_budget']and ref['aligned']and ref['valid_budget']:
     sign[mode].append(int((q['score']>0)-(q['score']<0)==(ref['score']>0)-(ref['score']<0)));move[mode].append(int(q['played']==ref['played']))
    if usable(q)and usable(ref):d=q['score']-ref['score'];errs[mode].append(abs(d));bias[mode].append(d)
   if usable(ref):errs['stored_old'].append(abs(r['old_cp']-ref['score']));bias['stored_old'].append(r['old_cp']-ref['score'])
   if usable(ref)and all(usable(q)for q in x.values()):
    a,b,c=[abs(x[m]['score']-ref['score'])for m in ('warm64','cold64','cold16')]
    d0.append(b-a);d1.append(c-b);d2.append(abs(r['old_cp']-ref['score'])-a)
  def avg(x):return statistics.mean(x)if x else None
  return dict(roots=len(indices),strata=dict(groups),mae={m:dict(n=len(v),mean=avg(v),signed_mean=avg(bias[m]))for m,v in errs.items()},sign_agreement={m:dict(n=len(v),agreement=avg(v))for m,v in sign.items()},bestmove_agreement={m:dict(n=len(v),agreement=avg(v))for m,v in move.items()},paired_all_three_numeric_n=len(d0),cold64_minus_warm64_abs_error_mean=avg(d0),cold16_minus_cold64_abs_error_mean=avg(d1),stored_old_minus_warm64_abs_error_mean=avg(d2))
 exact=[i for i in sorted(res)if res[i]['full_parity']];mismatch=[i for i in sorted(res)if not res[i]['full_parity']]
 return dict(historical_field_match_counts=dict(fields),all_historical_queries=sum(r['historical_queries']for r in res.values()),full_sequence_parity=len(exact),mismatched_sequence=len(mismatch),first_mismatch_by_root={str(i):res[i]['first_mismatch']for i in mismatch},selected_historical_exact_fields=sum(hist_fields(res[i]['arms']['warm64'])=={z:rows[i]['original_queries'][-1][z]for z in hist_fields(res[i]['arms']['warm64'])}for i in res),cold16_prev_exact=16,subsets=dict(exact_context=summary(exact),mismatched_context=summary(mismatch),all_descriptive=summary(list(range(16)))))
def main():
 ck(os.sched_getaffinity(0)=={4,5} and not R.exists(),'affinity/fresh')
 ck(sha(BASE)==ESHA and sha(NET)==NSHA and sha(F/'manifest.json')==MF and sha(F/'receipt.json')==FR,'frozen pins')
 rows=json.loads((F/'manifest.json').read_text());ck(len(rows)==16,'cohort')
 R.mkdir();start=time.monotonic();end=start+520
 with(R/'setup.json').open('x')as f:emit(f,dict(status='EVAL_ONLY',runner_sha=sha(pathlib.Path(__file__)),manifest_sha=MF,freeze_receipt_sha=FR,engine_sha=ESHA,net_sha=NSHA,cap=CAP,cpus=[4,5],historical_protocol='Original V2 Python-chess per-GID ucinewgame/isready once, Hash64/default options, original full position sequence go nodes, no per-move reset. Historical PV not stored; exact logged fields only. Force original position sequence even if replay diverges, classify entire later warm state not exact.',cold='Fresh ucinewgame+Clear Hash at Hash64 and Hash16, identical full history, previous cold16 semantic exact parity, reference previous own200k. CP numeric includes aligned full-budget CP only; no mate conversion. Paired MAE descriptive on exact-context vs mismatched subsets only, no Elo/TT-only claim.'))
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
 res={};nodes=0;fields=collections.Counter();query_count=0;raw_nodes=0
 for cpu in (4,5):
  for l in(R/f'worker-{cpu}.jsonl').open():
   x=json.loads(l)
   if x['event']=='terminal':nodes+=x['nodes']
   elif x['event']=='row':res[x['index']]=x
   elif x['event']in('warm','cold'):
    query_count+=1;raw_nodes+=x['nodes']
    if x['event']=='warm':
     fields['all_fields_exact']+=x['fields_match']
     for z in ('uci','cp','nodes','completed_depth','aligned'):fields[z]+=z not in x['differences']
 ck(len(res)==16 and query_count==810 and nodes==raw_nodes and nodes<=CAP,'actual node cap/complete')
 result=dict(status='COMPLETE_EVAL_ONLY',actual_native_nodes=nodes,queries=query_count,**metrics(rows,res,fields))
 (R/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()

