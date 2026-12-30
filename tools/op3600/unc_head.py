"""Own idea: can the net itself tell how unsure its evaluation is? Frozen net, small extra output on the 32 inner features -> expected |label - evaluation| in centipawns.
Search margins (futility, reverse futility, reductions) could then grow and shrink with the position. unc_head.py ckpt [steps]; prints how well predicted and real errors agree on validation data"""
import glob,json,os,sys,numpy as np,torch,torch.nn.functional as F
import train_a4 as A
ck=sys.argv[1]; steps=int(sys.argv[2]) if len(sys.argv)>2 else 3000; att='thr' in torch.load(ck,map_location='cpu',weights_only=True)['model']
if att: import train_thr as T
c=torch.load(ck,map_location='cuda',weights_only=True); n=(T if att else A).Net(c['hidden']).cuda(); n.load_state_dict(c['model']); n.requires_grad_(False); dec=(T if att else A).decode
def inner(r):
    """evaluation (cp), inner activations, bucket, label"""
    keep={}; e=torch.einsum
    def spy(eq,a,w): keep['a']=a; return e(eq,a,w)
    torch.einsum=spy
    try: *x,sc,_=dec(r); y=n(*x)*400
    finally: torch.einsum=e
    return y,keep['a'],x[3],sc
W=torch.nn.Parameter(torch.randn(8,64,32,device='cuda')*.1); U=torch.nn.Parameter(torch.zeros(8,64,device='cuda')+.2); O=torch.nn.Parameter(torch.zeros(8,64,device='cuda')+.05); b=torch.nn.Parameter(torch.zeros(8,device='cuda')+.5)
def head(a,k): return F.softplus((((torch.einsum('ni,nji->nj',a,W[k])+U[k]).clamp(0,1))*O[k]).sum(1)*8+b[k])*30
f=sorted(glob.glob('pack-new/t*.btd')); d=np.concatenate([np.fromfile(x,np.uint8,count=32*1_500_000).reshape(-1,32) for x in f[:6]]); d=torch.from_numpy(d).cuda(); opt=torch.optim.Adam([W,U,O,b],2e-3)
for i in range(steps):
    for g in opt.param_groups: g['lr']=2e-3*(1-i/steps)+1e-5
    r=d[torch.randint(len(d),(16384,),device='cuda')]
    with torch.no_grad(): y,a,k,sc=inner(r); t=(y-sc).abs().clamp(max=400); ok=(sc.abs()<700)
    l=((head(a,k)-t).abs()*ok).mean(); opt.zero_grad(); l.backward(); opt.step()
P=[];Q=[];Y=[]
with torch.no_grad():
    for v in sorted(glob.glob('pack-g3/v*.btd')):
        r=np.fromfile(v,np.uint8).reshape(-1,32); r=torch.from_numpy(r[::max(1,len(r)//100000)].copy()).cuda()
        for j in range(0,len(r),16384): y,a,k,sc=inner(r[j:j+16384]); ok=sc.abs()<700; P.append(head(a,k)[ok]); Q.append((y-sc).abs()[ok]); Y.append(y.abs()[ok])
p,q,y=[torch.cat(x).cpu().numpy() for x in (P,Q,Y)]; o=np.argsort(p); rk=lambda x:np.argsort(np.argsort(x))
print('positions',len(p),'rank correlation predicted/real error %.3f, |evaluation|/real error %.3f'%(np.corrcoef(rk(p),rk(q))[0,1],np.corrcoef(rk(y),rk(q))[0,1])); print('by predicted uncertainty (tenths): predicted median | real median | real 90 %')
for z in np.array_split(o,10): print('%6.1f %6.1f %6.1f'%(np.median(p[z]),np.median(q[z]),np.quantile(q[z],.9)))
torch.save(dict(W=W.data,U=U.data,O=O.data,b=b.data,net=ck),'train/unc-head.pt')
