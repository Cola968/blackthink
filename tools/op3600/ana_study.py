"""label study: error of each budget against the 200k search (same teacher), cleared engine; g = label as made in the game (warm tables, 2500 nodes)"""
import glob,numpy as np
R=[l.strip().split('|') for f in glob.glob('study/study-*.txt') for l in open(f)]
R=[r for r in R if len(r)==12]; N=['static','100','1000','2500','5000','10000','40000']
t=np.array([r[0] for r in R]); g=np.array([int(r[2]) for r in R]); X=np.array([[int(x) for x in r[3:11]] for r in R]).clip(-4000,4000); q=np.array([r[11]=='q' for r in R]); ref=X[:,7]
pc=np.array([sum(c.isalpha() for c in r[1].split()[0]) for r in R]); S=lambda x:1/(1+np.exp(-x/400.))
print(len(R),'samples, types',{k:int((t==k).sum()) for k in 'rse'},'unique',len({r[1] for r in R}),'pieces>20/12-20/<12',(pc>20).mean().round(2),((pc<=20)&(pc>=12)).mean().round(2),(pc<12).mean().round(2),'|ref|<100',(abs(ref)<100).mean().round(2),'best move at 200k quiet',q.mean().round(3))
rng=np.random.default_rng(1); B=rng.integers(0,len(R),(1000,len(R)))
def row(n,v,m=slice(None)):
    e=(S(v)-S(ref))[m]**2; b=e[B].mean(1) if isinstance(m,slice) else None
    d=(v-ref)[m]; print(f'{n:>8} MSE(sigmoid) {e.mean():.6f}'+(f' [{np.quantile(b,.025):.6f},{np.quantile(b,.975):.6f}]' if b is not None else ''),'MAE cp %.1f median %.1f'%(abs(d).mean(),np.median(abs(d))),'bias %.1f'%d.mean(),'>=100cp %.3f'%(abs(d)>=100).mean(),'corr %.4f'%np.corrcoef(S(v)[m],S(ref)[m])[0,1])
for i,n in enumerate(N): row(n,X[:,i])
row('game2500',g)
for k in 'rse': print('type',k); [row(N[i],X[:,i],t==k) for i in (3,4,5)]
for nm,m in (('ref best quiet',q),('ref best tactical',~q),('pieces>20',pc>20),('pieces<12',pc<12)): print(nm,int(m.sum())); [row(N[i],X[:,i],m) for i in (3,4,5)]
# tactical instability: static against a 100-node search; how much label error sits in the unstable share
u=abs(S(X[:,0])-S(X[:,1])); 
for f in (.05,.1,.2):
    m=u>=np.quantile(u,1-f); e=(S(X[:,3])-S(ref))**2; print('most unstable %.0f%% hold %.0f%% of the 2500-node error; rest MSE %.6f'%(f*100,100*e[m].sum()/e.sum(),e[~m].mean()))
