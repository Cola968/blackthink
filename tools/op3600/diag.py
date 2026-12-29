"""why does the candidate lose against foreign engines: search or evaluation?   diag.py games.pgn OUTDIR WORKERS [--plan] [--stub STUB.py]
stage 1  every own move of all lost games (until the opponent sees a clear advantage) and of as many drawn/won games: loss of the played move judged by Stockfish 17
stage 2  the moves that cost much, plus sound moves as a control: which move does the candidate choose with
         base / placebo (irrelevant change) / less LMR / less pruning / both, at the node budget of the games, and base with 8 times the nodes; Stockfish 17 judges every chosen move deeper
Stockfish is judge only: nothing from here goes into training data, tuning targets or networks. Resumable (jsonl). Report: diag.py games.pgn OUTDIR 0"""
import json,random,re,subprocess,sys,threading,queue,collections,statistics as st
from pathlib import Path
C=Path(__file__).resolve().parent; W=C.parents[3]; F=C/'final/candidate-g3-e04'; OUT=Path(sys.argv[2]); OUT.mkdir(parents=True,exist_ok=True); N=int(sys.argv[3]); STUB=sys.argv[sys.argv.index('--stub')+1] if '--stub' in sys.argv else None
X=json.load(open(W/'ext-engines/bench-20261222/engines.json')); SF=Path(X['stockfish-17']['path']); BT=F/'blackthink.exe'
J1,J2,GAME,DEEP=(1000,2000,1000,8000) if STUB else (1_000_000,8_000_000,4_000_000,32_000_000)
LMR=dict(LmrBase=300,LmrMul=310,LmrCut=1000); PRUNE=dict(FutBase=130,FutMul=120,LmpBase=5,LmpMul=180,RfpMargin=105,HistPruneMul=9000,SeeQuiet=32,SeeCapt=125,RazorBase=400,CaptFutBase=280,NmpBase=3,PcMargin=240)
V=dict(base={},placebo=dict(AspDelta=15),lmr=LMR,prune=PRUNE,both={**LMR,**PRUNE}); BAD,GOOD=50,25   # centipawns of the judge (100 = 50 % win chance)
class Eng:
    def __init__(s,exe,opt):
        s.p=subprocess.Popen([sys.executable,STUB] if STUB else [str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,cwd=exe.parent,creationflags=0x08004000)
        s.say('uci'); names={m[1] for l in s.until('uciok') if (m:=re.match(r'option name (.+?) type',l))}; miss=set(opt)-names
        if miss and not STUB: raise SystemExit(f'options missing in {exe.name}: {miss}')
        for k,v in opt.items(): s.say(f'setoption name {k} value {v}')
        s.say('isready'); s.until('readyok')
    def say(s,x): s.p.stdin.write(x+'\n'); s.p.stdin.flush()
    def until(s,w):
        o=[]
        while True:
            l=s.p.stdout.readline()
            if not l: raise RuntimeError('engine ended')
            o.append(l.strip())
            if l.startswith(w): return o
    def go(s,moves,nodes,only=None):
        s.say('ucinewgame'); s.say('isready'); s.until('readyok'); s.say('position startpos moves '+' '.join(moves)); s.say(f'go nodes {nodes}'+(f' searchmoves {only}' if only else '')); cp=dep=0
        for l in s.until('bestmove'):
            m=re.search(r'info depth (\d+) .*?score (cp|mate) (-?\d+)',l)
            if m and 'bound' not in l: dep=int(m[1]); cp=int(m[3]) if m[2]=='cp' else (2000 if int(m[3])>0 else -2000)
        return l.split()[1],max(-2000,min(2000,cp)),dep
def games():
    G=[]
    for k,g in enumerate(open(sys.argv[1],encoding='utf-8',errors='replace').read().split('[Event ')[1:]):
        h=dict(re.findall(r'\[(\w+) "([^"]*)"\]',g)); M=re.findall(r'([a-h][1-8][a-h][1-8][qrbn]?) \{([^}]*)\}',g)
        if h['Result']=='*' or 'FEN' in h or len(M)<30: continue
        a=h['White']=='G3'; r=.5 if h['Result'][:3]=='1/2' else float((h['Result']=='1-0')==a); mv=[m for m,_ in M]; b=sum('book' in c for _,c in M); flip=None
        for i,(m,c) in enumerate(M):
            e=re.match(r'([+-])(M?)([\d.]+)',c)
            if e and (i%2==0)!=a and e[1]=='+' and (e[2] or float(e[3])>1.5): flip=i; break
        G.append(dict(id=f"{h['Round']}{'w' if a else 'b'}",opp=h['Black'] if a else h['White'],white=a,res=r,mv=mv,book=b,flip=flip))
    return G
def positions(G):
    random.seed(11); L=[g for g in G if g['res']==0]; O=[g for g in G if g['res']>0]; random.shuffle(O); end=int(st.median([min(g['flip'] or 80,120) for g in L])) if L else 80; T=[]
    for g,e in [(g,min(g['flip'] or 80,120)) for g in L]+[(g,min(end,len(g['mv'])-1)) for g in O[:len(L)]]:
        T+=[dict(id=f"{g['id']}-{i}",opp=g['opp'],res=g['res'],ply=i,mv=g['mv'][:i],played=g['mv'][i]) for i in range(g['book'],min(e,len(g['mv']))) if (i%2==0)==g['white']]
    random.shuffle(T); return T
def run(name,T,make,work):
    f=OUT/name; done={json.loads(l)['id'] for l in open(f)} if f.exists() else set(); q=queue.Queue(); [q.put(t) for t in T if t['id'] not in done]; lk=threading.Lock(); print(name,'todo',q.qsize(),'done',len(done),flush=True); err=[]
    def loop():
        E=make()
        while not err:
            try: t=q.get_nowait()
            except queue.Empty: break
            try: r=work(E,t)
            except Exception as e: err.append(repr(e)); break
            with lk: open(f,'a').write(json.dumps(r)+'\n')
        for e in E.values(): e.p.kill()
    th=[threading.Thread(target=loop) for _ in range(N)]; [x.start() for x in th]; [x.join() for x in th]
    if err: sys.exit('ERROR '+err[0])
    return [json.loads(l) for l in open(f)]
def judge(): return Eng(SF,dict(Hash=64,Threads=1))
def s1(E,t):
    b,c,_=E['J'].go(t['mv'],J1); p=c if b==t['played'] else E['J'].go(t['mv'],J1,t['played'])[1]; return dict(t,best=b,before=c,after=p,drop=max(0,c-p))
def make2(): return dict(J=judge(),**{k:Eng(BT,dict(Hash=128,Threads=1,EvalFile=str(F/'g3-e04.bnn'),**o)) for k,o in V.items()})
def s2(E,t):
    R={k:E[k].go(t['mv'],GAME) for k in V}; R['deep']=E['base'].go(t['mv'],DEEP); b,c,_=E['J'].go(t['mv'],J2); val={b:c}
    for m in {t['played'],*[r[0] for r in R.values()]}-{b}: val[m]=E['J'].go(t['mv'],J2,m)[1]
    top=max(val.values()); return dict({k:v for k,v in t.items() if k!='mv'},cls=t['cls'],judge=top,drops={m:top-v for m,v in val.items()},R=R)
def report(S1,S2):
    for n,c in (('lost games',lambda r:r==0),('other games',lambda r:r>0)):
        x=[r for r in S1 if c(r['res'])]
        if x: print(f"{n}: {len(x)} moves, mean loss {st.mean(min(r['drop'],300) for r in x):.1f} cp, share >= {BAD}: {100*st.mean(r['drop']>=BAD for r in x):.1f} %")
    for cls in ('bad','sound'):
        x=[r for r in S2 if r['cls']==cls and (r['drops'][r['played']]>=BAD)==(cls=='bad')]
        if not x: continue
        print(f'\n{cls} moves confirmed by the deeper judge: {len(x)}'); d=lambda r,k:r['drops'][r['R'][k][0]]
        for k in [*V,'deep']: print(f"  {k:8} sound move {100*st.mean(d(r,k)<GOOD for r in x):5.1f} %  bad move {100*st.mean(d(r,k)>=BAD for r in x):5.1f} %  mean loss {st.mean(min(d(r,k),300) for r in x):6.1f}  depth {st.mean(r['R'][k][2] for r in x):.1f}  same as played {100*st.mean(r['R'][k][0]==r['played'] for r in x):.0f} %")
        if cls=='bad':
            c=collections.Counter(); ev=[]
            for r in x:
                k='1 not repeated: base finds a sound move at game nodes' if d(r,'base')<GOOD else '2 selectivity: only less LMR/pruning finds it' if min(d(r,z) for z in ('lmr','prune','both'))<GOOD and d(r,'placebo')>=GOOD else '3 nodes: found with 8x nodes' if d(r,'deep')<GOOD else '4 evaluation: still wrong with 8x nodes'
                c[k]+=1
                if k[0]=='4': ev.append(r['R']['deep'][1]-r['judge'])
            for k,v in sorted(c.items()): print(f'  {k}: {v} ({100*v/len(x):.0f} %)')
            if ev: print(f'  class 4: own deep score minus judge, median {st.median(ev):.0f} cp (scales differ)')
            print('  by opponent',dict(collections.Counter(r['opp'] for r in x)))
    print('\nclass 2 needs the comparison with the placebo line; three variants have three chances, one placebo has one')
G=games(); T=positions(G); print(f"{len(G)} games, {sum(g['res']==0 for g in G)} lost; stage 1: {len(T)} moves",flush=True)
if '--plan' in sys.argv: sys.exit()
if N: S1=run('stage1.jsonl',T,lambda:dict(J=judge()),s1)
else: S1=[json.loads(l) for l in open(OUT/'stage1.jsonl')]
random.seed(12); open_=[r for r in S1 if r['before']>=-150 and r['before']<=400]; bad=sorted([r for r in open_ if r['drop']>=BAD],key=lambda r:r['id']); random.shuffle(bad); bad=bad[:260]
sound=sorted([r for r in open_ if r['drop']<10 and r['res']==0],key=lambda r:r['id']); random.shuffle(sound); S=[dict(r,cls='bad') for r in bad]+[dict(r,cls='sound') for r in sound[:len(bad)//2]]
S2=run('stage2.jsonl',S,make2,s2) if N else [json.loads(l) for l in open(OUT/'stage2.jsonl')]
report(S1,S2)
