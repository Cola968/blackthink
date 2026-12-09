"""Own fixed node-paired matches. No adjudication. Parallel independent core lanes."""
import multiprocessing as mp,os,json,sys,time,hashlib,fcntl,platform,signal,math
from pathlib import Path
from match_v17_fixed import Engine,Pipe,root,paths,options
from match_v17_clock import Engine as ClockEngine, paths as clock_paths, options as clock_options
variants={'base':{'BadCapLMR':0}}
# Optional additional variant in CLI via JSON.
if os.getenv('V18_EXTRA'):variants.update(json.loads(os.environ['V18_EXTRA']))
for k,v in variants.items():
 paths['V18-'+k]=clock_paths['V18-'+k]=json.loads(os.getenv('V18_PATHS','{}')).get(k,os.getenv('V18_BINARY','v18search/blackthink'));options['V18-'+k]=clock_options['V18-'+k]=v
fens=(root/'openings_v17.fen').read_text().splitlines()
def go(e,fen,moves,budget,mode):
 e.send('position fen '+fen+(' moves '+' '.join(moves) if moves else ''));e.send('go '+mode+' '+str(budget))
 while True:
  l=e.read()
  if l.startswith('bestmove'):return l.split()[1]
def pair(args):
 name,i,fen,budget,mode=args; candidate='V18-'+name; baseline='V18-base';res=[]
 for swap in [False,True]:
  cls=ClockEngine if mode=='clock' else Engine
  es=[cls(candidate if not swap else baseline),cls(baseline if not swap else candidate)]
  r=Pipe(root/'referee');moves=[];result='*';reason='ply cap, unadjudicated'
  try:
   r.send('fen '+fen);state=r.read();side=0 if fen.split()[1]=='w' else 1
   clocks=[float(budget),float(budget)];inc=int(os.getenv('BT_INCREMENT_MS','30'));times={candidate:[],baseline:[]}
   for ply in range(260):
    j=(ply+side)%2;t=time.monotonic()
    if mode=='clock':
     m,_,_=es[j].move(fen,moves,clocks,inc)
    else: m=go(es[j],fen,moves,budget,mode)
    dt=(time.monotonic()-t)*1000;times[es[j].kind].append(dt)
    if mode=='clock':
     clocks[j]-=dt
     if clocks[j]<=0:
      result='0-1' if j==0 else '1-0';reason='flag (wall clock)';break
     clocks[j]+=inc
    r.send('move '+m);state=r.read()
    assert state!='illegal',(i,m,moves)
    moves.append(m);result=state.split()[0]
    if result!='*':reason='referee terminal';break
   white=es[0].kind;black=es[1].kind
   score=None if result=='*' else (0.5 if result=='1/2-1/2' else float((result=='1-0' and white==candidate) or (result=='0-1' and black==candidate)))
   res.append({'pair':i,'fen':fen,'white':white,'black':black,'result':result,'candidate_score':score,'reason':reason,'plies':len(moves),'moves':moves,'last_state':state,'timing_ms':times,**({'end_clocks_ms':clocks} if mode=='clock' else {})})
  finally:
   for e in es:e.close()
   r.close()
 return name,res
def timed_pair(args):
 # An engine that stops answering is a failed campaign, not an invented game result.
 _,_,_,budget,mode=args
 seconds=max(120,math.ceil(4*(2*budget+260*int(os.getenv('BT_INCREMENT_MS','30')))/1000+60)) if mode=='clock' else 600
 def timeout(signum,frame):raise TimeoutError('Pair exceeded watchdog limit')
 signal.signal(signal.SIGALRM,timeout);signal.alarm(seconds)
 try:return pair(args)
 finally:signal.alarm(0)

def init(cores):
 os.sched_setaffinity(0,{cores[(mp.current_process()._identity[0]-1)%len(cores)]})
def sha(p):
 return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def validate_checkpoint(doc, manifest, name, start, npairs):
 if doc.get('manifest')!=manifest: raise ValueError('Checkpoint manifest differs; do not combine runs')
 completed=set()
 games=doc.get('games',[])
 for row in games:
  i=row['pair']
  if i not in range(start,start+npairs) or row['fen']!=fens[i]: raise ValueError('Unexpected opening')
  if row['white'] not in ('V18-'+name,'V18-base') or row['black'] not in ('V18-'+name,'V18-base') or row['white']==row['black']: raise ValueError('Invalid colors')
  k=(i,row['white'])
  if k in completed:raise ValueError('Duplicate game')
  completed.add(k)
 for i,_ in completed:
  if (i,'V18-'+name) not in completed or (i,'V18-base') not in completed: raise ValueError('Partial color pair')
 return {i for i,_ in completed}

def atomic_json(path,doc):
 tmp=path.with_suffix('.tmp')
 with tmp.open('w') as f:
  json.dump(doc,f,indent=2);f.flush();os.fsync(f.fileno())
 os.replace(tmp,path)
 fd=os.open(path.parent,os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)

def run():
 net=Path(os.environ['BT_NET']).resolve()
 expected=os.environ['BT_NET_SHA256'].lower()
 if sha(net)!=expected: raise SystemExit('Wrong network hash')
 tag,mode,budget,start,npairs,*names=sys.argv[1:];budget,start,npairs=map(int,(budget,start,npairs))
 import re
 if not re.fullmatch(r'[A-Za-z0-9_-]+',tag) or not names or len(set(names))!=len(names) or any(not re.fullmatch(r'[A-Za-z0-9_-]+',n) or n not in variants or n=='base' for n in names):raise SystemExit('Invalid tag or candidate')
 if mode not in ('clock','nodes') or budget<=0 or start<0 or npairs<=0 or start+npairs>len(fens):raise SystemExit('Invalid test parameters')
 cores=sorted(os.sched_getaffinity(0));cores=cores[:max(1,min(8,int(os.getenv('BT_WORKERS','8'))))]
 cpumodel=next((x.split(':',1)[1].strip() for x in Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('model name')),platform.machine())
 increment=int(os.getenv('BT_INCREMENT_MS','30'))
 if increment<0:raise SystemExit('Invalid increment')
 shared={'protocol':'v18-pairs-v1','net_sha256':expected,'opening_sha256':sha(root/'openings_v17.fen'),'referee_sha256':sha(root/'referee'),'runner_sha256':sha(__file__),'fixed_runner_sha256':sha(root/'match_v17_fixed.py'),'clock_runner_sha256':sha(root/'match_v17_clock.py'),'mode':mode,'budget':budget,'increment_ms':increment if mode=='clock' else None,'start':start,'pairs':npairs,'cpu_model':cpumodel,'cores':cores,'hash_mb':16,'ply_cap':260,'baseline_params':variants['base'],'baseline_binary_sha256':sha(root/paths['V18-base'])}
 manifests={n:dict(shared,params=variants[n],candidate_binary_sha256=sha(root/paths['V18-'+n])) for n in names}
 files={n:root/('V18-'+n+'-vs-V18-base-'+tag+'.json') for n in names}
 docs={}; completed={}
 for n in names:
  if files[n].exists():
   if os.getenv('BT_RESUME')!='1':raise SystemExit('Output exists; set BT_RESUME=1 to continue exact campaign')
   docs[n]=json.loads(files[n].read_text())
   completed[n]=validate_checkpoint(docs[n],manifests[n],n,start,npairs)
  else:
   docs[n]={'candidate':'V18-'+n,'baseline':'V18-base','params':variants[n],'baseline_params':variants['base'],'budget':budget,'mode':mode,'increment_ms':shared['increment_ms'],'net_sha256':expected,'hash_mb':16,'ply_cap':260,'manifest':manifests[n],'games':[]}
   completed[n]=set()
 jobs=[(n,i,fens[i],budget,mode) for i in range(start,start+npairs) for n in names if i not in completed[n]]
 print('Remaining color pairs:',len(jobs),flush=True)
 if not jobs:return
 with mp.Pool(len(cores),initializer=init,initargs=(cores,)) as pool:
  for name,rows in pool.imap_unordered(timed_pair,jobs):
   doc=docs[name];doc['games']+=rows
   doc['games'].sort(key=lambda x:(x['pair'],x['white']))
   completed[name]=validate_checkpoint(doc,manifests[name],name,start,npairs)
   atomic_json(files[name],doc)
   print(name,len(doc['games']),[(r['pair'],r['candidate_score']) for r in rows],flush=True)

if __name__=='__main__':
 # One writer per experiment tag. A dead worker releases its OS lock.
 tag=sys.argv[1]
 import re
 if not re.fullmatch(r'[A-Za-z0-9_-]+',tag):raise SystemExit('Invalid tag')
 with (root/('V18-'+tag+'.lock')).open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  run()
