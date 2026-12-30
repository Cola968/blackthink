"""score scale of the external labels -> ours, on the same positions: quantiles of |label| against quantiles of |static value of G3-E04| (symmetric, monotone); check: median of our value per label"""
import json,sys,numpy as np,torch
from pathlib import Path
H=Path(__file__).resolve().parent; sys.path.insert(0,str(H.parent)); import train_a4 as A
D=Path(sys.argv[1]); rng=np.random.default_rng(5); m=np.memmap(D/'t80-train.btd',np.uint8,'r'); n=len(m)//32//4096; r=np.concatenate([np.array(m[j*131072:(j+1)*131072]).reshape(-1,32) for j in np.sort(rng.choice(n,500,replace=False))])
c=torch.load(H.parent/'train/g3/ema-04.pt',map_location='cuda',weights_only=True); net=A.Net(c['hidden']).cuda(); net.load_state_dict(c['model']); v=[]
with torch.no_grad():
    for i in range(0,len(r),65536): fs,fn,off,b,_,_=A.decode(torch.from_numpy(r[i:i+65536]).cuda()); v.append((net(fs,fn,off,b)*400).cpu().numpy())
v=np.concatenate(v); x=r[:,24:26].copy().view('<i2')[:,0].astype(float); res=r[:,26]/2; print(len(x),'positions; correlation of tanh values %.3f'%np.corrcoef(np.tanh(x/400),np.tanh(v/400))[0,1])
q=np.r_[np.linspace(0,.98,60),.985,.99,.995]; a,b=np.quantile(abs(x),q),np.quantile(abs(v),q); k=np.r_[True,np.diff(a)>0]; a,b=a[k],np.maximum.accumulate(b[k]); a[0]=b[0]=0; s=b[-1]/a[-1]; a=np.r_[a,32000]; b=np.r_[b,b[-1]+(32000-a[-2])*s]
X=np.r_[-a[:0:-1],a]; Y=np.r_[-b[:0:-1],b]; json.dump(dict(x=X.tolist(),y=Y.tolist(),rows=len(x)),open(H/'map.json','w'))
print('label -> ours (quantiles) | median of our value | mean result | sigmoid(ours/400)')
for t in (25,50,100,200,300,400,600,800,1000,1500,2500):
    z=abs(x-t)<=max(3,t*.04); print(t,round(np.interp(t,X,Y)),'|',round(np.median(v[z])),'| %.3f | %.3f'%(res[z].mean(),1/(1+np.exp(-np.interp(t,X,Y)/400))),int(z.sum()))
w=np.fromfile(D/'t80-val.btd',np.uint8,count=32*2000000).reshape(-1,32); sc=np.interp(w[:,24:26].copy().view('<i2')[:,0],X,Y).round().astype('<i2'); w[:,24:26]=sc[:,None].view(np.uint8); z=abs(sc.astype(int)); w=w[(z<4000)&((z<=1000)|(rng.random(len(z))<.125))]; w.tofile(H/'t80-val-scaled.btd'); print('validation rows',len(w))
