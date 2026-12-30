"""play the adjudicated games of the calibration to their real end (owner's request 30.12.): playon.py games.pgn OUTDIR WORKERS [--test N] | playon.py games.pgn OUTDIR 0 = report
Same engines, options and hash; the clocks are rebuilt from the move times in the PGN, the whole move history is passed on. Ends only by mate, stalemate, threefold repetition,
50 moves, dead position or time (margin 100 ms as before); no tablebases. Hash tables start empty. Every game has its own physical core. Order is random with a fixed seed; resumable."""
import chess,chess.pgn,collections,ctypes,io,json,queue,random,re,subprocess,sys,threading,time
from pathlib import Path
C=Path(__file__).resolve().parent; W=C.parents[3]; src,D,N=Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]); TEST=int(sys.argv[5]) if '--test' in sys.argv else 0; D.mkdir(parents=True,exist_ok=True); OUT=D/'playon.jsonl'
F=C/'final/candidate-g3-e04'; X=json.load(open(W/'ext-engines/bench-20261222/engines.json'))
def eng(n): return (F/'blackthink.exe',{'EvalFile':str(F/'g3-e04.bnn')}) if n=='G3' else (W/'ext-engines/stash-37.exe',{}) if n=='stash-37' else (Path(X[n]['path']),{'OwnBook':'false'} if n=='arasan-25.3' else {})
raw=src.read_text(encoding='utf-8').split('[Event ')[1:]; J=[]
for i,g in enumerate(raw):
    h=dict(re.findall(r'\[(\w+) "([^"]*)"\]',g))
    if h.get('Termination')!='adjudication': continue
    b,inc=map(float,h['TimeControl'].split('+')); clk=[b,b]
    for k,m in enumerate(re.finditer(r'\{([^}]*)\}',g)):
        t=re.search(r' ([\d.]+)s',m[1])
        if t: clk[k%2]+=inc-float(t[1])
    J.append(dict(i=i,w=h['White'],b=h['Black'],res=h['Result'],inc=inc,clk=clk))
random.Random(37).shuffle(J); done={}
if OUT.exists(): done={r['i']:r for r in map(json.loads,OUT.read_text().splitlines())}
def report():
    T=collections.Counter(); O=collections.defaultdict(collections.Counter); E=collections.Counter(); score=lambda r,w:.5 if r[0]=='1' and '/' in r else float((r=='1-0')==(w=='G3')); nm={0.:'L',.5:'D',1.:'W'}
    for j in J:
        r=done.get(j['i'])
        if r: a,z=score(j['res'],j['w']),score(r['res'],j['w']); T[nm[a]+'->'+nm[z]]+=1; O[j['b'] if j['w']=='G3' else j['w']][nm[a]+'->'+nm[z]]+=1; E[r['why']]+=1
    n=sum(T.values()); print(f'{n} of {len(J)} played on; before -> real result (our view): {dict(T)}\nends: {dict(E)}\nplies added: median {sorted(r["plies"] for r in done.values())[n//2] if n else 0}')
    print('net change in points for us %+.1f'%sum(v*({'W':1,'D':.5,'L':0}[k[-1]]-{'W':1,'D':.5,'L':0}[k[0]]) for k,v in T.items()))
    for o,c in O.items(): print(f'{o:19}',{k:v for k,v in c.items() if k[0]!=k[-1]} or 'no change')
    new=[re.sub(r'\[Result "[^"]*"\]',f'[Result "{done[i]["res"]}"]',g,count=1) if i in done else g for i,g in enumerate(raw)]; (D/'games-real-end.pgn').write_text(''.join('[Event '+g for g in new),encoding='utf-8')
if N==0: report(); sys.exit()
k32=ctypes.windll.kernel32; k32.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
class Engine:
    def __init__(s,n,mask):
        p,o=eng(n); s.p=subprocess.Popen([str(p)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,cwd=p.parent,creationflags=0x08000000); assert k32.SetProcessAffinityMask(int(s.p._handle),mask)
        s.say('uci\n'); s.wait('uciok'); s.say(''.join(f'setoption name {a} value {b}\n' for a,b in {'Hash':128,'Threads':1,**o}.items())+'ucinewgame\nisready\n'); s.wait('readyok')
    def say(s,x): s.p.stdin.write(x); s.p.stdin.flush()
    def wait(s,k):
        for l in s.p.stdout:
            if l.startswith(k): return l
        raise RuntimeError('engine ended')
    def close(s):
        try: s.say('quit\n'); s.p.wait(3)
        except Exception: s.p.kill()
def play(j,mask):
    g=chess.pgn.read_game(io.StringIO('[Event '+raw[j['i']])); assert not g.errors; b=g.end().board(); mv=[m.uci() for m in g.mainline_moves()]; start='startpos' if 'FEN' not in g.headers else 'fen '+g.headers['FEN']; n0=len(mv); clk=[c*(.03 if TEST else 1) for c in j['clk']]; inc=j['inc']*(.03 if TEST else 1); E=[]
    try:
        E=[Engine(j['w'],mask),Engine(j['b'],mask)]
        while True:
            if b.is_checkmate(): return dict(res='0-1' if b.turn else '1-0',why='mate',plies=len(mv)-n0,mv=mv[n0:])
            w='stalemate' if b.is_stalemate() else 'material' if b.is_insufficient_material() else 'fifty' if b.halfmove_clock>=100 else 'repetition' if b.is_repetition(3) else None
            if w: return dict(res='1/2-1/2',why=w,plies=len(mv)-n0,mv=mv[n0:])
            s=0 if b.turn else 1; e=E[s]; ms=[max(1,round(1000*c)) for c in clk]; t=time.perf_counter(); e.say(f'position {start} moves {" ".join(mv)}\ngo wtime {ms[0]} btime {ms[1]} winc {round(1000*inc)} binc {round(1000*inc)}\n'); m=e.wait('bestmove').split()[1]; clk[s]-=time.perf_counter()-t
            if clk[s]<-.1: return dict(res='0-1' if s==0 else '1-0',why='time '+(j['w'],j['b'])[s],plies=len(mv)-n0,mv=mv[n0:])
            clk[s]=max(clk[s],0)+inc; m=chess.Move.from_uci(m); assert m in b.legal_moves,(b.fen(),m); b.push(m); mv.append(m.uci())
    finally: [e.close() for e in E]
Q=queue.Queue(); lock=threading.Lock(); bad=[]
for j in ([j for j in J if j['i'] not in done][:TEST or None]): Q.put(j)
def work(core):
    while True:
        try: j=Q.get_nowait()
        except queue.Empty: return
        try: r=dict(i=j['i'],w=j['w'],b=j['b'],old=j['res'],**play(j,1<<(2*core)))
        except Exception as e: bad.append((j['i'],repr(e))); print('FAULT',j['i'],repr(e)[:200],flush=True); continue
        with lock: done[j['i']]=r; OUT.open('a').write(json.dumps(r)+'\n'); print(len(done),j['w'],j['b'],j['res'],'->',r['res'],r['why'],r['plies'],flush=True)
th=[threading.Thread(target=work,args=(c+1,)) for c in range(N)]; [t.start() for t in th]; [t.join() for t in th]; report(); sys.exit(1 if bad else 0)
