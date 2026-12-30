"""Exports a checkpoint after ordering the product neurons by how often they are active (more all-zero 4-byte groups, same function).
usage: finalize_a4.py ckpt out.bnn"""
import os,sys,numpy as np,torch
import train_thr as T
torch.set_num_threads(3)
c=torch.load(sys.argv[1],map_location='cpu',weights_only=True); n=T.Net(c['hidden']); n.load_state_dict(c['model']); H=c['hidden']; h=H//2
r=torch.from_numpy(np.concatenate([np.fromfile(f'pack-all/v{k}.btd',dtype=np.uint8).reshape(-1,32)[::120] for k in (14,16)]).copy()); fs,fn,off,b,ts,tn,toff,sc,_=T.decode(r)
def active(net):
    w,b0,_=net.weights(); z=[]
    for f,t in ((fs,ts),(fn,tn)):
        a=(torch.nn.functional.embedding_bag(f,w,off,mode="sum")+b0+sum(torch.nn.functional.pad(torch.nn.functional.embedding_bag(x,net.thr.clamp(-T.WMAX,T.WMAX),toff,mode="sum"),(0,H-net.thr.shape[1])) for x in t)).clamp(0,1); z.append((a[:,:h]*a[:,h:]*255*255/512).floor()>0)
    return z
with torch.no_grad():
    l0=T.loss_of(n,r,0.0).item(); z=active(n); g=lambda z:np.mean([x.view(len(x),h//4,4).any(2).float().mean().item() for x in z])
    print('active neurons %.3f, groups before %.3f'%(np.mean([x.float().mean().item() for x in z]),g(z)),end=' ')
    v=z[0].float().mean(0)+z[1].float().mean(0); k=min(n.thr.shape[1],h); p=torch.cat([torch.argsort(v[:k],descending=True),k+torch.argsort(v[k:],descending=True)]); full=torch.cat([p,p+h])
    n.thr.data=n.thr.data[:,full if n.thr.shape[1]==H else p[:k]]   # units with attacks stay in front
    for q in (n.ft,n.fac): q.data=q.data[:,full]
    n.b0.data=n.b0.data[full]; n.w1.data=n.w1.data[:,:,full]
    z=active(n); print('after %.3f, loss %.6f -> %.6f'%(g(z),l0,T.loss_of(n,r,0.0).item()))
T.export(n,sys.argv[2])
