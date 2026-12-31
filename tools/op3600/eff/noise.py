"""how much of the teacher error is only noise of our own labels? eff/noise.py search PART | eval
2 x 1,000 fresh exam rows (v33-v47, never trained on). stored label (3,000 nodes) against the same row searched again with cleared tables at 40,000 and 160,000 nodes (own engine, own net G3; a better estimate, not the truth). Then every pilot teacher, their mean and the students against stored and deep labels."""
import json,re,subprocess,sys,numpy as np,chess
from pathlib import Path
C=Path(__file__).resolve().parents[1]; F=[f'pack-g4/v{i}.btd' for i in (33,35,36,37,39,40,44,45,46,47)]; a=np.concatenate([np.fromfile(C/f,np.uint8).reshape(-1,32) for f in F]); a=a[np.random.default_rng(77).permutation(len(a))[:2000]]
def fen(r):
    b=chess.Board(None); o=int.from_bytes(r[:8].tobytes(),'little')
    for j,s in enumerate(chess.scan_forward(o)): p=int(r[8+j//2]>>(4*(j%2))&15); b.set_piece_at(s,chess.Piece(p%6+1,p<6))
    b.turn=bool(r[27]==0); return b.fen()
def engine(net):
    e=subprocess.Popen([str(C/'engines/n13/blackthink.exe')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True); e.stdin.write(f'setoption name EvalFile value {(C/net).as_posix()}\nsetoption name Hash value 16\n'); e.stdin.flush(); return e
if sys.argv[1]=='search':
    k=int(sys.argv[2]); e=engine('engines/g3-e04.bnn'); O=[]
    for r in a[k*1000:(k+1)*1000]:
        x=[]
        for n in (40000,160000)[:1 if len(O)%4 else 2]:
            e.stdin.write(f'ucinewgame\nposition fen {fen(r)}\ngo nodes {n}\n'); e.stdin.flush(); c=0
            for l in e.stdout:
                if (m:=re.search(r'score (cp|mate) (-?\d+)',l)) and 'bound' not in l: c=int(m[2]) if m[1]=='cp' else (3000 if int(m[2])>0 else -3000)
                if l.startswith('bestmove'): break
            x.append(c)
        O.append(x)
    json.dump(O,open(C/f'eff/noise-{k}.json','w')); print('done',len(O)); sys.exit()
sys.path.insert(0,str(C/'xl')); import torch, xl as X
r=torch.from_numpy(a.copy()).to(X.DEV); t=X.target(r)[0].float().cpu().numpy(); D=[x for k in (0,1) for x in json.load(open(C/f'eff/noise-{k}.json'))]; s=r[:,24:26].cpu().numpy().copy().view('<i2')[:,0]
S=lambda c: X.target(torch.cat([r[:,:24],torch.from_numpy(np.array(c,'<i2').view(np.uint8).reshape(-1,2).copy()).to(r.device),r[:,26:]],1))[0].float().cpu().numpy()
assert np.allclose(S(s),t); d=S([x[0] for x in D]); I=np.array([len(x)==2 for x in D]); dd=S([x[-1] for x in D]); P={}
for q in sorted((C/'xl/runs2').glob('*/teacher.pt')): z=torch.load(q,map_location=X.DEV,weights_only=True); m=X.make(z['kind']).to(X.DEV); m.load_state_dict(z['model']); P[q.parent.name]=X.predict(m,r,1024).cpu().numpy()
P['MEAN of all']=np.mean(list(P.values()),0); rng=np.random.default_rng(3); B=rng.integers(0,len(a),(2000,len(a)))
def line(n,x):
    e1,e2=(x-t)**2,(x-d)**2; e3=(x-dd)[I]**2; q=np.quantile(e2[B].mean(1),[.025,.975]); print(f'{n:16} to stored label {1e3*e1.mean():.3f} | to 40k {1e3*e2.mean():.3f} [{1e3*q[0]:.3f}, {1e3*q[1]:.3f}] | to 160k (500 rows) {1e3*e3.mean():.3f}')
line('stored label',t); line('40k search',d); [line(n,x) for n,x in P.items()]
M=P['MEAN of all']
for w in (.25,.5,.75): line(f'label+{w} MEAN',(1-w)*t+w*M)
e=(M-d)**2; o=np.sort(e)[::-1]; print('share of the squared error in the worst 5/10/20 % rows',[round(float(o[:int(len(o)*f)].sum()/o.sum()),3) for f in (.05,.1,.2)]); dis=np.std([v for k,v in P.items() if k!='MEAN of all'],0); rk=lambda v:np.argsort(np.argsort(v)); sp=lambda x,y:[np.corrcoef(rk(x),rk(y))[0,1]]
for n,x in (('disagreement of the teachers',dis),('|label - MEAN|',abs(t-M))): j=np.argsort(-x)[:len(x)//10]; print(n,'rank correlation with the real error',round(float(sp(x,e)[0]),3),'| top 10 % rows hold',round(float(e[j].sum()/e.sum()),3),'of the error')
f=(t-d)**2; print('top 10 % by |label - MEAN| hold',round(float(f[np.argsort(-abs(t-M))[:len(f)//10]].sum()/f.sum()),3),'of the LABEL error')

sh=np.abs(s); men=np.array([bin(int.from_bytes(x[:8].tobytes(),'little')).count('1') for x in a]); print('by score of the label',[(f'{lo}-{hi}',int(((sh>=lo)&(sh<hi)).sum()),round(1e3*float(e[(sh>=lo)&(sh<hi)].mean()),2)) for lo,hi in ((0,50),(50,150),(150,300),(300,600),(600,3000)) if ((sh>=lo)&(sh<hi)).any()]); print('by men',[(f'{lo}-{hi-1}',int(((men>=lo)&(men<hi)).sum()),round(1e3*float(e[(men>=lo)&(men<hi)].mean()),2)) for lo,hi in ((2,9),(9,15),(15,22),(22,28),(28,33))])
