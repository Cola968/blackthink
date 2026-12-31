"""Selfplay Turbo 60, stage 1: usable rows per CPU hour, label error and course of the games for node budgets. turbo.py LANE OUT   (core 0, one thread each, net G4-D, night mixture; output disposable)
label error = stored label against our own search of the same row with 40,000 nodes and cleared tables"""
import collections,ctypes,glob,json,os,re,subprocess,sys,numpy as np,chess
from pathlib import Path
C=Path(__file__).resolve().parents[1]; k=ctypes.windll.kernel32; k.GetCurrentProcess.restype=ctypes.c_void_p; k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]; k.SetProcessAffinityMask(k.GetCurrentProcess(),3)
V={'now: soft3000':(24000,{'GEN_SOFT': '3000'},9),
   'soft1500':(24000,{'GEN_SOFT': '1500'},18),
   'soft1500 cap3000':(24000,{'GEN_SOFT': '1500', 'GEN_CAP': '3000'},20),
   'soft1500 cap3000 guard2':(24000,{'GEN_SOFT': '1500', 'GEN_CAP': '3000', 'GEN_GUARD': '2'},19),
   'soft1500 window26':(24000,{'GEN_SOFT': '1500', 'GEN_ASP': '26'},18),
   'soft1500 window45':(24000,{'GEN_SOFT': '1500', 'GEN_ASP': '45'},18),
   'soft1500 hash2':(24000,{'GEN_SOFT': '1500', 'GEN_HASH': '2'},18),
   'soft2000 cap4000 guard2':(24000,{'GEN_SOFT': '2000', 'GEN_CAP': '4000', 'GEN_GUARD': '2'},15)}
names=list(V)[int(sys.argv[1])::2]; out=Path(sys.argv[2]); W=lambda s:1/(1+np.exp(-np.asarray(s,float)/400)); net=(C/'engines/thrG4D.bnn').as_posix(); R=[]
e=subprocess.Popen([str(C/'engines/n13/blackthink.exe')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); e.stdin.write(f'setoption name EvalFile value {net}\nsetoption name Hash value 16\n')
def deep(r):
    b=chess.Board(None); o=int.from_bytes(r[:8].tobytes(),'little')
    for j,s in enumerate(chess.scan_forward(o)): p=int(r[8+j//2]>>(4*(j%2))&15); b.set_piece_at(s,chess.Piece(p%6+1,p<6))
    b.turn=bool(r[27]==0); e.stdin.write(f'ucinewgame\nposition fen {b.fen()}\ngo nodes 40000\n'); e.stdin.flush(); c=0
    for l in e.stdout:
        if (m:=re.search(r'score (cp|mate) (-?\d+)',l)) and 'bound' not in l: c=int(m[2]) if m[1]=='cp' else (3000 if int(m[2])>0 else -3000)
        if l.startswith('bestmove'): return c
for n in names:
    nodes,x,goal=V[n]; d=out/re.sub(r'\W+','-',n); d.mkdir(parents=True,exist_ok=True); [f.unlink() for f in d.iterdir()]
    env={**{a:b for a,b in os.environ.items() if not a.startswith('GEN_')},'GEN_WPCT':'62','GEN_TREE':'12','GEN_FULL':'10','GEN_STARTS':str(C/'night/weak-starts.btd'),'GEN_SEED':'9300',**x}
    p=subprocess.Popen([str(C/'night/bt_gen16.exe'),net,str(C/'exclude-g4.hex'),str(d),str(nodes),'1',str(goal/1000)],stdout=subprocess.PIPE,text=True,env=env); t=p.communicate()[0]; z=[ctypes.c_uint64() for _ in range(4)]; k.GetProcessTimes(ctypes.c_void_p(int(p._handle)),*[ctypes.byref(q) for q in z]); cpu=(z[2].value+z[3].value)/1e7
    f=re.search(r'finished: (\d+) positions .*?(\d+) games \(white (\d+) draw (\d+) black (\d+) no result (\d+)\), \d+ excluded, (\d+) dup',t); q=re.search(r'nodes (\d+), extended (\d+) of (\d+)',t); rows,games,w,dr,bl,nr,dup=map(int,f.groups()); N,ext,sea=map(int,q.groups())
    L={y:np.concatenate([np.fromfile(g,np.uint8).reshape(-1,32) for g in glob.glob(str(d/f'train-{y}-*.btd'))]) for y in 'rswt' if glob.glob(str(d/f'train-{y}-*.btd'))}; a=np.concatenate([v for y,v in L.items() if y!='t']); men=np.unpackbits(a[:,:8],axis=1).sum(1); sc=a[:,24:26].copy().view('<i2')[:,0]
    j=np.random.default_rng(4).permutation(len(a))[:1500]; D=W([deep(a[i]) for i in j])-W(sc[j]); b=np.random.default_rng(5).integers(0,len(j),(1000,len(j))); m=(D[b]**2).mean(1)
    o=dict(name=n,rows=rows,cpu=round(cpu,1),rows_per_cpu_h=round(rows/cpu*3600),nodes_per_search=round(N/sea),nodes_per_row=round(N/rows),extended=round(ext/sea,3),knps=round(N/cpu/1e3),label_mse=round(1e3*float((D**2).mean()),2),ci=[round(1e3*float(v),2) for v in np.quantile(m,[.025,.975])],gross=round(float((abs(D)>.25).mean()),4),games=games,rows_per_game=round(rows/games,1),draws=round(dr/max(1,w+dr+bl),3),decided_games=w+bl,dup=dup,men=round(float(men.mean()),1),abs_score=round(float(np.median(abs(sc)))),over300=round(float((abs(sc)>300).mean()),3)); R.append(o); print(json.dumps(o),flush=True)
json.dump(R,open(C/f'eff/turbo2-{sys.argv[1]}.json','w'),indent=1)
