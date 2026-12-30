"""external comparison of two own engines: both play the same openings against the same foreign engines at the same time, no resign and no draw rule, private net memory (BT_SHARED_NET unset).
ext_match.py NAME A.json B.json --tc T --rounds R --conc N(per side) --seed S [--book FILE] [--eval]   resumable; evaluation = every game counts, bootstrap over the openings (corrected 30.12. 19:54: the first version kept only one of two games with the same opponent, opening and colour)"""
import argparse,hashlib,json,os,random,re,subprocess,sys,threading,time
from collections import defaultdict
from pathlib import Path
C=Path(__file__).resolve().parent; W=C.parents[3]; FC=W/'fastchess/fastchess-windows-x86-64/fastchess.exe'; X=json.load(open(W/'ext-engines/bench-20261222/engines.json')); NW=0x08000000
ap=argparse.ArgumentParser(); a=ap.add_argument; a('name'); a('A'); a('B'); a('--tc',default='10+0.1'); a('--rounds',type=int,default=100); a('--conc',type=int,default=6); a('--seed',type=int,default=9601); a('--book',default=str(W/'books/UHO_Lichess_4852_v1.epd')); a('--eval',action='store_true'); o=ap.parse_args()
D=C/'matches'/o.name; D.mkdir(parents=True,exist_ok=True); os.environ.pop('BT_SHARED_NET',None)
F=[('stash-37',W/'ext-engines/stash-37.exe')]+[(n,Path(X[n]['path'])) for n in ('stockfish-11','obsidian-7.0','koivisto-8.0','plentychess-0.3.0','arasan-25.3')]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def evaluate():
    G={}
    for k in 'AB':
        p={}; R={'1-0':1.,'0-1':0.,'1/2-1/2':.5}
        for g in (D/f'{k}.pgn').read_text(encoding='utf-8',errors='replace').split('[Event ')[1:]:
            t=dict(re.findall(r'\[(\w+) "([^"]*)"\]',g))
            if t.get('Result') not in R: continue
            w=t['White']=='ME'; s=R[t['Result']]; q=(t['Black'] if w else t['White'],t['FEN'],int(t['Round']),w); assert q not in p,('game counted twice',q); p[q]=(s if w else 1-s,t.get('Termination',''))
        G[k]=p
    S=sorted(set(G['A'])&set(G['B'])); S=[q for q in S if q[:3]+(not q[3],) in set(G['A'])&set(G['B'])]
    if not len(S)==len(G['A'])==len(G['B']): print('INCOMPLETE: only pairs with both colours on both sides are counted')
    print('games A',len(G['A']),'B',len(G['B']),'common',len(S),'abnormal',sum(v[1] not in('normal','') for p in G.values() for v in p.values()))
    import math; elo=lambda x:-400*math.log10(1/min(max(x,1e-6),1-1e-6)-1); U=defaultdict(list)
    for q in S: U[q[:2]].append((G['A'][q][0],G['B'][q][0]))   # fastchess repeats openings between opponents and, after 300 rounds, for the same opponent: count every game, resample whole openings
    def st(u): z=[v for x in u for v in x]; m=[sum(v[i] for v in z)/len(z) for i in (0,1)]; return elo(m[0]),elo(m[1]),elo(m[0])-elo(m[1])
    def line(n,u): r=random.Random(7); b=[st([u[r.randrange(len(u))] for _ in u]) for _ in range(2000)]; q=st(u); ci=[(sorted(x[i] for x in b)[49],sorted(x[i] for x in b)[1949]) for i in range(3)]; print(f'{n:18} games {sum(map(len,u)):5}  A {q[0]:+7.1f} [{ci[0][0]:+.1f},{ci[0][1]:+.1f}]  B {q[1]:+7.1f} [{ci[1][0]:+.1f},{ci[1][1]:+.1f}]  A-B {q[2]:+6.1f} [{ci[2][0]:+.1f},{ci[2][1]:+.1f}]'); return q,ci
    for n,_ in F:
        u=[v for k,v in U.items() if k[0]==n]
        if u: line(n,u)
    q,ci=line('ALL',[[v for k,x in U.items() if k[1]==f for v in x] for f in sorted({k[1] for k in U})]); print('distinct openings',len({k[1] for k in U})); return dict(games=len(S)*2,A=round(q[0],1),B=round(q[1],1),diff=round(q[2],1),ci=[round(x,1) for x in ci[2]])
if o.eval: evaluate(); sys.exit()
E={k:json.loads(Path(p).read_text()) for k,p in (('A',o.A),('B',o.B))}
for n,p in F:
    want=X[n]['sha256'] if n in X else 'e5870280b8493831'
    if not sha(p).startswith(want): sys.exit(f'WRONG FILE {n}')
(D/('meta.json' if not (D/'meta.json').exists() else 'meta-resume.json')).write_text(json.dumps(dict(vars(o),engines={k:dict(e,sha=[sha(e['exe'])[:16],sha(e['net'])[:16]]) for k,e in E.items()},foreign={n:sha(p)[:16] for n,p in F}),indent=1))
def run(k):
    e=E[k]; cfg=D/f'{k}.json'
    if cfg.exists(): cmd=[str(FC),'-config',f'file={cfg}',f'outname={cfg}','stats=true']
    else:
        cmd=[str(FC),'-engine',f'cmd={e["exe"]}','name=ME',f'option.EvalFile={e["net"]}']+[f'option.{x}={v}' for x,v in e.get('opts',{}).items()]
        for n,p in F: cmd+=['-engine',f'cmd={p}',f'dir={p.parent}',f'name={n}']+(['option.OwnBook=false'] if n in ('arasan-25.3','koivisto-8.0') else [])
        cmd+=['-each','proto=uci','option.Hash=64','option.Threads=1',f'tc={o.tc}','timemargin=50','-tournament','gauntlet','-seeds','1','-openings',f'file={o.book}','format=epd','order=random','-srand',str(o.seed),'-games','2','-rounds',str(o.rounds),'-repeat','-recover',
              '-concurrency',str(o.conc),'-ratinginterval','200','-scoreinterval','2000','-pgnout',f'file={D/(k+".pgn")}','notation=uci','nodes=true','-config',f'outname={cfg}','-autosaveinterval','12']
    with open(D/f'{k}.log','a',encoding='utf-8') as f:
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,cwd=D,encoding='utf-8',errors='replace',creationflags=NW)
        for l in p.stdout:
            if l.startswith(('Info;','Position;','Moves;','Line;','Started game')) or (l.startswith('Finished game') and not re.search('loses on time|disconnect|illegal|stall',l)): continue
            f.write(l); f.flush()
            if l.startswith('Finished match'): threading.Timer(30,lambda:p.poll() is None and subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True)).start()
        p.wait()
t0=time.time(); T=[threading.Thread(target=run,args=(k,)) for k in 'AB']; [t.start() for t in T]; [t.join() for t in T]
x=''.join((D/f'{k}.log').read_text(encoding='utf-8') for k in 'AB'); r=dict(time=time.strftime('%F %T'),name=o.name,kind='external',tc=o.tc,min=round((time.time()-t0)/60,1),forfeits=x.count('loses on time'),disconnects=x.count('disconnect'),illegal=x.count('illegal'),warnings=x.count('Warning'),**evaluate()); print(json.dumps(r))
if o.rounds>=20: open(C/'results.jsonl','a').write(json.dumps(r)+'\n')
