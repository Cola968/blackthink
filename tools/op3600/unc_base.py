"""does the uncertainty output beat simple knowledge? table of phase bucket x |evaluation| (fitted on one half) against the head, same positions of the other half"""
import glob,sys,numpy as np,torch
import train_a4 as A
torch.set_num_threads(2); u=torch.load('train/unc-head.pt',map_location='cpu',weights_only=True); c=torch.load(u['net'],map_location='cpu',weights_only=True); att='thr' in c['model']; M=A
if att: import train_thr as M
n=M.Net(c['hidden']); n.load_state_dict(c['model']); P,Q,Y,K=[],[],[],[]; e0=torch.einsum
print('net',u['net'])
with torch.no_grad():
    for v in sorted(glob.glob('pack-g3/v*.btd')):
        r=np.fromfile(v,np.uint8).reshape(-1,32); r=torch.from_numpy(r[::max(1,len(r)//8000)].copy()); keep={}
        def spy(eq,a,w): keep['a']=a; return e0(eq,a,w)
        torch.einsum=spy
        try: *x,sc,_=M.decode(r); y=n(*x)*400
        finally: torch.einsum=e0
        k=x[3]; p=torch.nn.functional.softplus((((e0('ni,nji->nj',keep['a'],u['W'][k])+u['U'][k]).clamp(0,1))*u['O'][k]).sum(1)*8+u['b'][k])*30; ok=sc.abs()<700
        P.append(p[ok]);Q.append((y-sc).abs()[ok]);Y.append(y.abs()[ok]);K.append(k[ok])
p,q,y,k=[torch.cat(z).numpy() for z in (P,Q,Y,K)]; g=np.random.default_rng(1).permutation(len(p)); h=g[:len(g)//2]; t=g[len(g)//2:]; ed=np.quantile(y,np.arange(.05,1,.05)); b=np.digitize(y,ed)
T=np.array([[np.median(q[h][(k[h]==i)&(b[h]==j)]) if ((k[h]==i)&(b[h]==j)).any() else np.median(q) for j in range(20)] for i in range(8)]); s=T[k[t],b[t]]
rk=lambda x:np.argsort(np.argsort(x)); co=lambda a,b:np.corrcoef(rk(a),rk(b))[0,1]
print(len(t),'rank correlation: head %.3f, table phase x |evaluation| %.3f'%(co(p[t],q[t]),co(s,q[t])))
res=np.zeros(len(t))
print('head inside equal table cells %.3f'%np.average([co(p[t][m],q[t][m]) for i in range(8) for j in range(20) if (m:=(k[t]==i)&(b[t]==j)).sum()>50],weights=[m.sum() for i in range(8) for j in range(20) if (m:=(k[t]==i)&(b[t]==j)).sum()>50]))
