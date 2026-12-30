"""trained BT-P net -> engine file "BTN6"; units ordered by activity (same function). finalize_pk.py ckpt out.bnn ; env as in training"""
import sys,struct,hashlib,numpy as np,torch,torch.nn.functional as F
import train_pk as P,train_a4 as A,train_thr as T
torch.set_num_threads(3); torch.set_grad_enabled(False)
c=torch.load(sys.argv[1],map_location='cpu',weights_only=True); n=P.Net(c['hidden']); n.load_state_dict(c['model']); H=n.H; h=H//2; w1=n.w1.data; act=torch.zeros(h)
r=torch.from_numpy(np.concatenate([np.fromfile(f'pack-all/v{k}.btd',dtype=np.uint8).reshape(-1,32)[::200] for k in (14,16)]).copy()); l0=P.loss_of(n,r,0.).item()
g=F.linear
def spy(x,w,b): act.add_((x[:,:h]>0).float().sum(0)+(x[:,h:]>0).float().sum(0)); return g(x,w,b)
P.F.linear=spy; P.loss_of(n,r,0.); P.F.linear=g
k=min(n.thr.shape[1],h) if P.ATT else 0; E=sorted({0,k,P.PW,h}); p=torch.cat([a+torch.argsort(act[a:b],descending=True) for a,b in zip(E,E[1:])]); full=torch.cat([p,p+h])
if P.ATT: n.thr.data=n.thr.data[:,full if n.thr.shape[1]==H else p[:k]]
n.p3.data=n.p3.data[:,p[:P.PW] if P.PW else full]
for q in (n.ft,n.fac): q.data=q.data[:,full]
n.b0.data=n.b0.data[full]; n.w1.data=n.w1.data[:,:,full]; print('loss %.6f -> %.6f'%(l0,P.loss_of(n,r,0.).item()))
w,b0,w1=[x.double() for x in n.weights()]; f=lambda x:x.float().numpy().astype('<f4').tobytes(); w1i=(w1*64).round().numpy().astype(np.int8)
tw=(F.pad(n.thr,(0,H-n.thr.shape[1])).double().clamp(-T.WMAX,T.WMAX)*T.TQ).round().numpy().astype(np.int8) if P.ATT else np.zeros((0,H),np.int8)
pay=(w*255).round().numpy().astype('<i2').tobytes()+(b0*255).round().numpy().astype('<i2').tobytes()+tw.tobytes()+w1i.reshape(A.B,A.L1,H//4,4).transpose(0,2,1,3).tobytes()+b''.join(map(f,(n.b1,n.w2,n.b2,n.w3,n.b3,n.p1,n.c1,n.p2,n.c2,n.p3)))
open(sys.argv[2],'wb').write(b'BTN6'+struct.pack('<IIIIIIII',H,A.L1,A.L2,len(tw)|(2<<28 if P.ATT and T.TS==4 else 0),P.H1,P.H2,P.PW or H,int(P.KINGS))+hashlib.sha256(pay).digest()+pay)
