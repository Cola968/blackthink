"""start positions for the generator from classes in which we lose points: weak_starts.py OUT.btd N IN.btd...   (own training rows only; result of the loss analysis of 30.12., the lost games themselves are not used)
classes with quotas: early middlegame 35, passed pawns on both sides 20, two or three blocked pawn pairs 20, kings on opposite wings 20, random middlegame 5 percent. |score| <= 150, at least 13 points of pieces,
no castling right can be lost: no king on its home square with a rook of its colour on a corner"""
import sys,numpy as np
from pathlib import Path
out,N=sys.argv[1],int(sys.argv[2]); g=np.random.default_rng(2026123005); V=np.array([0,3,3,5,9,0]*2+[0]); T={k:[] for k in 'epboR'}
def boards(r):
    b=np.unpackbits(r[:,:8],axis=1,bitorder='little').astype(bool); B=np.full((len(r),64),12,np.uint8); row,sq=b.nonzero(); c=np.cumsum(b.sum(1))-b.sum(1); k=np.arange(len(row))-c[row]; n=r[:,8:24][row,k>>1]; B[row,sq]=np.where(k&1,n>>4,n&15); return B
def passed(own,opp):
    o=opp.copy(); o[:,:,1:]|=opp[:,:,:-1]; o[:,:,:-1]|=opp[:,:,1:]; a=np.zeros_like(o)
    for r in range(6,-1,-1): a[:,r]=a[:,r+1]|o[:,r+1]
    return (own&~a).any((1,2))
F=sys.argv[3:]; per=int(60*N/len(F))
for f in F:
    a=np.memmap(f,np.uint8,'r').reshape(-1,32); s0=np.sort(g.choice(len(a)//512,min(per,len(a))//512,replace=False)); r=np.concatenate([np.array(a[i*512:i*512+512]) for i in s0])
    for q in range(0,len(r),200000):
        x=r[q:q+200000]; s=x[:,24:26].copy().view('<i2')[:,0].astype(int); x=x[np.abs(s)<=150]; B=boards(x); npm=V[B].sum(1); wk,bk=(B==5).argmax(1),(B==11).argmax(1); W3,B3=B==3,B==9
        ok=(npm>=13)&~((wk==4)&(W3[:,0]|W3[:,7]))&~((bk==60)&(B3[:,56]|B3[:,63])); x,B,npm,wk,bk=x[ok],B[ok],npm[ok],wk[ok],bk[ok]; G=B.reshape(-1,8,8); wp,bp=G==0,G==6
        pp=passed(wp,bp)&passed(bp[:,::-1],wp[:,::-1]); lk=(wp[:,:-1]&bp[:,1:]).sum((1,2)); op=((wk%8<4)!=(bk%8<4))&(npm>26)
        for k,m in (('e',npm>46),('p',pp),('b',(lk>1)&(lk<4)),('o',op),('R',npm>26)): T[k].append(x[m])
R=[]
for k,share in zip('epboR',(35,20,20,20,5)):
    z=np.concatenate(T[k]); n=N*share//100; print(k,'available',len(z),'taken',min(n,len(z))); R.append(z[g.permutation(len(z))[:n]])
R=np.concatenate(R); _,i=np.unique(np.concatenate([R[:,:24],R[:,27:28]],1),axis=0,return_index=True); R=R[i]; R=R[g.permutation(len(R))]; R.tofile(out); print('written',len(R),Path(out).name)
