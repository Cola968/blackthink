"""SEE timed paired broad EVAL_ONLY runner. Code-only prereg; root must explicitly lease CPUs.
Linux monotonic host clock; no clock grace, no score/claim adjudication, no substitutions.
"""
import argparse,collections,hashlib,json,math,multiprocessing as mp,os,pathlib,random,re,selectors,signal,subprocess,time
import chess
MF='e5699f170829d1e32923945f79019b50272542e7d0b96bcdc9c77cf172701cf4'
BASE='51426706edb9e3eecd1c30ac95049a6af57d49a1eb362d8b6f15792527570b7f'
CAND='2ec5b58d70077210bfa50c08bf1d79fd248de841d901c76ecf21024b3140896a'
NET='73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1'
START=5_000_000_000; INC=50_000_000; MAX_PLIES=400
TELE=re.compile(r'info string ram72 nodes (\d+) score (-?\d+) depth (\d+) completed (\S+) played (\S+) hidden (\d+)')
def req(x,m):
 if not x:raise RuntimeError(m)
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb')as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def now():return time.monotonic_ns()
def board(hist):
 b=chess.Board()
 for u in hist:b.push(b.parse_uci(u))
 req(b.is_valid(),'invalid board');return b
def score(result,cw):
 return .5 if result=='1/2-1/2'else float(result==('1-0'if cw else'0-1'))
def charge(remaining,elapsed):
 req(type(remaining)is int and type(elapsed)is int and remaining>=0 and elapsed>=0,'invalid clock')
 return None if elapsed>=remaining else remaining-elapsed+INC
def result_flag(b):
 # Proven insufficient material draw; every other flag pending independent exact referee.
 # Material sufficiency alone does not establish FIDE possible mating in every position.
 return '1/2-1/2' if b.has_insufficient_material(not b.turn) else None
class Deadline(Exception):pass
class UCI:
 def __init__(self,exe):
  self.p=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
  self.sel=selectors.DefaultSelector();self.sel.register(self.p.stdout,selectors.EVENT_READ)
  self.buf=b'';self.pending=[];self.start_ticks=int(pathlib.Path(f'/proc/{self.p.pid}/stat').read_text().rsplit(')',1)[1].split()[19])
 def write(self,cmd):
  data=cmd.encode('ascii');req(len(data)<=4096 and data.endswith(b'\n'),'command size/end')
  req(os.write(self.p.stdin.fileno(),data)==len(data),'partial UCI command')
 def until(self,check,deadline,lines,on_batch=None):
  while True:
   while self.pending:
    l,t=self.pending.pop(0)
    lines.append(l)
    if t>=deadline:raise Deadline('line not observed before deadline')
    if check(l):return l,t
   remain=deadline-now()
   if remain<=0:raise Deadline('clock/lease deadline')
   if not self.sel.select(remain/1e9):raise Deadline('clock/lease deadline')
   data=os.read(self.p.stdout.fileno(),65536);t=now()
   if not data:raise RuntimeError('engine EOF')
   self.buf+=data;ss=self.buf.split(b'\n');self.buf=ss.pop()
   req(len(self.buf)<1<<20,'unbounded UCI line')
   batch=[x.rstrip(b'\r').decode('utf-8','replace')for x in ss]
   if on_batch:on_batch(batch,t,data)
   req(not any('\ufffd'in l for l in batch),'invalid UCI UTF-8')
   self.pending.extend((x,t)for x in batch)
 def setup(self,net,global_end):
  lines=[];self.write('uci\n');self.until(lambda l:l=='uciok',min(now()+10_000_000_000,global_end),lines)
  opts=[x for x in lines if x.startswith('option name ')]
  for name in ['Threads','Hash','OwnBook','Ponder','Move Overhead','EvalMode','EvalFile']:
   req(any(x.startswith('option name '+name+' type ')for x in opts),'missing option '+name)
  cmd=''.join('setoption name '+x+'\n'for x in ['Threads value 1','Hash value 64','OwnBook value false','Ponder value false','Move Overhead value 30','EvalMode value nnue','EvalFile value '+str(net)])+'ucinewgame\nisready\n'
  self.write(cmd);self.until(lambda l:l=='readyok',min(now()+15_000_000_000,global_end),lines)
  req('info string EvalFile loaded: hidden 768'in lines and not any('EvalFile rejected'in l for l in lines),'NNUE load failed')
  return opts,lines,cmd
 def close(self):
  try:
   if self.p.poll()is None:
    try:self.write('quit\n');self.p.wait(timeout=.5)
    except Exception:self.p.kill();self.p.wait(timeout=2)
  finally:self.sel.close();self.p.stdin.close();self.p.stdout.close()
def emit(f,event):
 f.write(json.dumps(event,separators=(',',':'),sort_keys=True)+'\n');f.flush()
def check_space(out,floor):
 s=os.statvfs(out);req(s.f_bavail*s.f_frsize>=floor,'disk floor')
def game(s,i,cw,cpuslot,a,end,f):
 b=board(s['history']); req(b.fen(en_passant='fen')==s['fen']and b.outcome(claim_draw=False)is None,'frozen start')
 pair=s['id'];key=dict(pair=pair,index=i,candidate_white=cw,cpu=cpuslot)
 emit(f,dict(event='game_start',**key,utc_ns=time.time_ns(),initial_clocks_ns=[START,START]))
 engines={}
 result=None;reason='LEASE_OR_PROTOCOL';error=None
 try:
  check_space(a.out,a.floor_bytes)
  if now()>=end:raise Deadline('lease before setup')
  for arm,exe in [(True,a.candidate),(False,a.base)] if (i+int(cw))%2==0 else [(False,a.base),(True,a.candidate)]:
   e=UCI(exe);engines[arm]=e;opts,lines,setup_cmd=e.setup(a.net,end)
   req(os.sched_getaffinity(e.p.pid)=={cpuslot},'child affinity')
   emit(f,dict(event='engine_setup',**key,candidate=arm,pid=e.p.pid,proc_start_ticks=e.start_ticks,pgid=os.getpgid(e.p.pid),affinity=sorted(os.sched_getaffinity(e.p.pid)),sent_options=setup_cmd,options=opts,lines=lines))
   if len(engines)==1:refopts=opts
   else:req(opts==refopts,'different UCI option lists')
  clocks={True:START,False:START};hist=list(s['history'])
  for ply in range(MAX_PLIES):
   outcome=b.outcome(claim_draw=False)
   if outcome:result=outcome.result();reason=outcome.termination.name;break
   if now()>=end:raise Deadline('lease before move')
   check_space(a.out,a.floor_bytes)
   stm=b.turn;arm=stm==cw;e=engines[arm]
   req(os.sched_getaffinity(e.p.pid)=={cpuslot},'child affinity drift')
   pre=[clocks[True],clocks[False]]
   cmd='position startpos moves '+' '.join(hist)+'\n'+'go wtime '+str(pre[0]//1_000_000)+' btime '+str(pre[1]//1_000_000)+' winc 50 binc 50\n'
   lines=[]
   emit(f,dict(event='dispatch_intent',**key,ply=ply,candidate=arm,pre_clocks_ns=pre,command=cmd,intent_ns=now()))
   start=now();clock_end=start+clocks[stm];deadline=min(clock_end,end)
   def sample(batch,t,data):
    # Journal every observed chunk before interpretation; ordinary UTF-8 lines plus exact bytes.
    import base64
    emit(f,dict(event='search_received',**key,ply=ply,candidate=arm,observed_ns=t,lines=batch,raw_b64=base64.b64encode(data).decode('ascii')))
   try:
    e.write(cmd)
    emit(f,dict(event='dispatch_sent',**key,ply=ply,candidate=arm,start_ns=start,write_done_ns=now(),bytes=len(cmd.encode('ascii'))))
    line,observed=e.until(lambda l:l.startswith('bestmove '),deadline,lines,sample)
    dt=observed-start;left=charge(clocks[stm],dt);req(left is not None and observed<end,'late bestmove')
    parts=line.split();req(len(parts)in (2,4) and (len(parts)==2 or parts[2]=='ponder'),'bad bestmove syntax')
    move=b.parse_uci(parts[1]);req(move in b.legal_moves,'illegal bestmove')
    tels=[TELE.fullmatch(l)for l in lines if l.startswith('info string ram72 nodes ')]
    req(len(tels)==1 and tels[0] and tels[0][5]==move.uci()and int(tels[0][6])==768 and int(tels[0][1])>0,'bad telemetry')
    clocks[stm]=left
    emit(f,dict(event='move',**key,ply=ply,candidate=arm,uci=move.uci(),pre_clocks_ns=pre,post_clocks_ns=[clocks[True],clocks[False]],start_ns=start,observed_ns=observed,elapsed_ns=dt,lines=lines))
    b.push(move);hist.append(move.uci())
   except Deadline:
    t=now()
    poll=e.p.poll()
    emit(f,dict(event='deadline',**key,ply=ply,candidate=arm,pre_clocks_ns=pre,start_ns=start,observed_ns=t,clock_deadline_ns=clock_end,lease_deadline_ns=end,engine_poll=poll,lines=lines))
    if clock_end<end and t>=clock_end and poll is None:
     result=result_flag(b);reason='CLOCK_FLAG'if result is not None else'CLOCK_FLAG_PENDING_REFEREE'
    else:reason='LEASE_DEADLINE'
    break
   except BaseException as x:
    emit(f,dict(event='search_fault',**key,ply=ply,candidate=arm,pre_clocks_ns=pre,start_ns=start,observed_ns=now(),lines=lines,error=repr(x)))
    raise
  else:
   outcome=b.outcome(claim_draw=False)
   if outcome:result=outcome.result();reason=outcome.termination.name
   else:reason='PLY_CAP'
 except Deadline as x:reason='LEASE_DEADLINE';error=str(x)
 except Exception as x:reason='INFRA_OR_PROTOCOL';error=repr(x)
 finally:
  for e in engines.values():
   try:e.close()
   except Exception as x:result=None;reason='INFRA_OR_PROTOCOL';error=repr(x)
 emit(f,dict(event='game_end',**key,result=result,reason=reason,error=error,candidate_score=None if result is None else score(result,cw),utc_ns=time.time_ns()))
 return reason
def worker(slot,cpu,starts,a,end):
 os.setsid();os.sched_setaffinity(0,{cpu});req(os.sched_getaffinity(0)=={cpu},'worker affinity')
 with (a.out/f'lane-{slot}.jsonl').open('x')as f:
  emit(f,dict(event='worker_start',slot=slot,cpu=cpu,pid=os.getpid(),pgid=os.getpgrp(),lease_end_ns=end))
  for i,s in enumerate(starts):
   if i%len(a.cpus)!=slot:continue
   if now()>=end:break
   for cw in (True,False)if (i//len(a.cpus)+slot)%2==0 else(False,True):
    if now()>=end:break
    reason=game(s,i,cw,cpu,a,end,f)
    if reason=='INFRA_OR_PROTOCOL':raise RuntimeError('lane stopped after protocol/infra fault')
  emit(f,dict(event='worker_end',slot=slot,cpu=cpu,utc_ns=time.time_ns()))
def load_manifest(p):
 req(sha(p)==MF,'manifest pin')
 m=json.loads(p.read_text());req(m['schema']=='SEE_TIMED_BROAD_V1' and m['pairs']==200 and m['tc']=='5+0.05' and len(m['starts'])==200,'manifest schema')
 req(len({s['id']for s in m['starts']})==200 and len({s['feature_orbit']for s in m['starts']})==200,'duplicate roots')
 req(collections.Counter(s['source_budget']for s in m['starts'])=={10000:100,20000:100},'source balance')
 for s in m['starts']:req(board(s['history']).fen(en_passant='fen')==s['fen'],'history/FEN mismatch')
 return m
def main():
 p=argparse.ArgumentParser()
 for k in ('manifest','base','candidate','net','out'):p.add_argument('--'+k,type=pathlib.Path,required=True)
 p.add_argument('--cpus',type=lambda x:tuple(map(int,x.split(','))),required=True);p.add_argument('--monitor-cpu',type=int,required=True)
 p.add_argument('--seconds',type=int,required=True);p.add_argument('--floor-bytes',type=int,required=True);p.add_argument('--lease-id',required=True)
 a=p.parse_args();available=os.sched_getaffinity(0)
 req(4<=len(a.cpus)<=6 and len(set(a.cpus))==len(a.cpus) and set(a.cpus)|{a.monitor_cpu}<=available and a.monitor_cpu not in a.cpus,'CPU lease')
 req(0<a.seconds<=4200 and a.floor_bytes>=2_960_000_000 and a.lease_id.strip(),'lease cap')
 for path,pin in [(a.base,BASE),(a.candidate,CAND),(a.net,NET)]:req(sha(path)==pin,'binary/net pin')
 for k in ('manifest','base','candidate','net','out'):setattr(a,k,getattr(a,k).resolve())
 m=load_manifest(a.manifest);a.out.mkdir(exist_ok=False);check_space(a.out,a.floor_bytes)
 os.sched_setaffinity(0,{a.monitor_cpu})
 end=now()+a.seconds*1_000_000_000
 setup=dict(scope='EVAL_ONLY',lease_id=a.lease_id,manifest_sha=MF,base_sha=BASE,candidate_sha=CAND,net_sha=NET,runner_sha=sha(__file__),cpus=a.cpus,monitor_cpu=a.monitor_cpu,lease_end_monotonic_ns=end,start_utc_ns=time.time_ns(),seconds=a.seconds,floor_bytes=a.floor_bytes,tc='5+0.05',pairs=200,color_order='alternating within each pinned lane by local pair index plus lane parity',claim_policy='natural outcome only; strict host clock; no score adjudication')
 (a.out/'setup.json').write_text(json.dumps(setup,indent=2,sort_keys=True)+'\n')
 ctx=mp.get_context('fork');procs=[]
 def terminate(signum,frame):raise SystemExit(128+signum)
 signal.signal(signal.SIGTERM,terminate)
 try:
  for slot,cpu in enumerate(a.cpus):
   q=ctx.Process(target=worker,args=(slot,cpu,m['starts'],a,end));q.start();procs.append(q)
  while any(q.is_alive()for q in procs)and now()<end:time.sleep(.1)
 finally:
  for q in procs:
   if q.is_alive():
    try:os.killpg(q.pid,signal.SIGTERM)
    except ProcessLookupError:q.terminate()
  for q in procs:q.join(timeout=2)
  for q in procs:
   if q.is_alive():
    try:os.killpg(q.pid,signal.SIGKILL)
    except ProcessLookupError:q.kill()
    q.join(timeout=2)
  # No process group may remain after the worker exit.
  forced_groups=[]
  for q in procs:
   try:os.killpg(q.pid,0);forced_groups.append(q.pid);os.killpg(q.pid,signal.SIGKILL)
   except ProcessLookupError:pass
  if forced_groups:time.sleep(.2)
  survivors=[]
  for q in procs:
   try:os.killpg(q.pid,0);survivors.append(q.pid)
   except ProcessLookupError:pass
  receipt=dict(setup_sha=sha(a.out/'setup.json'),worker_exitcodes=[q.exitcode for q in procs],surviving_groups=survivors,forced_groups=forced_groups,ledger_sha={p.name:sha(p)for p in sorted(a.out.glob('lane-*.jsonl'))},end_utc_ns=time.time_ns(),pins_unchanged=all(sha(p)==h for p,h in [(a.base,BASE),(a.candidate,CAND),(a.net,NET),(a.manifest,MF)]))
  (a.out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
 req(not survivors and not forced_groups and len(procs)==len(a.cpus) and receipt['pins_unchanged'] and all(q.exitcode==0 for q in procs),'unclean runner termination')
if __name__=='__main__':main()

