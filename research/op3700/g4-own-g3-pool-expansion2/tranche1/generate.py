import argparse,collections,hashlib,json,math,multiprocessing as mp,os,pathlib,random,selectors,signal,subprocess,sys,time,shutil
import chess,numpy as np
from verify_night_selfplay import orbit,sha
ROOT=pathlib.Path('blackthink-audit/ram72/night').resolve()
BASE=ROOT/'handover-g3/build/blackthink-ram72';NET=ROOT/'handover-g3/g3-e04.bnn'
BASE_SHA='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa'
NET_SHA='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
N=1800;SEED=202612309820400000;GID=3999400000;MAX_NATIVE=150000000;BUDGET=2000;ROOT_BUDGET=3000
def emit(f,x): f.write(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n');f.flush()
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def hit(arr,key):
 d=digest(key);i=int(np.searchsorted(arr,np.uint64(d)));return i<len(arr) and int(arr[i])==d
def allowed(b,m,ply):
 piece=b.piece_type_at(m.from_square);cap=b.is_capture(m);f=chess.square_file(m.from_square);home=0 if b.turn else 7
 if ply<2 and m.uci() not in ('e2e4','d2d4','c2c4','g1f3','b1c3','e7e5','d7d5','c7c5','g8f6','b8c6'):return False
 if piece==chess.KING and not b.is_castling(m):return False
 if piece==chess.ROOK and not cap:return False
 if piece==chess.QUEEN and ply<8 and not cap:return False
 if piece==chess.PAWN and ply<8 and not cap:
  if f in (0,5,7):return False
  if f in (1,6) and abs(m.to_square-m.from_square)!=8:return False
 if piece in (chess.BISHOP,chess.KNIGHT) and ply<8 and not cap and chess.square_rank(m.from_square)!=home:return False
 return True
def sanity(b):
 if b.is_check() or b.outcome(claim_draw=False) or len(b.piece_map())<26:return False
 vals={1:100,2:310,3:330,4:500,5:950,6:0}
 total=[sum(vals[x.piece_type] for x in b.piece_map().values() if x.color==c)for c in (True,False)]
 if abs(total[0]-total[1])>100:return False
 for c in (True,False):
  h=0 if c else 7
  if len(b.pieces(chess.QUEEN,c))!=1 or b.king(c) not in [chess.square(f,h)for f in (2,4,6)]:return False
  if sum(chess.square_rank(s)!=h for s in b.pieces(chess.BISHOP,c)|b.pieces(chess.KNIGHT,c))<2:return False
  if all(b.piece_at(chess.square(f,h+(1 if c else -1)))==chess.Piece(chess.PAWN,c) for f in (3,4)):return False
 return True
class Engine:
 def __init__(self,raw,end):
  self.raw=raw;self.end=end;self.n=0;self.queries=0;self.buf=b'';self.pending=[]
  self.p=subprocess.Popen([str(BASE)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ)
  try:
   self.send('uci');ls=self.until('uciok');assert 'option name Hash type spin default 16 min 1 max 65536'in ls
   for x in ('Threads value 1','Hash value 16','EvalFile value '+str(NET),'OwnBook value false','Ponder value false','EvalMode value nnue'):self.send('setoption name '+x)
   self.send('ucinewgame');self.send('isready');ls=self.until('readyok');assert 'info string EvalFile loaded: hidden 768'in ls
  except BaseException:self.close();raise
 def send(self,s):
  self.raw.write('>> '+s+'\n');self.raw.flush();z=(s+'\n').encode();assert os.write(self.p.stdin.fileno(),z)==len(z)
 def until(self,prefix):
  out=[];deadline=min(self.end,time.monotonic()+15)
  while True:
   while self.pending:
    l=self.pending.pop(0);out.append(l)
    if l.startswith(prefix):return out
   r=deadline-time.monotonic()
   if r<=0 or not self.sel.select(r):raise RuntimeError('deadline')
   x=os.read(self.p.stdout.fileno(),65536)
   if not x:raise RuntimeError('engine EOF')
   self.buf+=x;parts=self.buf.split(b'\n');self.buf=parts.pop()
   for y in parts:
    l=y.rstrip(b'\r').decode('utf8');self.raw.write(l+'\n');self.raw.flush();self.pending.append(l)
 def query(self,b,hist,moves,budget):
  # All queries independent (clear search histories and TT), same default G3.
  self.send('ucinewgame');self.send('position startpos'+(' moves '+' '.join(hist) if hist else ''))
  self.send('go nodes '+str(budget)+(' searchmoves '+' '.join(moves) if moves else ''))
  ls=self.until('bestmove ');t=[x for x in ls if x.startswith('info string ram72 nodes ')];assert len(t)==1
  f=dict(zip(t[0].split()[3::2],t[0].split()[4::2]));n=int(f['nodes']);self.n+=n;self.queries+=1
  mv=b.parse_uci(ls[-1].split()[1]);assert not moves or mv.uci()in moves
  complete=[]
  for l in ls:
   if not l.startswith('info depth ') or ' pv 'not in l:continue
   z=l.split();q=b.copy();pv=z[z.index('pv')+1:]
   for u in pv:q.push(q.parse_uci(u))
   if 'seldepth'in z:complete.append((int(z[z.index('depth')+1]),int(z[z.index('nodes')+1]),z[z.index('score')+1:z.index('score')+3],pv))
  d1=[z[1]for z in complete if z[0]==1];assert len(d1)==1 and 0<d1[0]<=budget and d1[0]<=n<=budget+1 and (d1[0]<budget or n==budget),(n,d1,budget)
  assert f['hidden']=='768' and f['played']==mv.uci() and complete
  aligned=f['completed']==f['played'] and complete[-1][2][0]=='cp' and int(complete[-1][2][1])==int(f['score']) and complete[-1][3][0]==mv.uci()
  return dict(uci=mv.uci(),cp=int(f['score']),depth=int(f['depth']),nodes=n,aligned=bool(aligned),d1=d1[0],allowed=moves)
 def close(self):
  try:
   if self.p.poll()is None:
    try:self.send('quit');self.p.wait(timeout=.5)
    except Exception:self.p.kill();self.p.wait(timeout=2)
  finally:self.sel.close();self.p.stdin.close();self.p.stdout.close()
def resources(out):
 assert shutil.disk_usage(out).free>=4509715661
 mem=int(next(l.split()[1]for l in open('/proc/meminfo')if l.startswith('MemAvailable:')))*1024;assert mem>=2*1024**3
def worker(cpu,slot,out,union,extra,end):
 os.sched_setaffinity(0,{cpu});assert os.sched_getaffinity(0)=={cpu}
 def stopped(*a):raise KeyboardInterrupt('worker stop')
 signal.signal(signal.SIGTERM,stopped)
 arr=np.memmap(union,dtype='<u8',mode='r');extras={bytes.fromhex(x)for x in extra.read_text().splitlines()}
 with (out/f'worker-{cpu}.raw').open('x')as raw,(out/f'worker-{cpu}.jsonl').open('x')as ledger:
  e=Engine(raw,end)
  try:
   for i in range(slot,N,2):
    if time.monotonic()>=end or e.n+100000>=MAX_NATIVE//2:break
    if i%20 in(0,1):resources(out)
    rng=random.Random(SEED+i);target=rng.randrange(16,21);b=chess.Board();hist=[];records=[];reason='OK';final=None
    raw.write(f'@@ attempt {i} seed {SEED+i} target {target}\n');raw.flush()
    emit(ledger,dict(event='attempt',index=i,gid=GID+i,seed=SEED+i,target=target))
    for ply in range(target):
     if b.outcome(claim_draw=False):reason='TERMINAL';break
     choices=sorted(m.uci()for m in b.legal_moves if allowed(b,m,ply))
     if not choices:reason='NO_SENSIBLE_MOVE';break
     rng.shuffle(choices);groups=[sorted(choices[::2]),sorted(choices[1::2])]
     qs=[]
     for j,g in enumerate(groups):
      if not g:continue
      raw.write(f'@@ query {i} ply {ply} group {j}\n');raw.flush()
      x=e.query(b,hist,g,BUDGET);qs.append(x);emit(ledger,dict(event='query',index=i,ply=ply,group=j,**x))
     if not all(q['aligned'] for q in qs):reason='UNALIGNED';break
     best=max(q['cp']for q in qs)
     if abs(best)>180:reason='INTERMEDIATE_IMBALANCE';break
     eligible=[q for q in qs if q['cp']>=best-45 and abs(q['cp'])<=180]
     if not eligible:reason='NO_NEAR_BEST';break
     x=rng.choice(eligible);b.push_uci(x['uci']);hist.append(x['uci']);records.append(x)
     emit(ledger,dict(event='selected',index=i,ply=ply,uci=x['uci'],cp=x['cp'],best_cp=best))
     if len(hist)>=12:
      k=orbit(b)
      if hit(arr,k) or k in extras:reason='KNOWN_PATH';break
    if reason=='OK' and not sanity(b):reason='ROOT_SANITY'
    if reason=='OK':
     raw.write(f'@@ root {i}\n');raw.flush()
     final=e.query(b,hist,[],ROOT_BUDGET);emit(ledger,dict(event='root_query',index=i,**final))
     if not final['aligned'] or abs(final['cp'])>150:reason='ROOT_SCORE'
    emit(ledger,dict(event='end',index=i,gid=GID+i,seed=SEED+i,target=target,reason=reason,prefix=hist,fen=b.fen(),feature_orbit=orbit(b).hex(),own_root_cp=None if final is None else final['cp'],native_nodes_total=e.n))
    if i%100 in (0,1):print(cpu,i,e.n,reason,flush=True)
   emit(ledger,dict(event='terminal',cpu=cpu,native_nodes=e.n,queries=e.queries))
  finally:e.close()
def main():
 p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--union',type=pathlib.Path,required=True);p.add_argument('--union-sha',required=True);p.add_argument('--extra',type=pathlib.Path,required=True);p.add_argument('--extra-sha',required=True);a=p.parse_args()
 assert os.sched_getaffinity(0)=={4,5} and not a.out.exists()
 assert sha(BASE)==BASE_SHA and sha(NET)==NET_SHA and sha(a.union)==a.union_sha and sha(a.extra)==a.extra_sha
 a.out.mkdir();resources(a.out);start=time.monotonic();end=start+550
 with(a.out/'setup.json').open('x')as f:emit(f,dict(status='OWN_G3_OPENING_SOURCE_QUARANTINE_ONLY',source_sha=sha(pathlib.Path(__file__)),engine_sha=BASE_SHA,net_sha=NET_SHA,known_digest_sha=a.union_sha,extra_sha=a.extra_sha,attempts=N,seed_base=SEED,gid_base=GID,cp_gap=45,budget=BUDGET,root_budget=ROOT_BUDGET,node_cap=MAX_NATIVE,wall_cap_seconds=600,cpus=[4,5],root_plies=[16,20],root_abs_cp=150))
 ps=[mp.Process(target=worker,args=(c,i,a.out,a.union,a.extra,end))for i,c in enumerate((4,5))]
 for x in ps:x.start()
 fail=None
 try:
  while any(x.is_alive()for x in ps):
   time.sleep(.5)
   if any(x.exitcode not in (0,None)for x in ps):fail='worker failure';break
   if time.monotonic()>=end:fail='deadline';break
   resources(a.out)
 finally:
  if fail:
   for x in ps:
    if x.is_alive():x.terminate()
  for x in ps:x.join(timeout=3)
  for x in ps:
   if x.is_alive():x.kill();x.join()
 with(a.out/'terminal.json').open('x')as f:emit(f,dict(codes=[x.exitcode for x in ps],failure=fail,wall_seconds=time.monotonic()-start,files={x.name:sha(x)for x in a.out.iterdir()if x.name!='terminal.json'}))
 assert fail is None and all(x.exitcode==0 for x in ps)
if __name__=='__main__':main()

