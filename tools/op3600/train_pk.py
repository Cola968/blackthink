#!/usr/bin/env python3
"""BT-P (own idea, Operation 3700): a small net of its own for pawns and kings only. Its output (one value per accumulator unit) is added to the piece accumulator.
Pawns and kings change rarely, so the engine can keep the outputs in a table: extra knowledge for almost no time. Works with and without attack inputs (THR=0 off).
env PKH=hidden units (256,128). Arguments as train_a4.py"""
import os,sys
os.environ.setdefault('THR','1'); ATT=os.environ.get('PKATT','0')=='1'
import torch,torch.nn.functional as F
import train_a4 as A,train_thr as T
H1,H2=[int(x) for x in os.environ.get('PKH','256,128').split(',')]; PW=int(os.environ.get('PKW','0')); KINGS=os.environ.get('PKK','1')=='1'   # PKW: output width, on the first units of the second half; PKK=0: pawns only (many more table hits)
_dec=A.decode   # before T/A are patched
def pk_feats(r):
    """pawns and kings of both sides, seen from each perspective (turned, mirrored like the pieces): flat rows 0..255 with offsets"""
    d=r.device; N=len(r); bits=((r[:,:8].unsqueeze(-1)>>A.SH.to(d))&1).reshape(N,64).bool(); row,sq=bits.nonzero(as_tuple=True); cnt=bits.sum(1); off=torch.cumsum(cnt,0)-cnt
    k=torch.arange(len(row),device=d)-off[row]; nib=r[:,8:24][row,k>>1].long(); code=torch.where((k&1)==1,nib>>4,nib&15); stm=r[:,27].long(); kings=torch.zeros(N,2,dtype=torch.long,device=d); ki=code%6==5; kings[row[ki],code[ki]//6]=sq[ki]
    keep=(code%6==0)|(ki if KINGS else torch.zeros_like(ki)); row,sq,code=row[keep],sq[keep],code[keep]; c2=torch.bincount(row,minlength=N); o2=torch.cumsum(c2,0)-c2
    def f(p):
        m=56*p^(7*((kings[torch.arange(N,device=d),p]&7)>=4).long()); return ((code//6)!=p[row]).long()*128+(code%6==5).long()*64+(sq^m[row])
    return f(stm),f(1-stm),o2
class Net(T.Net if ATT else A.Net):
    def __init__(s,H,seed=1):
        super().__init__(H,seed); g=torch.Generator().manual_seed(seed+7); r=lambda *z:torch.randn(*z,generator=g)
        s.p1=torch.nn.Parameter(r(256,H1)*.1); s.c1=torch.nn.Parameter(torch.zeros(H1)+.1); s.p2=torch.nn.Parameter(r(H1,H2)*(1/H1**.5)); s.c2=torch.nn.Parameter(torch.zeros(H2)+.1); s.p3=torch.nn.Parameter(torch.zeros(H2,PW or H)); s.pk=None
    def vec(s,f,o):
        x=(F.embedding_bag(f,s.p1,o,mode='sum')+s.c1).clamp(0,1); x=(x@s.p2+s.c2).clamp(0,1); y=(x@s.p3).clamp(-2,2); y=y+((y.detach()*255).round()/255-y.detach()); return F.pad(y,(s.H//2,s.H//2-PW)) if PW else y
    def forward(s,*x):
        a,b,o=s.pk; v=[s.vec(a,o),s.vec(b,o)]; bag=F.embedding_bag; calls=[]
        w,b0,w1=s.weights(); h=s.H//2; att=len(x)==7
        if att: fs,fn,off,bucket,ts,tn,toff=x; tw=s.thr.clamp(-T.WMAX,T.WMAX); tw=tw+((tw.detach()*T.TQ).round()/T.TQ-tw.detach())
        else: fs,fn,off,bucket=x; ts=tn=()
        def side(f,t,p):
            z=bag(f,w,off,mode='sum')+b0+p
            for q in t: z=z+F.pad(bag(q,tw,toff,mode='sum'),(0,s.H-tw.shape[1]))
            z=z.clamp(0,1); return z[:,:h]*z[:,h:]*(255*255/512/127)
        x=torch.cat([side(fs,ts,v[0]),side(fn,tn,v[1])],1); s.act=x.mean(); x=x+((x.detach()*127+1e-4).floor()/127-x.detach()); n=torch.arange(len(bucket),device=x.device)
        y=F.linear(x,w1.reshape(A.B*A.L1,s.H),s.b1.reshape(-1)).view(-1,A.B,A.L1)[n,bucket]; a=torch.cat([y.clamp(0,1),(y*y).clamp(max=1)],1)
        z=(torch.einsum('ni,nij->nj',a,s.w2[bucket])+s.b2[bucket]).clamp(0,1)**2; return (z*s.w3[bucket]).sum(1)+s.b3[bucket]
def loss_of(net,r,lam,pw=2.0):
    *x,sc,wdl=(T.decode if ATT else _dec)(r); net.pk=pk_feats(r); t=torch.sigmoid(sc/A.SCALE)*(1-lam)+wdl*lam; return (torch.sigmoid(net(*x))-t).abs().pow(pw).mean()
if __name__=='__main__': A.Net,A.loss_of,A.export=Net,loss_of,(lambda n,p:None); A.main()   # engine file: only if the match-free check (validation) is good
