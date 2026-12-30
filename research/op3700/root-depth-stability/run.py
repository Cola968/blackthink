import argparse,collections,hashlib,json,multiprocessing as mp,os,pathlib,random,selectors,signal,subprocess,sys,time,statistics,shutil
import chess,numpy as np
from verify_night_selfplay import orbit,sha
D=pathlib.Path('blackthink-audit/ram72/endgame/root-depth-stability-20261230').resolve();N=D.parent.parent/'night';H=N/'handover-g3';BASE=H/'build/blackthink-ram72';NET=H/'g3-e04.bnn';CAND=D/'engine'
UNION=N/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';U_SHA='0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720'
OPUS=N/'opus-tierDE-20261230/diagnosis-roots.u64';O_SHA='e6c5591664c25671a1433f4320698e716420e6b4761b3c4e0ef608aef06b7dab'
POOL=N/'g4-own-g3-sensible-pool-20261230/final-pool/pool.jsonl';P_SHA='1c72874bbc7739988b8b37bb89f29cba2811472637aff95df95423060fcedfb9'
BASE_SHA='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa';NET_SHA='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
SEED=202612309930000000;ATTEMPTS=96;TARGETS=(20,21,28,29);R=D/'run'
def emit(f,x):f.write(json.dumps(x,separators=(',',':'),sort_keys=True)+'\n');f.flush()
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def hit(arr,key):
 d=digest(key);i=int(np.searchsorted(arr,np.uint64(d)));return i<len(arr)and int(arr[i])==d
def protect(keys,b):
 k=orbit(b).hex()
 if k not in keys[0]:keys[0].add(k);keys[1].write(k+'\n');keys[1].flush()
def restore(h):
 b=chess.Board()
 for u in h:b.push_uci(u)
 return b
class Engine:
 def __init__(self,arm,raw,end,keys):
  self.arm=arm;self.raw=raw;self.end=end;self.keys=keys;self.n=0;self.buf=b'';self.pending=[]
  self.p=subprocess.Popen([str(BASE if arm=='original'else CAND)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ)
  try:
   self.send('uci');ls=self.until('uciok')
   if arm!='original':
    assert 'option name RootFullDepth type spin default 0 min 0 max 1'in ls and 'option name RootDepthDiag type spin default 0 min 0 max 1'in ls
    self.send('setoption name RootFullDepth value '+str(int(arm=='on')));self.send('setoption name RootDepthDiag value 1')
   for x in ('Threads value 1','Hash value 64','EvalFile value '+str(NET),'OwnBook value false','Ponder value false','EvalMode value nnue'):self.send('setoption name '+x)
   self.send('isready');ls=self.until('readyok');assert 'info string EvalFile loaded: hidden 768'in ls
  except BaseException:self.close();raise
 def send(self,s):
  self.raw.write('>> '+s+'\n');self.raw.flush();x=(s+'\n').encode();assert os.write(self.p.stdin.fileno(),x)==len(x)
 def until(self,prefix):
  out=[];deadline=min(self.end,time.monotonic()+20)
  while True:
   while self.pending:
    l=self.pending.pop(0);out.append(l)
    if l.startswith(prefix):return out
   r=deadline-time.monotonic()
   if r<=0 or not self.sel.select(r):raise RuntimeError('deadline')
   x=os.read(self.p.stdout.fileno(),65536)
   if not x:raise RuntimeError('EOF')
   self.buf+=x;parts=self.buf.split(b'\n');self.buf=parts.pop()
   for y in parts:
    l=y.rstrip(b'\r').decode('utf8');self.raw.write(l+'\n');self.raw.flush();self.pending.append(l)
 def query(self,b,h,n,forced=None):
  self.send('ucinewgame');self.send('position startpos'+(' moves '+' '.join(h)if h else''));self.send('go nodes '+str(n)+(' searchmoves '+forced if forced else''))
  ls=self.until('bestmove ');t=[x for x in ls if x.startswith('info string ram72 nodes ')];assert len(t)==1
  f=dict(zip(t[0].split()[3::2],t[0].split()[4::2]));actual=int(f['nodes']);self.n+=actual
  mv=b.parse_uci(ls[-1].split()[1]);assert f['played']==mv.uci() and f['hidden']=='768' and (not forced or forced==mv.uci())
  complete=[];rds=[]
  protect(self.keys,b);q=b.copy();q.push(mv);protect(self.keys,q)
  for l in ls:
   if l.startswith('info depth ')and ' pv 'in l:
    z=l.split();q=b.copy();pv=z[z.index('pv')+1:]
    for u in pv:q.push(q.parse_uci(u));protect(self.keys,q)
    complete.append([int(z[z.index('depth')+1]),z[z.index('score')+1:z.index('score')+3],int(z[z.index('nodes')+1]),pv,'seldepth'in z])
   if l.startswith('info string RDS '):rds.append(l.split()[3:])
  d1=[z[2]for z in complete if z[0]==1 and z[4]];assert len(d1)==1 and 0<d1[0]<=n and d1[0]<=actual<=n+1 and (d1[0]<n or actual==n),(actual,d1,n)
  return dict(fields=f,complete=complete,bestmove=mv.uci(),rds=rds,nodes=actual,aligned=f['completed']==f['played'])
 def close(self):
  try:
   if self.p.poll()is None:
    try:self.send('quit');self.p.wait(timeout=.5)
    except Exception:self.p.kill();self.p.wait(timeout=2)
  finally:self.sel.close();self.p.stdin.close();self.p.stdout.close()
def resources():
 assert shutil.disk_usage(D).free>=3050000000
 mem=int(next(l.split()[1]for l in open('/proc/meminfo')if l.startswith('MemAvailable:')))*1024;assert mem>=2*1024**3
def worker_setup(cpu):
 os.sched_setaffinity(0,{cpu});assert os.sched_getaffinity(0)=={cpu}
 def stop(*x):raise KeyboardInterrupt('worker stop')
 signal.signal(signal.SIGTERM,stop)
def source_worker(cpu,slot,end):
 worker_setup(cpu);arr=np.memmap(UNION,dtype='<u8',mode='r');op=np.memmap(OPUS,dtype='<u8',mode='r')
 prod=set()
 for l in POOL.open():
  b=chess.Board()
  for i,u in enumerate(json.loads(l)['prefix'],1):
   b.push_uci(u)
   if i>=12:prod.add(orbit(b))
 with(R/f'source-{cpu}.raw').open('x')as raw,(R/f'source-{cpu}.jsonl').open('x')as ledger,(R/f'source-{cpu}.hex').open('x')as k:
  keys=(set(),k);e=Engine('original',raw,end,keys)
  try:
   for i in range(slot,ATTEMPTS,2):
    if i%20 in(0,1):resources()
    rng=random.Random(SEED+i);target=TARGETS[i%4];b=chess.Board();h=[];reason='OK';protect(keys,b)
    raw.write(f'@@ source {i} {SEED+i}\n');raw.flush()
    for ply in range(target):
     if b.outcome(claim_draw=False):reason='TERMINAL';break
     if ply<6:
      moves=[]
      for m in b.legal_moves:
       t=b.piece_type_at(m.from_square);f=chess.square_file(m.from_square)
       if t==chess.KNIGHT and chess.square_rank(m.from_square)==(0 if b.turn else 7)or t==chess.PAWN and f in(2,3,4) and not b.is_capture(m):moves.append(m.uci())
      if not moves:reason='NO_CONTROLLED_PREFIX';break
      u=rng.choice(sorted(moves))
     else:
      raw.write(f'@@ source query {i} {ply}\n');raw.flush();x=e.query(b,h,3000);u=x['bestmove'];emit(ledger,dict(event='query',index=i,ply=ply,**x))
     b.push_uci(u);h.append(u);protect(keys,b);key=orbit(b)
     if hit(op,key) or len(h)>=12 and (hit(arr,key)or key in prod):reason='PROTECTED';break
    if reason=='OK' and (b.outcome(claim_draw=False)or len(b.piece_map())<12):reason='TERMINAL_OR_SPARSE'
    emit(ledger,dict(event='end',index=i,seed=SEED+i,stratum=i%4,reason=reason,history=h,fen=b.fen(),feature_orbit=orbit(b).hex(),nodes_total=e.n))
   emit(ledger,dict(event='terminal',nodes=e.n,cpu=cpu))
  finally:e.close()
def phase_worker(cpu,slot,end,phase,rows):
 worker_setup(cpu)
 with(R/f'{phase}-{cpu}.raw').open('x')as raw,(R/f'{phase}-{cpu}.jsonl').open('x')as ledger,(R/f'{phase}-{cpu}.hex').open('x')as k:
  keys=set(),k;eng={}
  try:
   arms=['original','off']if phase=='A'else ['on','original']
   for arm in arms:eng[arm]=Engine(arm,raw,end,keys)
   for i,r in enumerate(rows):
    if i%2!=slot:continue
    resources();h=r['history'];b=restore(h)
    assert b.fen()==r['fen']and orbit(b).hex()==r['feature_orbit']
    for u in h:pass
    if phase=='A':
     out={}
     for a in (arms if i//2%2==0 else arms[::-1]):
      raw.write(f'@@ {phase} {i} {a}\n');raw.flush();out[a]=eng[a].query(b,h,100000)
     assert all(out['original'][z]==out['off'][z]for z in('fields','complete','bestmove')),(i,'parity')
     raw.write(f'@@ reference {i}\n');raw.flush();out['reference']=eng['original'].query(b,h,300000)
    else:
     raw.write(f'@@ B {i} on\n');raw.flush();out={'on':eng['on'].query(b,h,100000)}
     old=r['off']['bestmove'];new=out['on']['bestmove']
     if old!=new:
      for u in (old,new):
       raw.write(f'@@ forced {i} {u}\n');raw.flush();out[u]=eng['original'].query(b,h,150000,u)
    emit(ledger,dict(event='row',index=i,arms=out))
   emit(ledger,dict(event='terminal',nodes=sum(e.n for e in eng.values()),cpu=cpu))
  finally:
   for e in eng.values():e.close()
def launch(fn,end,*args):
 ps=[mp.Process(target=fn,args=(c,i,end,*args))for i,c in enumerate((4,5))]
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
 assert fail is None and all(p.exitcode==0 for p in ps),(fail,[p.exitcode for p in ps])
def collect(phase):
 rows=[];nodes=0
 for cpu in (4,5):
  for l in(R/f'{phase}-{cpu}.jsonl').open():
   x=json.loads(l)
   if x['event']=='terminal':nodes+=x['nodes']
   else:rows.append(x)
 return rows,nodes
def activation(x):
 entry=None;nominal=0;affected=0;shrinks=0;moves=0;last=0
 for l in x['rds']:
  if l[0]=='attempt':nominal,entry,a,b=map(int,l[1:]);last=entry
  elif l[0]=='move':
   u=l[1];m,d,init,new,s,a,b,stop=map(int,l[2:]);assert entry is not None and d==last
   if nominal>=4 and m>1 and d<entry and not stop:affected+=1
   moves+=not stop
  elif l[0]=='shrink':
   m,d,applied=map(int,l[1:]);assert d==last and applied==1
   last-=1;shrinks+=1
  else:raise RuntimeError(l)
 return affected,shrinks,moves
def main():
 assert os.sched_getaffinity(0)=={4,5} and not R.exists()
 assert sha(BASE)==BASE_SHA and sha(NET)==NET_SHA and sha(UNION)==U_SHA and sha(OPUS)==O_SHA and sha(POOL)==P_SHA
 R.mkdir();start=time.monotonic();end=start+520
 with(R/'setup.json').open('x')as f:emit(f,dict(source_sha=sha(pathlib.Path(__file__)),candidate_sha=sha(CAND),baseline_sha=BASE_SHA,net_sha=NET_SHA,known_union=U_SHA,production_pool=P_SHA,opus=O_SHA,seed=SEED,attempts=ATTEMPTS,targets=TARGETS,cap=50000000,gate='48 panel: 12 per ply stratum; A ≥24 activated roots and ≥100 completed affected root moves nominal≥4; B net reference agreement≥3, ≥4 forced gains≥50cp and ≤1 forced harm≤−50cp, mean signed advantage all48≥5cp, ref aligned≥44, median paired depth delta≥−1, no mate loss. Own CP proxy not Elo.'))
 launch(source_worker,end)
 src,spent=collect('source');ends={x['index']:x for x in src if x['event']=='end'};assert len(ends)==ATTEMPTS
 groups=collections.defaultdict(list);seen=set();openings=set()
 for i,r in sorted(ends.items()):
  if r['reason']!='OK':continue
  k=r['feature_orbit'];o=tuple(r['history'][:12])
  if k in seen or o in openings:continue
  if len(groups[r['stratum']])<12:groups[r['stratum']].append(r);seen.add(k);openings.add(o)
 rows=sorted([r for rs in groups.values()for r in rs],key=lambda x:x['index']);assert len(rows)==48,(len(rows),{k:len(v)for k,v in groups.items()})
 (R/'manifest.json').write_text(json.dumps(rows,sort_keys=True)+'\n');print('SOURCE',len(rows),spent,sha(R/'manifest.json'),flush=True)
 assert spent+48*500003+48*400003<=50000000
 launch(phase_worker,end,'A',rows);a,na=collect('A');assert len(a)==48;spent+=na
 amap={x['index']:x['arms']for x in a};stats=[activation(amap[i]['off'])for i in range(48)]
 aa=dict(affected_roots=sum(x[0]>0 for x in stats),affected_moves=sum(x[0]for x in stats),shrinks=sum(x[1]for x in stats),off_parity=48,nodes=spent,reference_aligned=sum(amap[i]['reference']['aligned']for i in range(48)))
 aa['pass']=aa['affected_roots']>=24 and aa['affected_moves']>=100
 (R/'A-result.json').write_text(json.dumps(aa,sort_keys=True)+'\n');print('A',aa,flush=True)
 if not aa['pass']:return
 for i,r in enumerate(rows):r['off']=amap[i]['off']
 launch(phase_worker,end,'B',rows);b,nb=collect('B');spent+=nb;assert spent<=50000000 and len(b)==48
 gains=[];agreement=0;deltas=[];mate_loss=0;invalid=0;disag=0
 for x in b:
  i=x['index'];off=amap[i]['off'];ref=amap[i]['reference'];on=x['arms']['on'];old=off['bestmove'];new=on['bestmove'];deltas.append(int(on['fields']['depth'])-int(off['fields']['depth']))
  if ref['aligned']:agreement+=int(new==ref['bestmove'])-int(old==ref['bestmove'])
  if old==new:gains.append(0);continue
  disag+=1;p=x['arms'][old];q=x['arms'][new]
  if not p['aligned']or not q['aligned']:invalid+=1;gains.append(0);continue
  a0=int(p['fields']['score']);a1=int(q['fields']['score'])
  if a0>=31744 and a1<31744:mate_loss+=1
  gains.append(max(-1000,min(1000,a1-a0)))
 strong=sum(v>=50 for v in gains);harm=sum(v<=-50 for v in gains);mean=statistics.mean(gains);med=statistics.median(deltas)
 result=dict(status='COMPLETE',source_nodes=spent-na-nb,phase_A=aa,total_native_nodes=spent,disagreements=disag,forced_unaligned=invalid,forced_gain_ge50=strong,forced_harm_le_minus50=harm,mean_forced_gain_all48_clamped_cp=mean,net_reference_agreement=agreement,median_paired_depth_delta=med,mate_loss=mate_loss)
 result['pass']=agreement>=3 and strong>=4 and harm<=1 and mean>=5 and aa['reference_aligned']>=44 and med>=-1 and mate_loss==0 and invalid==0
 (R/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print('FINAL',result,flush=True)
if __name__=='__main__':main()

