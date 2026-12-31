"""Benchmark hour for a many-core Linux server (standard library only). Rows made here are measurements, never training data.
bench.py --exe GEN --net NET --exclude HEX --starts BTD --out DIR --price NET_PRICE_PER_HOUR [--vat 0.19] [--side COST_PER_HOUR] [--group CORES] [--minutes 4] [--dry]
Works on any provider: only allowed CPUs are used (containers), an unusable or hidden L3 layout is replaced by groups of --group cores, finished stages are kept after an interruption.
Workers: one process per L3 group, pinned; each has its own seed, folder and network copy. Every stage writes one line to OUT/result.jsonl at once.
Stops by itself when a stage fails, and after --max-minutes."""
import argparse,glob,json,os,re,shutil,subprocess,sys,time
from pathlib import Path
def cpus(s):
    r=[]
    for x in s.strip().split(','): a,_,b=x.partition('-'); r+=range(int(a),int(b or a)+1)
    return r
def node(root,c):
    n=glob.glob(f'{root}/cpu{c}/node[0-9]*'); return int(re.search(r'(\d+)$',n[0])[1]) if n else 0
def topology(root='/sys/devices/system/cpu',allowed=None,group=8):
    """list of L3 groups, each {'node', 'cores': [[thread, sibling], ..]}"""
    seen,L=set(),[]
    for d in sorted(glob.glob(root+'/cpu[0-9]*'),key=lambda x:int(re.search(r'(\d+)$',x)[1])):
        c=int(re.search(r'(\d+)$',d)[1])
        if c in seen: continue
        f=Path(d)/'cache/index3/shared_cpu_list'; g=cpus(f.read_text()) if f.exists() else [c]; seen|=set(g); K={}; g=[x for x in g if allowed is None or x in allowed]
        if not g: continue
        for x in g:
            t=Path(root)/f'cpu{x}/topology/thread_siblings_list'; K.setdefault(tuple(y for y in cpus(t.read_text()) if allowed is None or y in allowed) if t.exists() else (x,),1)
        seen|={y for k in K for y in k}
        L.append(dict(node=node(root,c),cores=[list(k) for k in K if k]))
    if len(L)>1 and all(len(t['cores'])==1 for t in L) or any(len(t['cores'])>16 for t in L):   # layout hidden by the VM: fixed groups inside each node
        N={}
        for t in L:
            for k in t['cores']: N.setdefault(node(root,k[0]),[]).append(k)
        L=[dict(node=n,cores=c[i:i+group],guessed=True) for n,c in N.items() for i in range(0,len(c),group)]
    return L
def quota():
    """CPU limit of a container in cores, None without limit"""
    try: q,p=Path('/sys/fs/cgroup/cpu.max').read_text().split(); return None if q=='max' else int(q)/int(p)
    except (OSError,ValueError): return None
def unique(d):
    """share of different positions among all processes of a stage (sample: same key bits everywhere)"""
    n=0; S=set()
    for f in d.rglob('train-*.btd'):
        b=f.read_bytes()
        for i in range(0,len(b)-31,32):
            k=b[i:i+24]+b[i+27:i+28]
            if hash(k)%8==0: n+=1; S.add(k)
    return round(len(S)/n,4) if n else None
def stages(T):
    """(name, list of CPU lists = processes, extra environment)"""
    g=T[0]['cores']; one=[c[0] for c in g]; both=[x for c in g for x in c]; A1=[[c[0] for c in t['cores']] for t in T]; A2=[[x for c in t['cores'] for x in c] for t in T]
    S=[('1 thread',[[one[0]]],{}),('1 core, both threads',[g[0]],{}),('1 L3 group, one thread per core',[one],{}),('1 L3 group, all threads',[both],{}),
       ('all groups, one thread per core',A1,{}),('all groups, all threads',A2,{}),('all groups, all threads, 2 MB tables',A2,{'GEN_HASH':'2'}),
       ('one process over the whole machine (control)',[[x for g in A2 for x in g]],{}),
       ('Turbo: soft 2000, cap 4000, guard 2',A2,dict(GEN_SOFT='2000',GEN_CAP='4000',GEN_GUARD='2')),('all groups, all threads (repeat)',A2,{})]
    out,done=[],set()
    for n,P,e in S:
        k=(json.dumps(P),json.dumps(e)) if 'repeat' not in n else n
        if k not in done: done.add(k); out.append((n,P,e))
    return out
def run(a,name,P,env,i):
    d=Path(a.out)/f'stage{i:02d}'; shutil.rmtree(d,ignore_errors=True); ps=[]; perf=shutil.which('perf')
    base={**{k:v for k,v in os.environ.items() if not k.startswith('GEN_')},**dict(GEN_WPCT='62',GEN_TREE='12',GEN_FULL='10',GEN_STARTS=a.starts,GEN_SOFT='3000',GEN_MINUTES=str(a.minutes)),**env}
    t=time.time()
    for k,c in enumerate(P):
        q=d/f'p{k:03d}'; q.mkdir(parents=True); cmd=['taskset','-c',','.join(map(str,c)),a.exe,a.net,a.exclude,str(q),'24000',str(len(c)),'500']
        if perf and k==0: cmd=[perf,'stat','-x,','-e','cycles,instructions,cache-references,cache-misses','-o',str(d/'perf.csv')]+cmd
        ps.append(subprocess.Popen(cmd,stdout=open(q/'log.txt','w'),stderr=subprocess.STDOUT,env={**base,'GEN_SEED':str((77000+1000*i+k)*10000000)}))
    try:
        for p in ps: p.wait(timeout=a.minutes*60+180)
    except subprocess.TimeoutExpired: [p.kill() for p in ps]; raise
    sec=time.time()-t; rows=nodes=0
    for k in range(len(P)):
        s=(d/f'p{k:03d}/log.txt').read_text(); m=re.search(r'finished: (\d+) positions',s); n=re.search(r'nodes (\d+), extended',s)
        if ps[k].returncode or not m or not n: raise RuntimeError(f'{name}: process {k} rc {ps[k].returncode}: {s[-300:]}')
        rows+=int(m[1]); nodes+=int(n[1])
    th=sum(map(len,P)); h=rows/sec*3600; pf=(d/'perf.csv').read_text().splitlines() if (d/'perf.csv').exists() else []
    r=dict(stage=name,processes=len(P),threads=th,seconds=round(sec,1),rows=rows,rows_per_h=round(h),rows_per_thread_h=round(h/th),knps_per_thread=round(nodes/sec/th/1e3,1),unique_share=unique(d) if len(P)>1 else None,cost_per_million=round((a.price*(1+a.vat)+a.side)/h*1e6,4) if h else None,bytes=sum(f.stat().st_size for f in d.rglob('*.b*')),perf=[x for x in pf if x and x[0]!='#'],env=env)
    shutil.rmtree(d); return r
if __name__=='__main__':
    p=argparse.ArgumentParser(); [p.add_argument('--'+x,required=True) for x in ('exe','net','exclude','starts','out')]; p.add_argument('--price',type=float,required=True); p.add_argument('--vat',type=float,default=.19); p.add_argument('--side',type=float,default=.05); p.add_argument('--group',type=int,default=8); p.add_argument('--minutes',type=float,default=4); p.add_argument('--max-minutes',type=float,default=50); p.add_argument('--dry',action='store_true'); a=p.parse_args()
    ok=os.sched_getaffinity(0) if hasattr(os,'sched_getaffinity') else None; T=topology(allowed=ok,group=a.group); S=stages(T); q=quota(); th=sum(len(c) for t in T for c in t['cores']); print('layout','guessed' if T[0].get('guessed') else 'reported','| container limit',q,'| WARNING: limit below thread count' if q and q<th else '',flush=True); print(f"{len(T)} L3 groups, cores {[len(t['cores']) for t in T]}, nodes {sorted({t['node'] for t in T})}, {sum(len(c) for t in T for c in t['cores'])} threads",flush=True)
    for n,P,e in S: print(' ',n,len(P),'x',len(P[0]),e)
    if a.dry: sys.exit()
    import resource; resource.setrlimit(resource.RLIMIT_STACK,(64<<20,resource.getrlimit(resource.RLIMIT_STACK)[1]))   # thread stacks as on Windows
    Path(a.out).mkdir(parents=True,exist_ok=True); t0=time.time(); R=Path(a.out)/'result.jsonl'; old={x['stage']:x for x in map(json.loads,R.read_text().splitlines())} if R.exists() else {}; one=None; open(Path(a.out)/'machine.txt','w').write(''.join(subprocess.run(c,shell=True,capture_output=True,text=True).stdout for c in ('lscpu','free -g','uname -a','lsblk')))
    for i,(n,P,e) in enumerate(S):
        if (time.time()-t0)/60+a.minutes+1>a.max_minutes: print('time limit, left out:',n,flush=True); continue
        if n in old: one=one or old[n]['rows_per_thread_h']; print('already measured:',n,flush=True); continue
        r=run(a,n,P,e,i); one=one or r['rows_per_thread_h']; r['efficiency']=round(r['rows_per_thread_h']/one,3); open(Path(a.out)/'result.jsonl','a').write(json.dumps(r)+'\n'); print(json.dumps(r),flush=True)
