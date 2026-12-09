"""Own fixed node-paired matches. No adjudication. Parallel independent core lanes."""
import multiprocessing as mp,os,json,sys,time,hashlib
from pathlib import Path
from match_v17_fixed import Engine,Pipe,root,paths,options
from match_v17_clock import Engine as ClockEngine, paths as clock_paths, options as clock_options
variants={'base':{'BadCapLMR':1},'speed':{'BadCapLMR':1}}
# Optional additional variant in CLI via JSON.
if os.getenv('V17_EXTRA'):variants.update(json.loads(os.environ['V17_EXTRA']))
for k,v in variants.items():
 paths['V17-'+k]=clock_paths['V17-'+k]=json.loads(os.getenv('V17_PATHS','{}')).get(k,os.getenv('V17_BINARY','v17search/blackthink'));options['V17-'+k]=clock_options['V17-'+k]=v
fens=(root/'openings_v17.fen').read_text().splitlines()
def go(e,fen,moves,budget,mode):
 e.send('position fen '+fen+(' moves '+' '.join(moves) if moves else ''));e.send('go '+mode+' '+str(budget))
 while True:
  l=e.read()
  if l.startswith('bestmove'):return l.split()[1]
def pair(args):
 name,i,fen,budget,mode=args; candidate='V17-'+name; baseline='V17-base';res=[]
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
def init(cores):
 os.sched_setaffinity(0,{cores[(mp.current_process()._identity[0]-1)%len(cores)]})
if __name__=='__main__':
 net=Path(os.getenv('BT_NET',str(root/'N2.bnn'))).resolve()
 expected=os.getenv('BT_NET_SHA256','9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22').lower()
 if hashlib.sha256(net.read_bytes()).hexdigest()!=expected: raise SystemExit('Wrong network hash')
 tag,mode,budget,start,npairs,*names=sys.argv[1:];budget,start,npairs=map(int,(budget,start,npairs))
 cores=sorted(os.sched_getaffinity(0));cores=cores[:max(1,min(8,int(os.getenv('BT_WORKERS','8'))))]
 for n in names:
  if n not in variants: raise SystemExit('Unknown variant '+n)
  if (root/('V17-'+n+'-vs-V17-base-'+tag+'.json')).exists(): raise SystemExit('Output exists; choose a fresh tag')
 if start<0 or npairs<=0 or start+npairs>len(fens): raise SystemExit('Opening range out of bounds')
 games={n:[] for n in names}
 jobs=[(n,i,fens[i],budget,mode) for i in range(start,start+npairs) for n in names]
 with mp.Pool(len(cores),initializer=init,initargs=(cores,)) as pool:
  for name,rows in pool.imap_unordered(pair,jobs):
   games[name]+=rows; g=games[name]
   print(name,len(g),[(r['pair'],r['candidate_score']) for r in rows],flush=True)
   p=root/('V17-'+name+'-vs-V17-base-'+tag+'.json')
   tmp=p.with_suffix('.tmp')
   tmp.write_text(json.dumps({'candidate':'V17-'+name,'baseline':'V17-base','params':variants[name],'baseline_params':variants['base'],'budget':budget,'mode':mode,**({'increment_ms':int(os.getenv('BT_INCREMENT_MS','30'))} if mode=='clock' else {}),'net_sha256':expected,'hash_mb':16,'ply_cap':260,'games':sorted(g,key=lambda x:(x['pair'],x['white']))},indent=2));tmp.replace(p)
