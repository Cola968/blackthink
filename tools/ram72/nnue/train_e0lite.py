#!/usr/bin/env python3
"""Independent E0-Lite L1 descriptor trainer on exact G3-E04 trainer wrapper.
No training without matching hardened full-own-holdout gate. Synthetic selftest no training.
"""
import argparse,hashlib,pathlib,struct,sys
import numpy as np,torch,torch.nn.functional as F
import train_p0 as common
Q=127*64
def reference(board,persp):
    import chess
    from compact_feature_reference import is_passed,npm,dist
    if npm(board)>=16:return []
    a,b=board.king(persp),board.king(not persp)
    df=abs(chess.square_file(a)-chess.square_file(b));dr=abs(chess.square_rank(a)-chess.square_rank(b))
    klass=0 if df==0 and dr==2 else 1 if dr==0 and df==2 else 2 if df==dr==2 else 3
    ids=[dist(a,b),8+klass]
    for rel,owner in enumerate((persp,not persp)):
        goals=[chess.square(chess.square_file(q),7 if owner else 0) for q in board.pieces(chess.PAWN,owner) if is_passed(board,q,owner)]
        if goals:
            for j,king in enumerate((a,b)):ids.append(12+(2*rel+j)*8+min(dist(king,x) for x in goals))
    assert len(ids)<=6 and all(0<=i<44 for i in ids)
    return ids

def descriptor(r,bucket):
    N=len(r);d=r.device
    occ=((r[:,:8].unsqueeze(-1)>>torch.arange(8,device=d))&1).reshape(N,64).bool()
    row,sq=occ.nonzero(as_tuple=True);cnt=occ.sum(1);off=cnt.cumsum(0)-cnt
    k=torch.arange(len(row),device=d)-off[row]
    nib=r[:,8:24][row,k>>1].long();code=torch.where((k&1)==1,nib>>4,nib&15)
    p=code%6==0;ki=code%6==5
    m=torch.zeros((N,2,8,8),dtype=torch.bool,device=d)
    m[row[p],code[p]//6,sq[p]>>3,sq[p]&7]=True
    assert bool((code<12).all()) and bool((m.sum((2,3))<=8).all()) and not bool(m[:,:,0,:].any()|m[:,:,7,:].any())
    kings=torch.zeros((N,2),dtype=torch.long,device=d);kings[row[ki],code[ki]//6]=sq[ki]
    assert bool((torch.bincount(row[ki],minlength=N)==2).all())
    def adjacent(x):
        o=torch.zeros_like(x);o[:,:,1:] |= x[:,:,:-1];o[:,:,:-1] |= x[:,:,1:];return o
    df=((kings[:,0]&7)-(kings[:,1]&7)).abs();dr=((kings[:,0]>>3)-(kings[:,1]>>3)).abs()
    opposition=torch.where((df==0)&(dr==2),0,torch.where((dr==0)&(df==2),1,torch.where((df==2)&(dr==2),2,3)))
    ids=[torch.maximum(df,dr),8+opposition];valid=[torch.ones(N,dtype=torch.bool,device=d)]*2
    physical=[]
    files=torch.arange(8,device=d).view(1,8)
    for c in range(2):
        own=m[:,c];enemy=m[:,1-c];en=(enemy|adjacent(enemy)).long()
        ahead=en.flip(1).cumsum(1).flip(1)-en if c==0 else en.cumsum(1)-en
        goal=(own&(ahead==0)).any(1)
        vals=[]
        for j in range(2):
            k=kings[:,j]
            delta=torch.maximum((files-(k&7).unsqueeze(1)).abs(),((7 if c==0 else 0)-(k>>3)).abs().unsqueeze(1))
            vals.append(torch.where(goal,delta,8).amin(1))
        physical.append(torch.stack(vals,1))
    v=torch.stack(physical,1);stm=r[:,27].long();assert bool((stm<=1).all())
    batch=torch.arange(N,device=d)
    for rel in range(2):
        for j in range(2):
            x=v[batch,stm^rel,stm^j];valid.append(x<8);ids.append(12+(2*rel+j)*8+x.clamp(max=7))
    return torch.stack(ids,1),torch.stack(valid,1)&(bucket<2).unsqueeze(1)

def init(net,model):
    expected=net.state_dict();actual=set(model);missing=set(expected)-actual
    if missing=={'el'} and actual==set(expected)-{'el'}:
        assert all(expected[k].shape==model[k].shape for k in actual)
        r=net.load_state_dict(model,strict=False);assert r.missing_keys==['el'] and not r.unexpected_keys
        assert torch.count_nonzero(net.el)==0
    else:
        assert actual==set(expected) and all(expected[k].shape==model[k].shape for k in actual)
        net.load_state_dict(model,strict=True)

def create_arm(A):
    Base=A.Net
    class EL(Base):
        def __init__(s,H,seed=1):super().__init__(H,seed);s.el=torch.nn.Parameter(torch.zeros(2,44,16))
        def forward(s,fs,fn,off,bucket,ids,valid):
            w,b0,w1=s.weights();h=s.H//2
            def side(f):
                a=(F.embedding_bag(f,w,off,mode='sum')+b0).clamp(0,1)
                return a[:,:h]*a[:,h:]*(255*255/512/127)
            x=torch.cat([side(fs),side(fn)],1);s.act=x.mean()
            x=x+((x.detach()*127+1e-4).floor()/127-x.detach());n=torch.arange(len(bucket),device=x.device)
            # Learned rows share existing L1 quant units, and no accumulator extra channels.
            el=s.el.clamp(-1,1);el=el+((el.detach()*Q).round()/Q-el.detach())
            extra=(el[bucket.clamp(max=1)[:,None],ids]*valid.unsqueeze(2)).sum(1)
            y=F.linear(x,w1.reshape(A.B*A.L1,s.H),s.b1.reshape(-1)).view(-1,A.B,A.L1)[n,bucket]+extra
            a=torch.cat([y.clamp(0,1),(y*y).clamp(max=1)],1)
            z=(torch.einsum('ni,nij->nj',a,s.w2[bucket])+s.b2[bucket]).clamp(0,1)**2
            return (z*s.w3[bucket]).sum(1)+s.b3[bucket]
    def loss(net,r,lam,pw=2.):
        fs,fn,off,b,sc,wdl=A.decode(r);ids,valid=descriptor(r,b)
        t=torch.sigmoid(sc/A.SCALE)*(1-lam)+wdl*lam
        return (torch.sigmoid(net(fs,fn,off,b,ids,valid))-t).abs().pow(pw).mean()
    def export(net,path):
        with torch.no_grad():w,b0,w1=[x.double().cpu() for x in net.weights()]
        H=net.H; wt=(w*255).round().numpy().astype('<i2'); b=(b0*255).round().numpy().astype('<i2')
        p=(net.el.detach().double().cpu().clamp(-1,1)*Q).round().numpy().astype('<i2')
        assert np.all(np.abs(b.astype(np.int64))+40*np.max(np.abs(wt.astype(np.int64)),axis=0)<=32767)
        assert np.max(np.abs(p.astype(np.int64)))<=Q
        w1i=(w1*64).round().numpy().astype(np.int8);f=lambda x:x.detach().float().cpu().numpy().astype('<f4').tobytes()
        pay=wt.tobytes()+b.tobytes()+p.tobytes()+w1i.reshape(A.B,A.L1,H//4,4).transpose(0,2,1,3).tobytes()+f(net.b1)+f(net.w2)+f(net.b2)+f(net.w3)+f(net.b3)
        pathlib.Path(path).write_bytes(b'BTE0'+struct.pack('<III',H,A.L1,A.L2)+hashlib.sha256(pay).digest()+pay)
    return EL,loss,export

def synthetic(A):
    import chess
    fens=[chess.STARTING_FEN,'8/5k2/8/8/PP6/P7/8/K7 w - - 0 1',
          '8/8/4k3/3p4/3P4/4K3/8/8 w - - 0 1','4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2',
          '8/8/4k3/8/8/4K3/8/8 b - - 0 1',
          '8/7k/8/8/8/2BNQ3/8/K7 w - - 0 1','8/7k/8/8/8/3NN3/1RR5/K7 w - - 0 1']
    bs=[]
    for fen in fens:
        b=chess.Board(fen);bs.extend([b,b.mirror(),b.transform(chess.flip_horizontal)])
    def pack(b):
        o=bytearray(32);o[:8]=int(b.occupied).to_bytes(8,'little')
        for k,sq in enumerate(chess.scan_forward(b.occupied)):
            piece=b.piece_at(sq);p=piece.piece_type-1+6*int(not piece.color)
            o[8+(k>>1)] |= p << (4*(k&1))
        o[27]=int(not b.turn);return o
    raw=torch.tensor([list(pack(b)) for b in bs],dtype=torch.uint8)
    fs,fn,fo,b,*_=A.decode(raw)
    ids,valid=descriptor(raw,b)
    for i,board in enumerate(bs):assert ids[i][valid[i]].tolist()==reference(board,board.turn)
    EL,loss,export=create_arm(A);base=A.Net(768,7);net=EL(768,7);init(net,base.state_dict())
    fs,fn,fo,b,*_=A.decode(raw)
    with torch.no_grad():assert torch.equal(net(fs,fn,fo,b,ids,valid),base(fs,fn,fo,b))
    loss(net,raw,0.).backward();assert net.el.grad is not None and torch.isfinite(net.el.grad).all()
    print('PASS EL descriptors, zero-init output equality and finite gradient; no optimizer step')

def main():
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--base',required=True);parser.add_argument('--arm',choices=('el','control'),required=True)
    parser.add_argument('--selftest',action='store_true');parser.add_argument('--train-gate')
    o,args=parser.parse_known_args();A=common.load_base(pathlib.Path(o.base).resolve())
    A.p0_init=init
    if o.selftest:synthetic(A);return
    flags=[i for i,x in enumerate(args) if x=='--export-only' or x.startswith('--export-only=')]
    if flags:
        if len(flags)!=1 or args[flags[0]]!='--export-only' or flags[0]+1>=len(args) or not args[flags[0]+1] or args[flags[0]+1].startswith('-'):raise RuntimeError('invalid export-only invocation')
    else:
        if not o.train_gate:raise RuntimeError('training gate missing; quarantine never train')
        common.gate_validate(o.train_gate,args)
    if o.arm=='el':A.Net,A.loss_of,A.export=create_arm(A)
    sys.argv=[sys.argv[0]]+args;A.main()
if __name__=='__main__':main()
