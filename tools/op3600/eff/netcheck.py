"""health check of a playing net on real validation rows: weights at their limits, reserve of the 16-bit accumulator, dead or constant units, what the warm start left unused. netcheck.py CKPT [ROWS]   (CPU)"""
import os,sys,json; from pathlib import Path
C=Path(__file__).resolve().parents[1]; os.environ.setdefault('THR','1'); os.environ.setdefault('THRW','192'); os.environ.setdefault('THRS','4'); sys.path.insert(0,str(C)); ck,N=sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 24000
import numpy as np,torch,torch.nn.functional as F,train_thr as T
torch.set_num_threads(1); c=torch.load(ck,map_location='cpu',weights_only=True); n=T.Net(c['hidden']); n.load_state_dict(c['model']); H=c['hidden']; h=H//2; k=n.thr.shape[1]
fs=[np.fromfile(C/f,np.uint8).reshape(-1,32) for f in json.load(open(C/'xl/exam2.json'))]; r=np.concatenate(fs); r=torch.from_numpy(r[np.random.default_rng(7).choice(len(r),N,replace=False)].copy()); q=lambda x: float(x.float().mean())
with torch.no_grad():
    w,b0,w1=n.weights(); raw=n.ft+n.fac.repeat(len(n.ft)//len(n.fac),1); tw=(n.thr.clamp(-T.WMAX,T.WMAX)*T.TQ).round(); used=n.thr.abs().sum(1)>0
    print('main weights: at the limit %.6f %%, rounded to 0 %.1f %%, largest step %d of 505, bias largest %d'%(100*q(raw.abs()>=1.9799),100*q(w==0),int((w.abs()*255).round().max()),int((b0.abs()*255).round().max())))
    print('attack weights: rows used %.1f %%; in used rows at the limit (15) %.3f %%, >=12 %.3f %%, rounded to 0 %.1f %%'%(100*q(used),100*q(tw[used].abs()>=15),100*q(tw[used].abs()>=12),100*q(tw[used]==0)))
    print('dense layer 1: at the limit %.4f %%, rounded to 0 %.1f %%'%(100*q((w1*64).round().abs()>=127),100*q(w1==0)))
    lo=hi=0; on=torch.zeros(h); sat=torch.zeros(h); mx=torch.zeros(h); s1=torch.zeros(h); s2=torch.zeros(h); att=0; ov=0; Y=[torch.zeros(T.A.B,T.A.L1) for _ in range(3)]; Z=[torch.zeros(T.A.B,T.A.L2) for _ in range(3)]; bc=torch.zeros(T.A.B); tot=0; L=0
    for i in range(0,N,2000):
        fs_,fn,off,b,ts,tn,toff,sc,_=T.decode(r[i:i+2000]); X=[]; m=len(off)
        for f,t in ((fs_,ts),(fn,tn)):
            a=F.embedding_bag(f,w,off,mode='sum')+b0; e=sum(F.embedding_bag(x,tw/T.TQ,toff,mode='sum') for x in t); a=a+F.pad(e,(0,H-k)); lo=min(lo,float(a.min()*255)); hi=max(hi,float(a.max()*255)); u=a.clamp(0,1)
            x=torch.floor(u[:,:h]*u[:,h:]*(255*255/512)+1e-4); X.append(x/127); on+=(x>0).sum(0); sat+=(x>=126).sum(0); mx=torch.maximum(mx,x.max(0).values); s1+=x.sum(0); s2+=(x*x).sum(0); tot+=m
        att=max(att,int((torch.cat([toff,torch.tensor([len(ts[0])])]).diff()).max())); x=torch.cat(X,1); y=torch.einsum('ni,nji->nj',x,w1[b])+n.b1[b]; g=torch.cat([y.clamp(0,1),(y*y).clamp(max=1)],1); z=(torch.einsum('ni,nij->nj',g,n.w2[b])+n.b2[b])
        for j in range(T.A.B):
            v=b==j; bc[j]+=v.sum()
            if v.any(): Y[0][j]+=(y[v]<=0).sum(0); Y[1][j]+=(y[v]>=1).sum(0); Z[0][j]+=(z[v]<=0).sum(0); Z[1][j]+=(z[v]>=1).sum(0)
    p=on/tot; sd=(s2/tot-(s1/tot)**2).clamp(min=0).sqrt(); at=torch.arange(h)<k
    print('accumulator on',N,'rows: %d to %d (limit -32768..32767); worst case by bounds: 32 men x 505 + %d attacks seen x 60 + bias = %d'%(lo,hi,att,32*505+2*att*60+int((b0.abs()*255).max())))
    for nm,v in (('units with attacks',at),('other units',~at)): print(nm,int(v.sum()),': never active',int((p[v]==0).sum()),', active in <1 %%: %d, in <5 %%: %d, almost constant (sd<1 of 127) %d, mean activity %.3f, saturated %.5f'%(int((p[v]<.01).sum()),int((p[v]<.05).sum()),int((sd[v]<1).sum()),float(p[v].mean()),float((sat[v]/tot).mean())))
    ok=bc>200; print('positions per output group',bc.int().tolist()); print('layer 1 units off in >=99.5 %% of the rows of their group: %d of %d (the squared branch still works there); fully on: %d'%(int((Y[0][ok]/bc[ok,None]>=.995).sum()),int(ok.sum())*T.A.L1,int((Y[1][ok]/bc[ok,None]>=.995).sum())),'| layer 2 units off: %d of %d, fully on: %d'%(int((Z[0][ok]/bc[ok,None]>=.995).sum()),int(ok.sum())*T.A.L2,int((Z[1][ok]/bc[ok,None]>=.995).sum())))
