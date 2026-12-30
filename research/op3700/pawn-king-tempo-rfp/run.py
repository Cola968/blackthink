import argparse,collections,hashlib,json,multiprocessing as mp,os,pathlib,random,selectors,signal,subprocess,sys,time,statistics,shutil
import chess,chess.syzygy,numpy as np
from verify_night_selfplay import orbit,sha
D=pathlib.Path('blackthink-audit/ram72/endgame/pawn-king-tempo-rfp-20261230').resolve();N=D.parent.parent/'night';H=N/'handover-g3';BASE=H/'build/blackthink-ram72';NET=H/'g3-e04.bnn';CAND=D/'engine'
UNION=N/'g4-known-union-post-generated-smoke-20261230/known-all-digests.u64';U_SHA='0c9a906f11b848dadba2169a87936e8e96871dfec1f58071561cdbf532aa7720'
OPUS=N/'opus-tierDE-20261230/diagnosis-roots.u64';O_SHA='e6c5591664c25671a1433f4320698e716420e6b4761b3c4e0ef608aef06b7dab'
PREV=D.parent/'root-depth-stability-20261230/audit/eval-only-orbits.hex';PREV_SHA='e189316d1564c573fc981a1fa58e3c41b5e5328b32ff7c43b870a0bec1a34b7d'
TB=D.parent/'op3700-200/tb';BASE_SHA='2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa';NET_SHA='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
SEED=202612309940000000;ATTEMPTS=20000;R=D/'run'
def emit(f,x):f.write(json.dumps(x,separators=(',',':'),sort_keys=True)+'\n');f.flush()
def digest(k):return int.from_bytes(hashlib.sha256(k).digest()[:8],'little')
def hit(arr,key):
 d=digest(key);i=int(np.searchsorted(arr,np.uint64(d)));return i<len(arr)and int(arr[i])==d
def protect(keys,b):
 k=orbit(b).hex()
 if k not in keys[0]:keys[0].add(k);keys[1].write(k+'\n');keys[1].flush()
def wdl(tb,b):
 w=tb.probe_wdl(b)
 if w not in (-2,0,2):return None
 if w!=0 and abs(tb.probe_dtz(b))+b.halfmove_clock>=100:return None
 return w
def witness(tb,b):
 w=wdl(tb,b)
 if w is None or b.is_check():return w,None
 q=b.copy();q.push(chess.Move.null());v=wdl(tb,q)
 return w,None if v is None else -v
def source():
 rng=random.Random(SEED);arr=np.memmap(UNION,dtype='<u8',mode='r');op=np.memmap(OPUS,dtype='<u8',mode='r');prev=set(PREV.read_text().splitlines());groups=collections.defaultdict(list);seen=set();legal=0
 with chess.syzygy.open_tablebase(str(TB))as tb,(R/'source.jsonl').open('x')as ledger,(R/'source.hex').open('x')as k:
  keys=set(),k
  for i in range(ATTEMPTS):
   file=rng.randrange(8);rank=rng.randrange(1,6);wp=chess.square(file,rank);bp=wp+8
   nearby=[sq for sq in chess.SQUARES if chess.square_distance(sq,wp)<=3 or chess.square_distance(sq,bp)<=3]
   wk,bk=rng.sample(nearby,2)
   if wk in (wp,bp)or bk in(wp,bp):continue
   b=chess.Board(None);b.set_piece_at(wp,chess.Piece(chess.PAWN,True));b.set_piece_at(bp,chess.Piece(chess.PAWN,False));b.set_piece_at(wk,chess.Piece(chess.KING,True));b.set_piece_at(bk,chess.Piece(chess.KING,False));b.turn=bool(i%2)
   if not b.is_valid()or b.is_check()or b.outcome(claim_draw=False):continue
   legal+=1;protect(keys,b);key=orbit(b)
   if hit(arr,key)or hit(op,key)or key.hex()in prev:emit(ledger,dict(index=i,fen=b.fen(),reason='PROTECTED'));continue
   if key in seen:emit(ledger,dict(index=i,fen=b.fen(),reason='DUPLICATE'));continue
   if any(b.piece_type_at(m.from_square)==chess.PAWN for m in b.legal_moves):emit(ledger,dict(index=i,fen=b.fen(),reason='PAWN_TEMPO'));continue
   w,p=witness(tb,b)
   if w!=0 or p not in (-2,0,2):emit(ledger,dict(index=i,fen=b.fen(),reason='NOT_WDL_DRAW_OR_AMBIGUOUS',wdl=w,pass_wdl=p));continue
   vals={}
   for m in list(b.legal_moves):
    q=b.copy();q.push(m);v=wdl(tb,q);vals[m.uci()]=None if v is None else -v
   if None in vals.values()or max(vals.values())!=0 or min(vals.values())!=-2:emit(ledger,dict(index=i,fen=b.fen(),reason='NO_CHOICE',wdl=w,pass_wdl=p));continue
   group=('zug'if p>w else 'control',b.turn)
   if len(groups[group])>=12:emit(ledger,dict(index=i,fen=b.fen(),reason='STRATUM_FULL'));continue
   r=dict(index=i,fen=b.fen(),feature_orbit=key.hex(),group=group[0],turn=b.turn,wdl=w,pass_wdl=p,move_wdl=vals);groups[group].append(r);seen.add(key);emit(ledger,dict(reason='SELECTED',**r))
   if sum(map(len,groups.values()))==48:break
  emit(ledger,dict(event='terminal',legal_attempts=legal,final_index=i,groups={str(x):len(v)for x,v in groups.items()}))
 rows=sorted([r for rr in groups.values()for r in rr],key=lambda x:x['index']);assert len(rows)==48,{str(k):len(v)for k,v in groups.items()}
 (R/'manifest.json').write_text(json.dumps(rows,sort_keys=True)+'\n')
 print('SOURCE',len(rows),legal,sha(R/'manifest.json'),flush=True)
 return rows
class Engine:
 def __init__(self,arm,raw,end,keys):
  self.arm=arm;self.raw=raw;self.end=end;self.keys=keys;self.n=0;self.buf=b'';self.pending=[]
  self.p=subprocess.Popen([str(BASE if arm=='original'else CAND)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ)
  try:
   self.send('uci');ls=self.until('uciok')
   if arm!='original':
    assert 'option name PawnKingRfp type spin default 0 min 0 max 1'in ls and 'option name PawnKingRfpDiag type spin default 0 min 0 max 1'in ls
    self.send('setoption name PawnKingRfp value '+str(int(arm=='on')));self.send('setoption name PawnKingRfpDiag value 1')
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
  self.send('ucinewgame');self.send('position fen '+b.fen());self.send('go nodes '+str(n)+(' searchmoves '+forced if forced else''))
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
   if l.startswith('info string PKRFP '):rds.append(l)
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
def worker(cpu,slot,end,phase,rows):
 os.sched_setaffinity(0,{cpu});assert os.sched_getaffinity(0)=={cpu}
 def stop(*x):raise KeyboardInterrupt('worker stop')
 signal.signal(signal.SIGTERM,stop)
 with(R/f'{phase}-{cpu}.raw').open('x')as raw,(R/f'{phase}-{cpu}.jsonl').open('x')as ledger,(R/f'{phase}-{cpu}.hex').open('x')as k:
  keys=set(),k;eng={}
  try:
   arms=['original','off']if phase=='A'else ['on']
   for arm in arms:eng[arm]=Engine(arm,raw,end,keys)
   for i,r in enumerate(rows):
    if i%2!=slot:continue
    resources();b=chess.Board(r['fen']);out={}
    for n in (20000,100000):
     for a in (arms if i//2%2==0 else arms[::-1]):
      raw.write(f'@@ {phase} {i} {n} {a}\n');raw.flush();out[f'{a}-{n}']=eng[a].query(b,[],n)
     if phase=='A':
      assert all(out[f'original-{n}'][z]==out[f'off-{n}'][z]for z in('fields','complete','bestmove')),(i,n,'parity')
    if phase=='A':
     raw.write(f'@@ reference {i}\n');raw.flush();out['reference']=eng['original'].query(b,[],300000)
    emit(ledger,dict(event='row',index=i,arms=out))
   emit(ledger,dict(event='terminal',nodes=sum(e.n for e in eng.values()),cpu=cpu))
  finally:
   for e in eng.values():e.close()
def launch(end,*args):
 ps=[mp.Process(target=worker,args=(c,i,end,*args))for i,c in enumerate((4,5))]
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
def causal(rows,records,arm,phase):
 counts=collections.Counter();false_keys=set();false_roots=set();false_witness=set();witness_roots=set()
 with chess.syzygy.open_tablebase(str(TB))as tb,(R/f'{phase}-events.hex').open('x')as f,(R/f'{phase}-events.jsonl').open('x')as log:
  keys=set(),f
  for r in records:
   i=r['index'];root=chess.Board(rows[i]['fen'])
   for budget in (20000,100000):
    for line in r['arms'][f'{arm}-{budget}']['rds']:
     a,path=line.split(' | ');z=a.split();ply,depth,beta,ev,ret,applied=map(int,z[3:9]);b=chess.Board(' '.join(z[9:]));moves=path.split(',');assert len(moves)==ply;counts['events']+=1;protect(keys,b);q=root.copy()
     for u in moves:
      if u=='0000':q.push(chess.Move.null())
      else:q.push(q.parse_uci(u))
      protect(keys,q)
     assert q.board_fen()==b.board_fen() and q.turn==b.turn and q.castling_rights==b.castling_rights and q.fen(en_passant='legal').split()[3]==b.fen(en_passant='legal').split()[3]
     assert b.is_valid()and not b.is_check()and all(p.piece_type in (chess.KING,chess.PAWN)for p in b.piece_map().values())and not any(b.piece_type_at(m.from_square)==chess.PAWN for m in b.legal_moves)and b.legal_moves.count()>0
     w,p=witness(tb,b);is_false='0000'not in moves and q.halfmove_clock==b.halfmove_clock and beta>0 and w is not None and w<=0
     k=orbit(b).hex()
     if is_false:
      false_keys.add(k);false_roots.add(i);counts['false_favorable']+=1
      if p is not None and p>w:false_witness.add(k);witness_roots.add(i);counts['hypothetical_pass_improves']+=1
     emit(log,dict(index=i,budget=budget,fen=b.fen(),path=moves,depth=depth,beta=beta,eval=ev,returned=ret,applied=applied,wdl=w,hypothetical_pass_wdl=p,false_favorable=is_false))
 return dict(counts,distinct_false=len(false_keys),false_roots=len(false_roots),distinct_pass_witness=len(false_witness),pass_witness_roots=len(witness_roots))
def main():
 assert os.sched_getaffinity(0)=={4,5} and not R.exists()
 assert sha(BASE)==BASE_SHA and sha(NET)==NET_SHA and sha(UNION)==U_SHA and sha(OPUS)==O_SHA and sha(PREV)==PREV_SHA
 R.mkdir();start=time.monotonic();end=start+520
 with(R/'setup.json').open('x')as f:emit(f,dict(source_sha=sha(pathlib.Path(__file__)),candidate_sha=sha(CAND),baseline_sha=BASE_SHA,net_sha=NET_SHA,known_union=U_SHA,prior_eval=PREV_SHA,opus=O_SHA,seed=SEED,attempt_cap=ATTEMPTS,cap=50000000,tb_pins={x.name:sha(x)for x in TB.glob('*.rtb*')},gate='48 own blocked same-file pawn roots, 12 each (zug/normal, white/black); draw WDL0 with at least one losing/one drawing move. Cursed/blessed/DTZ unsettled excluded; pass WDL hypothetical. A exact OFF parity 96 searches; ≥20 distinct false favorable RFP events and ≥8 roots plus ≥1 actual pass witness; ON only then. B 100k target net WDL-optimal gain≥3, controls no harm, target ≤1 harm, total 20k net≥0, no mate loss. No Elo.'))
 rows=source();launch(end,'A',rows);a,na=collect('A');assert len(a)==48;aa=causal(rows,a,'off','A');aa['native_nodes']=na;aa['parity']=96;aa['pass']=aa['distinct_false']>=20 and aa['false_roots']>=8 and aa['distinct_pass_witness']>=1
 (R/'A-result.json').write_text(json.dumps(aa,sort_keys=True)+'\n');print('A',aa,flush=True)
 if not aa['pass']:return
 launch(end,'B',rows);b,nb=collect('B');assert len(b)==48 and na+nb<=50000000;bb=causal(rows,b,'on','B');amap={x['index']:x['arms']for x in a};out={}
 for budget in (20000,100000):
  c=collections.Counter()
  for r in b:
   i=r['index'];src=rows[i];off=amap[i][f'off-{budget}'];on=r['arms'][f'on-{budget}'];w=src['move_wdl'];group=src['group'];old=w[off['bestmove']];new=w[on['bestmove']]
   c[group+'_old_optimal']+=old==0;c[group+'_new_optimal']+=new==0
   c[group+'_gain']+=new>old;c[group+'_harm']+=new<old
   c[group+'_agree_ref_off']+=off['bestmove']==amap[i]['reference']['bestmove'];c[group+'_agree_ref_on']+=on['bestmove']==amap[i]['reference']['bestmove']
   if int(off['fields']['score'])>=31744 and int(on['fields']['score'])<31744:c['mate_loss']+=1
  out[str(budget)]=dict(c)
 c=out['100000'];d=out['20000'];g=lambda x,k:x.get(k,0)
 result=dict(status='COMPLETE',phase_A=aa,phase_B=bb,native_nodes=na+nb,tab=out)
 result['pass']=g(c,'zug_gain')-g(c,'zug_harm')>=3 and g(c,'control_harm')==0 and g(c,'zug_harm')<=1 and g(d,'zug_gain')+g(d,'control_gain')-g(d,'zug_harm')-g(d,'control_harm')>=0 and g(c,'mate_loss')+g(d,'mate_loss')==0
 (R/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print('FINAL',result,flush=True)
if __name__=='__main__':main()

