"""why does the soft limit of 3,000 use far more? iters.py ref K N (deep reference of the sampled positions, part K of N) | eval      input eff/iters.txt from the measuring build"""
import json,re,subprocess,sys,numpy as np
from pathlib import Path
C=Path(__file__).resolve().parents[1]; X=[]
for l in open(C/'eff/iters.txt'):
    k,keep,moves,fen,n,its=l.rstrip('\n').split('|'); I=[tuple(map(int,i.split(','))) for i in its.split(';') if i]; X.append(dict(k=k,keep=int(keep),fen=fen,n=int(n),I=I,moves=int(moves)))
G=[x for x in X if x['k']=='G' and x['I']]; O=[i for i,x in enumerate(X) if x['k']=='G' and x['fen'] and x['I']]
if sys.argv[1]=='ref':
    k,m=int(sys.argv[2]),int(sys.argv[3]); e=subprocess.Popen([str(C/'engines/n13/blackthink.exe')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); e.stdin.write(f"setoption name EvalFile value {(C/'engines/thrG4D.bnn').as_posix()}\nsetoption name Hash value 16\n"); R={}
    for i in O[k::m]:
        e.stdin.write(f"ucinewgame\nposition fen {X[i]['fen']}\ngo nodes 40000\n"); e.stdin.flush(); c=0
        for l in e.stdout:
            if (q:=re.search(r'score (cp|mate) (-?\d+)',l)) and 'bound' not in l: c=int(q[2]) if q[1]=='cp' else (3000 if int(q[2])>0 else -3000)
            if l.startswith('bestmove'): break
        R[i]=c
    json.dump(R,open(C/f'eff/iters-ref{k}.json','w')); print('ref',len(R)); sys.exit()
W=lambda s:1/(1+np.exp(-np.clip(np.asarray(s,float),-3000,3000)/400)); n=np.array([x['n'] for x in G]); print('searches',len(G),'mean',round(n.mean()),'median',int(np.median(n)),'90 %',int(np.quantile(n,.9)),'99 %',int(np.quantile(n,.99)),'max',n.max(),'| share of all nodes in searches over 9,000:',round(n[n>9000].sum()/n.sum(),3),'searches',round((n>9000).mean(),3))
prev=np.array([x['I'][-2][1] if len(x['I'])>1 else 0 for x in G]); last=np.array([x['I'][-1][1] for x in G]); cut=n>last; ov=np.maximum(n-3000,0); print('nodes before the last iteration',round(prev.mean()),'| last iteration',round((n-prev).mean()),'| above 3,000 on average',round(ov.mean()),'| searches ended by the hard limit',round(cut.mean(),4))
w=np.array([sum(i[4] for i in x['I']) for x in G]); wl=np.array([x['I'][-1][4] for x in G]); f=np.array([x['I'][-1][5]+x['I'][-1][6]>0 for x in G]); print('nodes in failed windows, all iterations',round(w.sum()/n.sum(),3),'| last iteration',round(wl.sum()/n.sum(),3),'| last iteration with a failed window',round(f.mean(),3)); chg=np.array([len(x['I'])>1 and x['I'][-1][3]!=x['I'][-2][3] for x in G]); sw=np.array([abs(W(x['I'][-1][2])-W(x['I'][-2][2]))>.03 if len(x['I'])>1 else False for x in G])
for t,m in (('window held, move kept',~f&~chg),('window failed, move kept',f&~chg),('window held, move changed',~f&chg),('window failed, move changed',f&chg),('value moved more than 0.03',sw)): print(f'  {t:30} searches {m.mean():.1%}  mean nodes {n[m].mean():.0f}  above 3,000 {ov[m].mean():.0f}  share of the overshoot {ov[m].sum()/ov.sum():.1%}')
g=np.array([x['I'][j][1]/x['I'][j-1][1] for x in G for j in range(1,len(x['I'])) if x['I'][j-1][1]>=1000]); print('growth of the total per depth from 1,000 nodes: median',round(float(np.median(g)),2),'mean',round(float(g.mean()),2),'90 %',round(float(np.quantile(g,.9)),2)); fr=1-np.array([x['moves']>1 for x in G]).mean(); print('only one legal move',round(float(fr),4),'nodes there',round(float(n[[x['moves']==1 for x in G]].sum()/n.sum()),4))
K=[(X[i],X[i+1]) for i in O if i+1<len(X) and X[i+1]['k']=='C' and X[i+1]['I']]; r=[]
for a,b in K:
    d=min(a['I'][-1][0],b['I'][-1][0]); r.append((next(i[1] for i in a['I'] if i[0]==d),next(i[1] for i in b['I'] if i[0]==d)))
r=np.array(r); print('reuse: same depth with the tables of the game',round(r[:,0].mean()),'nodes, with empty tables',round(r[:,1].mean()),'| depth reached',round(np.mean([a['I'][-1][0] for a,b in K]),2),round(np.mean([b['I'][-1][0] for a,b in K]),2))
R={}; [R.update({int(k):v for k,v in json.load(open(p)).items()}) for p in (C/'eff').glob('iters-ref*.json')]; J=[X[i] for i in O if i in R]; ref=W([R[i] for i in O if i in R]); rng=np.random.default_rng(1); B=rng.integers(0,len(J),(2000,len(J)))
def soft(I,s,hard=0,guard=0):
    """nodes used and score of a rule: soft limit s; hard cap: an iteration that would pass it is dropped (nodes = cap, value of the iteration before); guard: unstable iterations may run to guard x cap"""
    for j,i in enumerate(I):
        if hard and i[1]>hard and j:
            lim=hard*(guard if guard and (i[5]>0 or i[3]!=I[j-1][3]) else 1)
            if i[1]>lim: return lim,I[j-1][2]
        if i[1]>=s: return i[1],i[2]
    return I[-1][1],I[-1][2]
def pred(I,b,g):
    for i in I:
        if i[1]*g>b or i[1]>=3000: return i[1],i[2]
    return I[-1][1],I[-1][2]
T=[('soft %d'%s,lambda I,s=s:soft(I,s)) for s in (3000,2500,2000,1750,1500,1250,1000)]+[(f'soft {s} hard {h} guard {q}',lambda I,s=s,h=h,q=q:soft(I,s,h,q)) for s,h,q in ((3000,6000,0),(3000,6000,2),(2000,4000,0),(2000,4000,2),(1500,3000,0),(1500,3000,2),(1500,4500,0))]+[(f'no start if x{g} passes {b}',lambda I,b=b,g=g:pred(I,b,g)) for b,g in ((4000,1.6),(3000,1.6),(2500,1.6))]
b0=None
for t,q in T:
    z=[q(x['I']) for x in J]; m=np.mean([q(x['I'])[0] for x in G]); e=(W([y for _,y in z])-ref)**2*1e3; b0=e if b0 is None else b0; d=(e-b0)[B].mean(1); print(f'{t:34} nodes {m:6.0f}  speed x{n.mean()/m:.2f}  label error {e.mean():.2f}  against now {e.mean()-b0.mean():+.2f} [{np.quantile(d,.025):+.2f}, {np.quantile(d,.975):+.2f}]  over 0.25: {(e>62.5).mean():.4f}')
