#!/usr/bin/env python3
"""All jobs on the rented machine (standard library only). Everything runs from the package folder; results go to ./results, finished files to ./finished.
server.py check                                   files, node counts and generator rows equal to the reference from the owner's PC
server.py selftest  [--games 2000]                engine against itself at 5+0.05: expects 0 Elo and no time losses
server.py match NAME 'A=B' options for side A     e.g. match prunered PruneRed=1 --games 8000 --seed 9801
server.py spsa NAME ITERATIONS [only=..|skip=..]  tuning at 3+0.03 on the real cores; the state file resumes after an interruption
server.py data MINUTES [--arms R,T] [--segment 10]  R = regular production, T = Turbo 60 candidate (own locked folder), equal CPU time
Timed games use one thread per real core and leave two cores free. Never run two jobs at once."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys,time
from pathlib import Path
import bench
P=Path(__file__).resolve().parent; os.chdir(P); os.environ['BT_SHARED_NET']='1'; os.environ['LC_ALL']='C'; NET=str(P/'net.bnn'); R=P/'results'; F=P/'finished'; R.mkdir(exist_ok=True); F.mkdir(exist_ok=True)
sha=lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
def groups(): ok=os.sched_getaffinity(0) if hasattr(os,'sched_getaffinity') else None; return bench.topology(allowed=ok)
def real(): return [k[0] for g in groups() for k in g['cores']]
def limits(): import resource; resource.setrlimit(resource.RLIMIT_STACK,(64<<20,resource.getrlimit(resource.RLIMIT_STACK)[1])); h=resource.getrlimit(resource.RLIMIT_NOFILE)[1]; resource.setrlimit(resource.RLIMIT_NOFILE,(h,h))
def nodes(): s=subprocess.run([str(P/'engine')],input=f'setoption name EvalFile value {NET}\nbench 18\nquit\n',capture_output=True,text=True).stdout; return re.findall(r'(?:nodes|Nodes:?) (\d+)',s)
def genrows(d,exe=None):
    shutil.rmtree(d,ignore_errors=True); Path(d).mkdir(parents=True); e={**{k:v for k,v in os.environ.items() if not k.startswith('GEN_')},**dict(GEN_SEED='47110000000',GEN_SOFT='3000',GEN_WPCT='62',GEN_TREE='12',GEN_FULL='10',GEN_STARTS=str(P/'starts.btd'))}
    subprocess.run([str(exe or P/'gen'),NET,str(P/'exclude.hex'),str(d),'24000','1','0.002'],check=True,capture_output=True,env=e); h=hashlib.sha256()
    for f in sorted(Path(d).glob('*.b??')): h.update(f.name.encode()+f.read_bytes())
    return h.hexdigest()
def check():
    X=json.load(open('expected.json')); ok=True
    for l in open('SHA256SUMS'): h,n=l.split(None,1); n=n.strip().lstrip('*'); g=sha(n)==h; ok&=g; print('file',n,'ok' if g else 'WRONG')
    a=nodes(); g=a==X['nodes']; ok&=g; print('engine: node counts','equal to the PC' if g else f'DIFFERENT {a}'); b=genrows(R/'check')==X['rows']; ok&=b; print('generator: rows','equal to the PC' if b else 'DIFFERENT'); shutil.rmtree(R/'check'); print('ALL OK' if ok else 'STOP: do not use this machine'); return ok
def match(name,opts,games,seed,sprt=None):
    c=real(); n=max(1,len(c)-2); d=R/name; d.mkdir(exist_ok=True); cfg=d/'config.json'
    if cfg.exists(): cmd=['./fastchess','-config',f'file={cfg}',f'outname={cfg}','stats=true']
    else:
        cmd=['./fastchess']
        for s,o in (('A',opts),('B',[])): cmd+=['-engine',f'cmd={P}/engine',f'name={s}',f'option.EvalFile={NET}']+[f'option.{x}' for x in o]
        cmd+=['-each','proto=uci','option.Hash=64','option.Threads=1','tc=5+0.05','timemargin=20','-openings','file=book.epd','format=epd','order=random','-srand',str(seed),'-games','2','-rounds',str(games//2),'-repeat','-recover','-concurrency',str(n),
              '-draw','movenumber=34','movecount=8','score=8','-resign','movecount=3','score=600','twosided=true','-ratinginterval','500','-scoreinterval','2000','-report','penta=true','-pgnout',f'file={d}/games.pgn','notation=uci','nodes=true','-config',f'outname={cfg}','-autosaveinterval','50']+(['-sprt',f'elo0={sprt[0]}',f'elo1={sprt[1]}','alpha=0.05','beta=0.05','model=logistic'] if sprt else [])
    t=time.time(); out=open(d/'out.log','a'); q=subprocess.run(['taskset','-c',','.join(map(str,c))]+cmd,stdout=out,stderr=subprocess.STDOUT); s=(d/'out.log').read_text(errors='replace'); bad=len(re.findall(r'loses on time|disconnect|illegal|forfeit',s)); L=[l.strip() for l in s.splitlines() if re.match(r'\s*(Elo:|Games:|Ptnml|LLR)',l)][-4:]
    r=dict(name=name,options=opts,concurrency=n,rc=q.returncode,minutes=round((time.time()-t)/60,1),problems=bad,result=L); (d/'result.json').write_text(json.dumps(r,indent=1)); print(json.dumps(r,indent=1)); return r
def spsa(name,it,extra):
    c=real(); n=max(1,len(c)-2); f=R/f'{name}.txt'; print('threads',n,'state',f,flush=True); return subprocess.run(['taskset','-c',','.join(map(str,c)),'./spsa',NET,'book.epd',str(f),str(it),str(n),'3000','30',*extra]).returncode
ARMS=dict(R=dict(folder='regular-soft3000',env=dict(GEN_SOFT='3000')),T=dict(folder='turbo60-gesperrt/hybrid2000',env=dict(GEN_SOFT='2000',GEN_CAP='4000',GEN_GUARD='2')))
def data(minutes,arms,seg):
    """every L3 group is one process; neighbouring groups get different arms and swap after every segment, so all arms get the same cores for the same time"""
    G=[[x for k in g['cores'] for x in k] for g in groups()]; end=time.time()+minutes*60; s=int(time.time())%1000000; i=0
    while time.time()+seg*60<=end+30:
        run=[]
        for k,c in enumerate(G):
            a=ARMS[arms[(k+i)%len(arms)]]; q=R/'work'/f'{s}-{i:03d}-{k:03d}'; q.mkdir(parents=True); e={**{x:v for x,v in os.environ.items() if not x.startswith('GEN_')},**dict(GEN_WPCT='62',GEN_TREE='12',GEN_FULL='10',GEN_STARTS=str(P/'starts.btd'),GEN_MINUTES=str(seg),GEN_SEED=str((s*100000+i*1000+k)*10000000+k)),**a['env']}
            run.append((a,q,len(c),subprocess.Popen(['taskset','-c',','.join(map(str,c)),'./gen',NET,'exclude.hex',str(q),'24000',str(len(c)),'500'],stdout=open(q/'log.txt','w'),stderr=subprocess.STDOUT,env=e)))
        rows={}
        for a,q,n,p in run:
            rc=p.wait(); m=re.search(r'finished: (\d+) positions',(q/'log.txt').read_text())
            if rc or not m: print('FAILED, kept in',q,flush=True); continue
            (q/'arm.json').write_text(json.dumps(dict(arm=a,threads=n,minutes=seg,rows=int(m[1])))); d=F/a['folder']; d.mkdir(parents=True,exist_ok=True); t=d/(q.name+'.tar'); subprocess.run(['tar','cf',str(t)+'.part','-C',str(q),'.'],check=True); (d/(q.name+'.tar.sha256')).write_text(sha(str(t)+'.part')+'\n'); os.replace(str(t)+'.part',t); shutil.rmtree(q); rows[a['folder']]=rows.get(a['folder'],0)+int(m[1])
        print(time.strftime('%H:%M'),'segment',i,rows,flush=True); i+=1
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('job'); p.add_argument('a',nargs='*'); p.add_argument('--games',type=int,default=2000); p.add_argument('--seed',type=int,default=9801); p.add_argument('--arms',default='R,T'); p.add_argument('--segment',type=float,default=10); p.add_argument('--sprt',type=float,nargs=2); o=p.parse_args(); limits()
    if o.job=='check': sys.exit(not check())
    if o.job=='selftest': r=match('selftest',[],o.games,o.seed); sys.exit(r['problems']>0 or r['rc']!=0)
    if o.job=='match': match(o.a[0],o.a[1:],o.games,o.seed,o.sprt)
    if o.job=='spsa': sys.exit(spsa(o.a[0],int(o.a[1]),o.a[2:]))
    if o.job=='data': data(float(o.a[0]),o.arms.split(','),o.segment)
