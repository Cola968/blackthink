"""error analysis of recent losses with our own engine only (no foreign engine, no foreign evaluation is read).
loss_own.py stage1 PGN CONFIG OUT.jsonl WORKERS [--until HH:MM] [--limit N]   every position of the game, 100,000 nodes, tables kept within a game; lost games first, then as many games that were not lost
loss_own.py stage2 STAGE1.jsonl CONFIG OUT.jsonl WORKERS [--until HH:MM]      key moments and controls: static value, node budgets 25k..3.2M with cleared tables, less reduction / less pruning / placebo at game nodes, three deep references
Openings are split by hash: 'dev' to look for causes, 'test' stays unread until a countermeasure exists. A deep search is a reference, not the truth: an error counts as confirmed only if all three references agree."""
import json,math,os,random,re,subprocess,sys,threading,time,queue,zlib,collections,statistics as st
from pathlib import Path
import chess
C=Path(__file__).resolve().parent; NODES=100_000; GAME=100_000; DEEP=3_200_000 if "--quick" not in sys.argv else 200_000
LMR=dict(LmrBase=300,LmrMul=310,LmrCut=1000); PRUNE=dict(FutBase=130,FutMul=120,LmpBase=5,LmpMul=180,RfpMargin=105,HistPruneMul=9000,SeeQuiet=32,SeeCapt=125,RazorBase=400,CaptFutBase=280,PcMargin=240)
class Eng:
    def __init__(s,cfg,**o):
        s.p=subprocess.Popen([cfg['exe']],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,creationflags=0x08000040)
        for k,v in {'Hash':64,'Threads':1,'EvalFile':cfg['net'],**cfg.get('opts',{}),**o}.items(): s.say(f'setoption name {k} value {v}')
        s.say('isready'); s.until('readyok')
    def say(s,x): s.p.stdin.write(x+'\n'); s.p.stdin.flush()
    def until(s,w):
        o=[]
        while True:
            l=s.p.stdout.readline()
            if not l: raise RuntimeError('engine ended')
            o.append(l.strip())
            if l.startswith(w): return o
    def new(s): s.say('ucinewgame'); s.say('isready'); s.until('readyok')
    def go(s,fen,mv,n,only=None,clear=False):
        if clear: s.new()
        s.say(f'position fen {fen} moves '+' '.join(mv)); s.say(f'go nodes {n}'+(f' searchmoves {only}' if only else '')); cp=dep=0; pv=[]
        for l in s.until('bestmove'):
            m=re.search(r'info depth (\d+) .*?score (cp|mate) (-?\d+)',l)
            if m and 'bound' not in l: dep=int(m[1]); cp=max(-2000,min(2000,int(m[3]))) if m[2]=='cp' else (2000 if int(m[3])>0 else -2000); pv=l.split(' pv ')[1].split()[:12] if ' pv ' in l else []
        return dict(m=l.split()[1],s=cp,d=dep,pv=pv)
def games(f):
    G=[]
    for g in open(f,encoding='utf-8',errors='replace').read().split('[Event ')[1:]:
        t=dict(re.findall(r'\[(\w+) "([^"]*)"\]',g)); M=re.findall(r'([a-h][1-8][a-h][1-8][qrbn]?) \{([^}]*)\}',g)
        if t.get('Result') not in('1-0','0-1','1/2-1/2') or len(M)<16: continue
        w=t['White']=='ME'; r=.5 if '/' in t['Result'] else float((t['Result']=='1-0')==w); n=[int(x[1]) for _,c in M if (x:=re.search(r'n=(\d+)',c))]
        G.append(dict(id=f"{t['Round']}{'w' if w else 'b'}",opp=t['Black'] if w else t['White'],white=w,res=r,fen=t['FEN'],mv=[m for m,_ in M],split='dev' if zlib.crc32(t['FEN'].encode())%2 else 'test'))
    return G
def arg(k,d=None): return sys.argv[sys.argv.index(k)+1] if k in sys.argv else d
def over():
    u=arg('--until'); return u and time.strftime('%H:%M')>=u
def run(T,out,make,work):
    done={json.loads(l)['id'] for l in open(out)} if Path(out).exists() else set(); q=queue.Queue(); [q.put(t) for t in T if t['id'] not in done]; lk=threading.Lock(); err=[]; n=q.qsize(); print('todo',n,'done',len(done),flush=True); t0=time.time(); k=[0]
    def loop():
        E=make()
        try:
            while not err and not over():
                try: t=q.get_nowait()
                except queue.Empty: break
                r=work(E,t)
                if r is None: break
                with lk:
                    open(out,'a').write(json.dumps(r)+'\n'); k[0]+=1
                    if k[0]%20==0: print(k[0],'of',n,round(time.time()-t0),'s',flush=True)
        except Exception as e: err.append(repr(e))
        finally: [e.p.kill() for e in E.values()]
    th=[threading.Thread(target=loop) for _ in range(int(sys.argv[5]))]; [x.start() for x in th]; [x.join() for x in th]; print('finished' if q.empty() else 'stopped',k[0],round(time.time()-t0),'s',err,flush=True)
    if err: sys.exit(1)
def s1(E,g):
    e=E['e']; e.new(); b=chess.Board(g['fen']); P=[]; low=0
    for i in range(len(g['mv'])+1):
        if over(): return None
        own=(b.turn==chess.WHITE)==g['white']
        if b.is_game_over(): break
        r=e.go(g['fen'],g['mv'][:i],NODES); v=r['s'] if own else -r['s']; P.append([i,int(own),v,r['m'],r['d']]); low=low+1 if v<=-700 else 0
        if low>=4 or i==len(g['mv']): break
        b.push_uci(g['mv'][i])
    return dict(g,P=P)
WIN=lambda s,K=170: 1/(1+math.exp(-s/K))   # K only orders the moments; the report fits its own from the games
def moments(R):
    """per game: moves where the expected result falls most, and quiet moves of games that were not lost as a control"""
    rng=random.Random(5); T=[]; ctl=[]
    for g in R:
        P={p[0]:p for p in g['P']}; D=[]
        for i,p in P.items():
            if p[1] and i+1 in P and i<len(g['mv']) and p[2]>-400: D.append((WIN(p[2])-WIN(P[i+1][2]),i))
        D.sort(reverse=True); base=dict(game=g['id'],opp=g['opp'],res=g['res'],split=g['split'],fen=g['fen'])
        if g['res']==0: T+=[dict(base,id=f"{g['id']}-{i}",cls='key',ply=i,mv=g['mv'][:i],played=g['mv'][i],drop=round(d,3)) for d,i in D[:2] if d>=.06]
        elif D: d,i=rng.choice(D); ctl.append(dict(base,id=f"{g['id']}-{i}",cls='control',ply=i,mv=g['mv'][:i],played=g['mv'][i],drop=round(d,3)))
    rng.shuffle(ctl); T.sort(key=lambda t:(t['split']!='dev',zlib.crc32(t['id'].encode()))); return T+ctl[:len(T)//2]
def s2(E,t):
    f,mv,pl=t['fen'],t['mv'],t['played']; R={}
    for n in (25_000,100_000,400_000,800_000): R[f'n{n}']=E['base'].go(f,mv,n,clear=True)
    for k in ('placebo','lmr','prune'): R[k]=E[k].go(f,mv,GAME,clear=True)
    for k in ('base','lmr','other'):
        if over(): return None
        a=E[k].go(f,mv,DEEP,clear=True); b=a if a['m']==pl else E[k].go(f,mv,DEEP,only=pl,clear=True); R['deep-'+k]=dict(a,played=b['s'])
    return dict({k:v for k,v in t.items() if k!='mv'},nply=len(mv),R=R)
if __name__=='__main__':
    m=sys.argv[1]
    cfg=json.load(open(sys.argv[3]))
    if m=='stage1':
        G=games(sys.argv[2]); random.Random(3).shuffle(G); L=[g for g in G if g['res']==0]; O=[g for g in G if g['res']>0]; q=lambda s,x:[g for g in x if g['split']==s]; a,b=q('dev',L),q('test',L)
        T=a+q('dev',O)[:len(a)]+b+q('test',O)[:len(b)]; T=T[:int(arg('--limit',len(T)))]; print('games',len(G),'lost',len(L),'dev',len(a)); run(T,sys.argv[4],lambda:dict(e=Eng(cfg)),s1)
    elif m=='stage2':
        o=json.load(open(C/'cfg/g3-n13.json')); T=[t for t in moments([json.loads(l) for l in open(sys.argv[2])]) if t['split']==arg('--split','dev')]; print('moments',collections.Counter((t['cls'],t['split']) for t in T))
        run(T,sys.argv[4],lambda:dict(base=Eng(cfg),placebo=Eng(cfg,AspDelta=15),lmr=Eng(cfg,**LMR),prune=Eng(cfg,**PRUNE),other=Eng(o)),s2)
