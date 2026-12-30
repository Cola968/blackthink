"""evaluation error by kind of position (own validation data, never the lost games themselves). weak_eval.py [--n PER_FILE] [--dev cuda|cpu] base=kind:ckpt name=kind:ckpt ...
kind: plain | att (width taken from the file) | pk (compact, pawns only) | attpk. Differences to the first net, paired, 95 % from 200 blocks. ens: mean of the evaluations of two nets given as a+b"""
import glob,sys,numpy as np,torch,os
os.environ.update(THR='1'); a=sys.argv[1:]; opt=lambda k,d:a.pop(a.index(k)+1) if k in a else d
n=int(opt('--n','40000')); dev=opt('--dev','cuda'); a=[x for x in a if x not in('--n','--dev')]
import importlib.util,train_a4 as A,train_thr as T
def _pk(att):   # base class of the pawn net depends on PKATT at import
    os.environ['PKATT']=att; q=importlib.util.spec_from_file_location('train_pk'+att,'train_pk.py'); m=importlib.util.module_from_spec(q); q.loader.exec_module(m); return m
P0,P1=_pk('0'),_pk('1'); dec=P0._dec
torch.set_num_threads(2); torch.set_grad_enabled(False)
R=[]
for v in sorted(glob.glob('pack-g3/v*.btd')): r=np.memmap(v,np.uint8,'r').reshape(-1,32); R.append(np.array(r[::max(1,len(r)//n)][:n]))
R=np.concatenate(R); R=R[np.random.default_rng(4).permutation(len(R))]
def boards(r):
    b=np.unpackbits(r[:,:8],axis=1,bitorder='little').astype(bool); B=np.full((len(r),64),12,np.uint8); row,sq=b.nonzero(); c=np.cumsum(b.sum(1))-b.sum(1); k=np.arange(len(row))-c[row]; nib=r[:,8:24][row,k>>1]; B[row,sq]=np.where(k&1,nib>>4,nib&15); return B
B=boards(R); V=np.array([0,3,3,5,9,0]*2+[0]); npm=V[B].sum(1); kw=(B==5).argmax(1)%8; kb=(B==11).argmax(1)%8; G=B.reshape(-1,8,8); wp=G==0; bp=G==6
def passed(own,opp):   # own moves towards higher ranks
    o=np.zeros(len(own),bool); near=opp.copy(); near[:,:,1:]|=opp[:,:,:-1]; near[:,:,:-1]|=opp[:,:,1:]; ahead=np.zeros_like(near)
    for r in range(6,-1,-1): ahead[:,r]=ahead[:,r+1]|near[:,r+1]
    return (own&~ahead).any((1,2))
pw=passed(wp,bp); pb=passed(bp[:,::-1],wp[:,::-1]); lock=(wp[:,:-1]&bp[:,1:]).sum((1,2)); mat=np.array([1,3,3,5,9,0,-1,-3,-3,-5,-9,0,0])[B].sum(1); q=(B==4).any(1)&(B==10).any(1)
K={'all':np.ones(len(B),bool),'opening/early middle (>46)':npm>46,'middle 27-46':(npm>26)&(npm<=46),'late 13-26':(npm>12)&(npm<=26),'ending <=12':npm<=12,'both queens':q,'passed pawns both sides':pw&pb,'no passed pawn':~pw&~pb,'blocked pairs 2-3':(lock>1)&(lock<4),'blocked pairs 4+':lock>3,'kings on opposite wings':(kw<4)!=(kb<4),'material unequal':mat!=0,
   'early middle + opposite wings':(npm>46)&((kw<4)!=(kb<4)),'early middle + blocked 2+':(npm>46)&(lock>1)}
def evals(kind,ck):
    c=torch.load(ck,map_location=dev,weights_only=True); m=c['model']; T.TW=m['thr'].shape[1] if 'thr' in m else 0
    P=P1 if 'thr' in m else P0
    if 'p3' in m: P.H1,P.H2=m['p2'].shape; P.PW=m['p3'].shape[1] if m['p3'].shape[1]<c['hidden'] else 0; P.KINGS=kind.endswith('K')
    P.ATT='thr' in m and 'p3' in m; N=(P.Net if 'p3' in m else T.Net if 'thr' in m else A.Net)(c['hidden']).to(dev); N.load_state_dict(m); o=[]; de=T.decode if 'thr' in m else dec
    for j in range(0,len(R),16384):
        r=torch.from_numpy(R[j:j+16384]).to(dev); *x,sc,_=de(r)
        if 'p3' in m: N.pk=P.pk_feats(r)
        o.append((N(*x),torch.sigmoid(sc/A.SCALE)))
    return torch.cat([x for x,_ in o]).float().cpu().numpy(),torch.cat([y for _,y in o]).float().cpu().numpy()
E={}; first=None; sg=lambda x:1/(1+np.exp(-x))
for z in a:
    name,s=z.split('=',1); L=[]
    for part in s.split('+'): y,t=evals(*part.split(':',1)); L.append(y)
    E[name]=(sg(np.mean(L,0))-t)**2; first=first or name
print(f'{len(R)} positions; mean squared error x 1000 of {first}, change of the others in % [95 %]'); names=[k for k in E if k!=first]; print(f'{"kind":32} {"share":>6} {first:>9} '+' '.join(f'{k:>24}' for k in names)); blk=np.arange(len(R))%200
for k,m in K.items():
    b=E[first][m]; w=blk[m]; cnt=np.bincount(w,minlength=200); B0=np.bincount(w,b,200); o=[]
    for x in names:
        X=np.bincount(w,E[x][m],200); d=100*(X.sum()/B0.sum()-1); i=np.random.default_rng(1).integers(0,200,(400,200)); s=100*(X[i].sum(1)/B0[i].sum(1)-1); o.append(f'{d:+7.1f} [{np.quantile(s,.025):+6.1f},{np.quantile(s,.975):+6.1f}]')
    print(f'{k:32} {100*m.mean():5.1f}% {1000*b.mean():9.3f} '+' '.join(f'{z:>24}' for z in o),flush=True)
