"""external calibration on the model of CCRL Blitz (2'+1" on an i7-4770K, ponder off, hash 128 MB, general book up to 12 moves, own books and learning off).
calib_night.py OUTDIR ROUNDS CONC [--test]   resumable gauntlet: the frozen candidate against eight engines, one opening pair per opponent and round
1 speed of Stockfish 10 `bench` with CONC copies at once -> time control = 2'+1" * 1,917,886 / own nodes per second (i7-4770K value: talkchess post 918869)
2 speed of every engine under the same load   3 fastchess gauntlet, colours paired, no tablebases"""
import ctypes,hashlib,json,re,statistics as st,subprocess,sys,threading,time
from pathlib import Path
C=Path(__file__).resolve().parent; W=C.parents[3]; D=C/'matches'/sys.argv[1]; R=int(sys.argv[2]); N=int(sys.argv[3]); TEST='--test' in sys.argv; D.mkdir(parents=True,exist_ok=True); NW=0x08000000
# one thread per physical core for this process; bench copies, fastchess and all engines inherit it. Free scheduling put copies on shared cores and cost about 15 %
k32=ctypes.windll.kernel32; k32.GetCurrentProcess.restype=ctypes.c_void_p; k32.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
if not k32.SetProcessAffinityMask(k32.GetCurrentProcess(),0x5555): sys.exit('affinity not set')
REF=1917886; SF10=W/'stockfish10/stockfish10-x64-popcnt.exe'; X=json.load(open(W/'ext-engines/bench-20261222/engines.json')); F=C/'final/candidate-g3-e04'
SHA={'stash-37':'e5870280b8493831','cand':'bf29ae4180685a7c'}
E=[('G3',F/'blackthink.exe',{'EvalFile':str(F/'g3-e04.bnn')})]+[(n,Path(X[n]['path']) if n!='stash-37' else W/'ext-engines/stash-37.exe',{'OwnBook':'false'} if n=='arasan-25.3' else {}) for n in
   ('stash-37','stockfish-11','obsidian-7.0','koivisto-8.0','plentychess-0.3.0','arasan-25.3','stockfish-12','stockfish-17')]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for n,p,o in E:
    want=SHA['cand'] if n=='G3' else SHA.get(n) or X[n]['sha256'][:16]
    if sha(p)[:16]!=want: sys.exit(f'WRONG FILE {n} {p}')
assert sha(F/'g3-e04.bnn')[:16]=='73fa6381fed50374'
def parallel(f,k):
    out=[None]*k; t=[threading.Thread(target=lambda i=i:out.__setitem__(i,f())) for i in range(k)]; [x.start() for x in t]; [x.join() for x in t]; return out
def bench():
    p=subprocess.run([str(SF10),'bench'],capture_output=True,text=True,cwd=SF10.parent,creationflags=NW); s=p.stdout+p.stderr
    return int(re.search(r'Nodes searched\s*:\s*(\d+)',s)[1]),int(re.search(r'Nodes/second\s*:\s*(\d+)',s)[1])
def speed(p,o,ms):
    q=subprocess.Popen([str(p)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,cwd=p.parent,creationflags=NW); k=threading.Timer(20+ms/1000,q.kill); k.start(); n=d=0
    def say(x): q.stdin.write(x); q.stdin.flush()
    try:
        say('uci\n'+''.join(f'setoption name {a} value {b}\n' for a,b in {'Hash':128,'Threads':1,**o}.items())+'isready\n')
        for l in q.stdout:
            if l.startswith('readyok'): break
        say(f'position fen r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P1B2/2PBPN2/PP1N1PPP/R2QK2R w KQ - 4 8\ngo wtime {ms*20} btime {ms*20}\n'); t=time.time(); done=False
        for l in q.stdout:
            m=re.search(r' nodes (\d+)',l); d=max(d,*[int(x) for x in re.findall(r'info depth (\d+)',l)] or [0]); n=max(n,int(m[1])) if m else n
            if l.startswith('bestmove'): done=True; break
        dt=time.time()-t; print(p.stem,done,n,d,round(dt,2),flush=True); say('quit\n'); q.wait(5); return (n/dt,d) if done else (0,0)
    except (OSError,subprocess.TimeoutExpired) as e: print('SPEED PROBE',p.stem,repr(e),flush=True); return (0,0)
    finally: k.cancel(); q.poll() is None and q.kill()
S=D/'setup.json'
if not S.exists():
    b=[parallel(bench,N) for _ in range(1 if TEST else 4)]; assert all(x[0]==3939338 for r in b for x in r),b; nps=st.median(x[1] for r in b for x in r); f=nps/REF
    if not .8<f<2.2: sys.exit(f'implausible speed factor {f}')
    tc='1+0.02' if TEST else f'{120/f:.1f}+{1/f:.2f}'; sp={n:(lambda v:dict(nps=round(st.median(x[0] for x in v)),depth=max(x[1] for x in v)))(parallel(lambda:speed(p,o,300 if TEST else 3000),N)) for n,p,o in E}
    S.write_text(json.dumps(dict(sf10_nps=nps,sf10_samples=[[x[1] for x in q] for q in b],affinity="0x5555",factor=round(f,3),tc=tc,hash=128,conc=N,rounds=R,speed=sp,sha={n:sha(p) for n,p,o in E}),indent=1))
s=json.loads(S.read_text()); print(json.dumps(s),flush=True); cfg=D/'config.json'; FC=str(W/'fastchess/fastchess-windows-x86-64/fastchess.exe')
if cfg.exists(): cmd=[FC,'-config',f'file={cfg}',f'outname={cfg}','stats=true']; print('RESUME',flush=True)
else:
    cmd=[FC]
    for n,p,o in E: cmd+=['-engine',f'cmd={p}',f'dir={p.parent}',f'name={n}']+[f'option.{k}={v}' for k,v in o.items()]
    cmd+=['-each','proto=uci','option.Hash=128','option.Threads=1',f'tc={s["tc"]}','timemargin=100','-tournament','gauntlet','-seeds','1','-openings',f'file={W/"books/8moves/8moves_v3.pgn"}','format=pgn','plies=16','order=random',
          '-srand','9501' if not TEST else '1','-games','2','-rounds',str(R),'-repeat','-recover','-concurrency',str(N),'-draw','movenumber=34','movecount=8','score=8','-resign','movecount=3','score=600','twosided=true',
          '-ratinginterval','50','-scoreinterval','1000','-pgnout',f'file={D/"games.pgn"}','notation=uci','nodes=true','-config',f'outname={cfg}','-autosaveinterval','4']
def keep(p):
    # fastchess resets its own mask at the start: set it from outside for fastchess and its engines, check every second (only children of this fastchess)
    sys.path.insert(0,str(W/'bt-nr/tools')); import n7_thermal as T
    k=ctypes.WinDLL('kernel32'); k.OpenProcess.restype=ctypes.c_void_p; k.CloseHandle.argtypes=[ctypes.c_void_p]; k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]; k.GetProcessAffinityMask.argtypes=[ctypes.c_void_p]+[ctypes.POINTER(ctypes.c_size_t)]*2; n=0; t0=time.time()
    while p.poll() is None:
        try:
            for q in [p.pid]+[a for a,b,_ in T.processes() if b==p.pid]:
                h=k.OpenProcess(0x1200,False,q)
                if h:
                    m,y=ctypes.c_size_t(),ctypes.c_size_t()
                    if k.GetProcessAffinityMask(h,ctypes.byref(m),ctypes.byref(y)) and m.value not in (0,0x5555):
                        n+=1; ok=k.SetProcessAffinityMask(h,0x5555)
                        if n<=20 or not ok: print(f'mask {m.value:#x} -> 0x5555 pid {q} after {time.time()-t0:.1f} s ok {ok}',flush=True)
                    k.CloseHandle(h)
        except Exception as e: print('MASK',repr(e),flush=True)
        time.sleep(1)
with open(D/'out.log','a',encoding='utf-8') as f:
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,cwd=D,encoding='utf-8',errors='replace',creationflags=NW)
    threading.Thread(target=keep,args=(p,),daemon=True).start()
    for l in p.stdout:
        if l.startswith(('Info;','Position;','Moves;','Line;','Started game')): continue
        f.write(l); f.flush()
        if l.startswith('Finished match'): threading.Timer(30,lambda:p.poll() is None and subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True)).start()
rc=p.wait(); t=(D/'out.log').read_text(encoding='utf-8'); print('rc',rc,'time losses',t.count('loses on time'),'disconnects',t.count('disconnect')); sys.exit(0 if 'Finished match' in t else rc)
