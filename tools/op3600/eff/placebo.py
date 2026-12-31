"""how much of the 'progress' in hard rows is only selection? placebo = two teachers of the same quality (ctl768, w1024: no progress between them)"""
import numpy as np,sys; from pathlib import Path
C=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(C/'xl')); import torch,xl as X
F=[f'pack-g4/v{i}.btd' for i in (33,35,36,37,39,40,44,45,46,47)]; a=np.concatenate([np.fromfile(C/f,np.uint8).reshape(-1,32) for f in F]); a=a[np.random.default_rng(78).permutation(len(a))[:20000]]; t=X.target(torch.from_numpy(a.copy()))[0].float().numpy()
S={n:1/(1+np.exp(-np.load(C/f'eff/ev-{n}.npy')/400)) for n in ('thr11','g4a','g4d')}; T={k:np.load(C/f'eff/te-{k}.npy') for k in ('ctl768','w1024','w1536','w2048','deep768','atk768')}; E={k:1e3*(v-t)**2 for k,v in {**S,**T}.items()}; n=len(t); rng=np.random.default_rng(1)
print('errors',{k:round(float(v.mean()),2) for k,v in E.items()})
def gain(x,y,rule,f=.1): j=np.argsort(-rule)[:int(n*f)]; g=E[x]-E[y]; b=[g[rng.choice(j,len(j))].sum()/n for _ in range(300)]; return f'{g[j].sum()/n:+.3f} +- {1.96*np.std(b):.3f} of {g.mean():+.3f}'
ref=1e3*(np.mean([T['w1536'],T['w2048'],T['deep768']],0)-t)**2   # teachers that are not part of the placebo pair
for x,y in (('thr11','g4d'),('thr11','g4a'),('g4a','g4d'),('ctl768','w1024'),('w1024','ctl768')):
    print(f'{x:7}->{y:7} top 10 % by own error {gain(x,y,E[x])} | by own error minus teacher error {gain(x,y,E[x]-ref)}')
D=1e3*(np.mean([S['g4a'],S['g4d']],0)-t)**2; print('mean of G4-A and G4-D',round(float(D.mean()),3)); M=np.mean(list(T.values()),0)
for w in (.2,.35,.5): print('G4-D with',w,'teacher mean',round(float((1e3*((1-w)*S['g4d']+w*M-t)**2).mean()),3))
