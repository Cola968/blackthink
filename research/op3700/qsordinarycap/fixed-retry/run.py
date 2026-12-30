import os,sys,pathlib,subprocess,chess,json,hashlib,time,multiprocessing as mp,collections,signal,selectors,shutil
D=pathlib.Path('/tmp/AG03-QSOC-FIXED-RETRY-20261230');R=D/'run';B=pathlib.Path('/workspace/scratch/972cfbcc380e/blackthink-audit/ram72');N=B/'night/handover-g3';sys.path.insert(0,str(B/'night'));from verify_night_selfplay import orbit
orig=N/'build/blackthink-ram72';cand=B/'endgame/qsordinarycap-20261230/stage-b/engine';net=N/'g3-e04.bnn'
MF='e084aa7428daed0d6cfa0686e901f0c51af1e0560e4ee7b6e2da2eaaf7b593c2';BASE='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa';CAND='1e5f78545a0b7e6e101754df4a520030e08e87b0f8b918dda44a1dd3c1995e66';NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
def sha(p):
 p=pathlib.Path(p);h=hashlib.sha256()
 with p.open('rb')as f:
  for x in iter(lambda:f.read(1<<20),b''):h.update(x)
 return h.hexdigest()
def emit(f,x):f.write(json.dumps(x,separators=(',',':'))+'\n');f.flush()
def board(s):
 b=chess.Board()
 for u in s['history']:b.push(b.parse_uci(u))
 assert b.fen()==s['fen']and orbit(b).hex()==s['feature_orbit'];return b
def score(r,cw):return .5 if r=='1/2-1/2'else float(r==('1-0'if cw else'0-1'))
class UCI:
 def __init__(self,arm,raw,end):
  self.arm=arm;self.raw=raw;self.end=end;self.p=subprocess.Popen([str(orig if arm=='original'else cand)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ);self.buf=b'';self.pending=[]
  raw.write(f'@@ engine {arm} pid {self.p.pid}\n');raw.flush()
  try:
   self.send('uci');_,lines=self.until(lambda l:l=='uciok',10)
   options=[l for l in lines if l.startswith('option name ')]
   if arm!='original':
    assert 'option name QsOrdinaryCap type spin default 0 min 0 max 1'in lines and 'option name QsOrdinaryDiag type spin default 0 min 0 max 1'in lines
    if arm=='on':self.send('setoption name QsOrdinaryCap value 1')
   for x in ('Threads value 1','Hash value 64','EvalFile value '+str(net),'OwnBook value false','Ponder value false','EvalMode value nnue'):self.send('setoption name '+x)
   self.send('ucinewgame');self.send('isready');_,lines=self.until(lambda l:l=='readyok',15)
   assert 'info string EvalFile loaded: hidden 768'in lines
   self.options=[l for l in options if not l.startswith(('option name QsOrdinaryCap ','option name QsOrdinaryDiag '))]
  except BaseException:self.close();raise
 def send(self,x):
  self.raw.write('>> '+x+'\n');self.raw.flush();data=(x+'\n').encode();assert os.write(self.p.stdin.fileno(),data)==len(data)
 def until(self,fn,seconds):
  deadline=min(self.end,time.monotonic()+seconds);out=[]
  while True:
   while self.pending:
    l=self.pending.pop(0);out.append(l)
    if fn(l):return l,out
   remain=deadline-time.monotonic()
   if remain<=0 or not self.sel.select(remain):raise RuntimeError('operational deadline, no time scoring')
   x=os.read(self.p.stdout.fileno(),65536)
   if not x:raise RuntimeError('engine EOF')
   self.buf+=x;parts=self.buf.split(b'\n');self.buf=parts.pop()
   for y in parts:
    l=y.rstrip(b'\r').decode('utf8','replace');self.raw.write(l+'\n');self.raw.flush();assert '\ufffd'not in l;self.pending.append(l)
 def query(self,b,hist,key):
  self.send('position startpos moves '+' '.join(hist));self.send('go nodes 10000');last,lines=self.until(lambda l:l.startswith('bestmove '),10)
  complete=[]
  for l in lines:
   if l.startswith('info depth ')and ' pv 'in l:
    z=l.split();pv=z[z.index('pv')+1:];q=b.copy()
    for u in pv:q.push(q.parse_uci(u));key(q)
    complete.append([z[z.index('depth')+1],z[z.index('score')+1:z.index('score')+3],z[z.index('nodes')+1],pv,'seldepth'in z])
  mv=b.parse_uci(last.split()[1]);assert mv in b.legal_moves
  t=[l for l in lines if l.startswith('info string ram72 nodes ')];assert len(t)==1
  f=dict(zip(t[0].split()[3::2],t[0].split()[4::2]));n=int(f['nodes'])
  depth1=[int(x[2])for x in complete if x[0]=='1' and x[4]]
  assert len(depth1)==1 and 0<depth1[0]<=10000 and depth1[0]<=n<=10001 and (depth1[0]<10000 or n==10000)and f['hidden']=='768' and f['played']==mv.uci()and complete,(n,depth1,self.arm)
  q=b.copy();q.push(mv);key(q)
  return dict(uci=mv.uci(),fields=f,complete=complete,bestmove=last,lines=lines,nodes=n)
 def close(self):
  try:
   if self.p.poll()is None:
    try:self.send('quit');self.p.wait(timeout=.5)
    except Exception:self.p.kill();self.p.wait(timeout=2)
  finally:self.sel.close();self.p.stdin.close();self.p.stdout.close()
def stat():return {x.split()[0]:list(map(int,x.split()[1:9]))for x in open('/proc/stat')if x.startswith(('cpu4 ','cpu5 '))}
def resources():
 assert shutil.disk_usage(R).free>=3250000000
 mem=int(next(x.split()[1]for x in open('/proc/meminfo')if x.startswith('MemAvailable:')))*1024;assert mem>=2*1024**3
def worker(cpu,slot,starts,end,phase,spent):
 os.sched_setaffinity(0,{cpu});assert os.sched_getaffinity(0)=={cpu}
 def stopped(sig,frame):raise KeyboardInterrupt('worker terminated')
 signal.signal(signal.SIGTERM,stopped);seen=set();actual=spent
 with(R/f'{phase}-{cpu}.raw').open('x')as raw,(R/f'{phase}-{cpu}.jsonl').open('x')as f,(R/f'{phase}-{cpu}.hex').open('x')as kf:
  def key(b):
   k=orbit(b).hex()
   if k not in seen:seen.add(k);kf.write(k+'\n');kf.flush()
  if phase=='parity':
   for i in range(slot,8,2):
    s=starts[i];b=board(s);out={};opt=None
    for arm in ('original','off')if i//2%2==0 else('off','original'):
     e=UCI(arm,raw,end)
     try:
      if opt is None:opt=e.options
      else:assert opt==e.options
      x=e.query(b,s['history'],key);actual+=x['nodes'];out[arm]=x
     finally:e.close()
    assert all(out['original'][k]==out['off'][k]for k in('fields','complete','bestmove','uci')),(i,'fresh OFF mismatch')
    emit(f,dict(event='parity',index=i,id=s['id'],arms=out))
   emit(f,dict(event='worker_terminal',actual_nodes=actual,prior_nodes=0,cpu=cpu));return
  for i,s in enumerate(starts):
   if i%2!=slot:continue
   if time.monotonic()>=end or actual+10001>400000000:break
   for cw in (True,False)if (i//2+slot)%2==0 else(False,True):
    if time.monotonic()>=end or actual+10000>400000000:break
    b=board(s);h=list(s['history']);ident=dict(index=i,id=s['id'],candidate_white=cw,cpu=cpu);key(b)
    emit(f,dict(event='game_start',**ident,history=h));raw.write(f'@@ game {i} candwhite {cw}\n');raw.flush()
    es={};result=None;reason='PLY_CAP';error=None
    try:
     resources()
     for arm in ('original','on')if(i+int(cw))%2==0 else('on','original'):
      es[arm]=UCI(arm,raw,end)
     assert es['original'].options==es['on'].options
     for ply in range(400):
      outcome=b.outcome(claim_draw=False)
      if outcome:result=outcome.result();reason=outcome.termination.name;break
      if time.monotonic()>=end:reason='LEASE_CAP';break
      if actual+10000>400000000:reason='NODE_CAP';break
      arm='on'if b.turn==cw else'original';raw.write(f'@@ ply {ply} arm {arm}\n');raw.flush()
      x=es[arm].query(b,h,key);actual+=x['nodes'];assert actual<=400000000
      emit(f,dict(event='move',**ident,ply=ply,arm=arm,**x));b.push_uci(x['uci']);h.append(x['uci']);key(b)
     else:
      outcome=b.outcome(claim_draw=False)
      if outcome:result=outcome.result();reason=outcome.termination.name
    except Exception as x:reason='INFRA_OR_PROTOCOL';error=repr(x)
    finally:
     for e in es.values():e.close()
    emit(f,dict(event='game_end',**ident,result=result,reason=reason,error=error,candidate_score=None if result is None else score(result,cw)))
    print('game',cpu,i,cw,result,reason,'nodes',actual,flush=True)
    if reason=='INFRA_OR_PROTOCOL':raise RuntimeError(error)
   if i%10 in (8,9):resources()
  emit(f,dict(event='worker_terminal',actual_nodes=actual,prior_nodes=spent,cpu=cpu))
def phase(name,starts,end,spent):
 ps=[mp.Process(target=worker,args=(c,i,starts,end,name,spent[i]))for i,c in enumerate((4,5))]
 for p in ps:p.start()
 a=stat();last=time.monotonic();bad=0;reason=None
 try:
  while any(p.is_alive()for p in ps):
   time.sleep(.5)
   if any(p.exitcode not in(None,0)for p in ps):reason='WORKER_FAILURE';break
   if time.monotonic()>=end:reason='LEASE_CAP';break
   if time.monotonic()-last<5:continue
   resources();b=stat();steal=[(b[k][7]-a[k][7])/sum(x-y for x,y in zip(b[k],a[k]))for k in a];bad=bad+1 if max(steal)>.6 else 0
   with(R/'pressure.jsonl').open('a')as f:emit(f,dict(phase=name,steal=steal,utc=time.time()))
   if bad>=3:reason='EXTREME_STEAL';break
   a=b;last=time.monotonic()
 except Exception as x:reason=repr(x)
 finally:
  if reason:
   for p in ps:
    if p.is_alive():p.terminate()
  for p in ps:p.join(timeout=3)
  for p in ps:
   if p.is_alive():p.kill();p.join()
 return [p.exitcode for p in ps],reason
if __name__=='__main__':
 assert os.sched_getaffinity(0)=={4,5} and not R.exists()
 assert sha(D/'manifest.json')==MF and sha(orig)==BASE and sha(cand)==CAND and sha(net)==NET
 starts=json.loads((D/'manifest.json').read_text())['starts'];assert len(starts)==100 and len({s['id']for s in starts})==100 and len({s['feature_orbit']for s in starts})==100
 R.mkdir();start=time.monotonic();end=start+1120
 (R/'setup.json').write_text(json.dumps(dict(scope='EVAL_ONLY',manifest_sha=MF,base_sha=BASE,candidate_sha=CAND,net_sha=NET,runner_sha=sha(__file__),cpus=[4,5],nodes=10000,threads=1,hash=64,pairs=100,hard_total=800000000,seconds=1120,max_plies=400,conditional_native_max=10001,depth1_cap=10000,utc_start=time.time()),indent=2)+'\n')
 codes,reason=phase('parity',starts,end,[0,0]);prior=[]
 if codes==[0,0]and reason is None:
  for c in(4,5):
   rows=[json.loads(l)for l in(R/f'parity-{c}.jsonl').open()];assert len(rows)==5 and rows[-1]['event']=='worker_terminal';prior.append(rows[-1]['actual_nodes'])
  codes,reason=phase('match',starts,end,prior)
 else:reason='PARITY_FAILED'
 receipt=dict(setup_sha=sha(R/'setup.json'),worker_exitcodes=codes,reason=reason,elapsed_seconds=time.monotonic()-start,files={p.name:sha(p)for p in sorted(R.iterdir())if p.is_file()},parity_nodes=prior)
 (R/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(receipt,flush=True)

