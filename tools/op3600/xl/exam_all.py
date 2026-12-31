"""exam 2 for all finished pilots: single nets and means, one pass. exam_all.py -> xl/exam2-ensemble.json (weighted over all exam files, squared error x 1000, intervals from 1,000 resamples of 2,000-row blocks)"""
import json,sys,numpy as np,torch; from pathlib import Path
C=Path(__file__).resolve().parents[1]; sys.path[:0]=[str(C/'xl'),str(C)]; import xl
F=[C/f for f in json.load(open(C/'xl/exam2.json'))]; r=torch.cat([xl.rows(f) for f in F]); t=xl.target(r)[0].cpu().numpy(); P={}
for d in sorted((C/'xl/runs2').iterdir()):
    if not (d/'teacher.pt').exists(): continue
    k=torch.load(d/'teacher.pt',map_location=xl.DEV,weights_only=True); m=xl.make(k['kind']).to(xl.DEV); m.load_state_dict(k['model'])
    with torch.no_grad(): P[d.name]=xl.predict(m,r).float().cpu().numpy(); del m
one=[k for k in P if 'seed2' not in k]; M={**P}; mean=lambda ks: sum(P[k] for k in ks)/len(ks)
M['mean of the two ctl768 seeds']=mean(['ctl768','ctl768-seed2']); M['mean of all without graph']=mean([k for k in P if k not in('graph','tform')]); M['mean of all']=mean(list(P)); M['mean of one per design']=mean(one)
if 'graph' in P: M['mean ctl768+graph']=mean(['ctl768','graph'])
E={k:1e3*(v-t)**2 for k,v in M.items()}; n=len(t); B=n//2000; b={k:e[:B*2000].reshape(B,2000).mean(1) for k,e in E.items()}; i=np.random.default_rng(1).integers(0,B,(1000,B)); R=dict(rows=n)
for k,e in E.items(): g=(b[k]-b['ctl768'])[i].mean(1); R[k]=dict(error=round(float(e.mean()),3),against_ctl768=round(float((e-E['ctl768']).mean()),3),ci=[round(float(x),3) for x in np.quantile(g,[.025,.975])],tail=round(1e3*float((np.sqrt(e/1e3)>.25).mean()),3))
D=np.array([P[k]-t for k in P]); R['error correlation']={k:round(float(np.corrcoef(D[list(P).index('ctl768')],D[j])[0,1]),3) for j,k in enumerate(P)}
(C/'xl/exam2-ensemble.json').write_text(json.dumps(R,indent=1)); print(json.dumps(R))
