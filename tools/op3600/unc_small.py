"""small uncertainty heads on a frozen PLAIN net: linear, 8 units, 32 units; same batches. prints rank correlation with the real error on validation data and stores all heads. unc_small.py ckpt out.pt [steps]"""
import glob,sys,numpy as np,torch,torch.nn.functional as F
import train_a4 as A
ck,out=sys.argv[1:3]; steps=int(sys.argv[3]) if len(sys.argv)>3 else 2500; c=torch.load(ck,map_location='cuda',weights_only=True); n=A.Net(c['hidden']).cuda(); n.load_state_dict(c['model']); n.requires_grad_(False); e0=torch.einsum
def inner(r):
    keep={}
    def spy(eq,a,w): keep['a']=a; return e0(eq,a,w)
    torch.einsum=spy
    try: *x,sc,_=A.decode(r); y=n(*x)*400
    finally: torch.einsum=e0
    return y,keep['a'],x[3],sc
L=n.w2.shape[1]; torch.manual_seed(1); prm=lambda *s,k=0.,b=0.: torch.nn.Parameter(torch.randn(*s,device='cuda')*k+b)
H={'lin':[prm(8,L),prm(8,b=1.5)],**{f'h{u}':[prm(8,L,u,k=.1),prm(8,u,b=.2),prm(8,u,b=.4/u),prm(8,b=.5)] for u in (8,32)}}
def pred(h,a,k):
    if len(h)==2: return F.softplus((a*h[0][k]).sum(1)+h[1][k])*30
    return F.softplus(((e0('ni,nij->nj',a,h[0][k])+h[1][k]).clamp(0,1)*h[2][k]).sum(1)*8+h[3][k])*30
f=sorted(glob.glob('pack-new/t*.btd'))[:6]; d=torch.from_numpy(np.concatenate([np.fromfile(x,np.uint8,count=32*1_000_000).reshape(-1,32) for x in f])).cuda(); opt=torch.optim.Adam([p for h in H.values() for p in h],2e-3)
for i in range(steps):
    for g in opt.param_groups: g['lr']=4e-3*(1-i/steps)+1e-5
    r=d[torch.randint(len(d),(8192,),device='cuda')]
    with torch.no_grad(): y,a,k,sc=inner(r); t=(y-sc).abs().clamp(max=400); ok=sc.abs()<700
    l=sum(((pred(h,a,k)-t).abs()*ok).mean() for h in H.values()); opt.zero_grad(); l.backward(); opt.step()
P={h:[] for h in H}; Q=[];Y=[];K=[]
with torch.no_grad():
    for v in sorted(glob.glob('pack-g3/v*.btd')):
        r=np.fromfile(v,np.uint8).reshape(-1,32); r=torch.from_numpy(r[::max(1,len(r)//30000)].copy()).cuda()
        for j in range(0,len(r),8192):
            y,a,k,sc=inner(r[j:j+8192]); ok=sc.abs()<700; Q.append((y-sc).abs()[ok]);Y.append(y.abs()[ok]);K.append(k[ok])
            for h in H: P[h].append(pred(H[h],a,k)[ok])
z=lambda x:torch.cat(x).cpu().numpy(); q,y,k=z(Q),z(Y),z(K); rk=lambda x:np.argsort(np.argsort(x)); co=lambda a,b:np.corrcoef(rk(a),rk(b))[0,1]; print(len(q),'|evaluation| %.3f'%co(y,q))
for h in H:
    p=z(P[h]); o=np.argsort(p); print(h,'rank correlation %.3f'%co(p,q),'mean abs %.2f'%np.abs(p-q).mean(),'by bucket',[round(co(p[k==b],q[k==b]),2) for b in range(8)],'quantiles',np.quantile(p,[.05,.25,.5,.75,.95]).round(1),'real median per fifth',[round(float(np.median(q[s])),1) for s in np.array_split(o,5)])
torch.save(dict(heads={h:[p.data.cpu() for p in v] for h,v in H.items()},net=ck),out)
