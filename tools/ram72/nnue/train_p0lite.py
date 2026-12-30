#!/usr/bin/env python3
"""Independent P0-Lite L1 descriptor trainer on exact G3-E04 trainer wrapper.
No training without matching hardened full-own-holdout gate. Synthetic selftest no training.
"""
import argparse,hashlib,pathlib,struct,sys
import numpy as np,torch,torch.nn.functional as F
import train_p0 as common
Q=127*64
def reference(board,persp):
    import chess
    from compact_feature_reference import is_passed,rel_rank
    ids=[]
    for rel,c in enumerate((persp,not persp)):
        p=list(board.pieces(chess.PAWN,c));ps=[s for s in p if is_passed(board,s,c)]
        def adjacent(s):return [t for t in p if abs(chess.square_file(t)-chess.square_file(s))==1]
        isolated=sum(not adjacent(s) for s in p)
        doubled=len(p)-len({chess.square_file(s) for s in p})
        connected=sum(any(rel_rank(t,c) in (rel_rank(s,c),rel_rank(s,c)-1) for t in adjacent(s)) for s in p)
        v=rel*42
        ids += [v+len(ps),v+9+max((rel_rank(s,c) for s in ps),default=0),
                v+16+isolated,v+25+doubled,v+33+connected]
    assert len(ids)==10 and all(0<=i<84 for i in ids)
    return ids

def descriptor(r):
    N=len(r);d=r.device
    occ=((r[:,:8].unsqueeze(-1)>>torch.arange(8,device=d))&1).reshape(N,64).bool()
    row,sq=occ.nonzero(as_tuple=True);cnt=occ.sum(1);off=cnt.cumsum(0)-cnt
    k=torch.arange(len(row),device=d)-off[row]
    nib=r[:,8:24][row,k>>1].long();code=torch.where((k&1)==1,nib>>4,nib&15)
    p=code%6==0
    m=torch.zeros((N,2,8,8),dtype=torch.bool,device=d)
    m[row[p],code[p]//6,sq[p]>>3,sq[p]&7]=True
    assert bool((code<12).all()) and bool((m.sum((2,3))<=8).all()) and not bool(m[:,:,0,:].any()|m[:,:,7,:].any())
    def adjacent(x):
        o=torch.zeros_like(x);o[:,:,1:] |= x[:,:,:-1];o[:,:,:-1] |= x[:,:,1:];return o
    ff=[];ranks=torch.arange(8,device=d).view(1,8,1)
    for c in range(2):
        own=m[:,c];enemy=m[:,1-c];adj=adjacent(own)
        en=(enemy|adjacent(enemy)).long()
        ahead=en.flip(1).cumsum(1).flip(1)-en if c==0 else en.cumsum(1)-en
        ps=own&(ahead==0);rank=ranks if c==0 else 7-ranks
        advanced=(ps.long()*rank).amax((1,2))
        isolated=(own&~adj.any(1,keepdim=True)).sum((1,2))
        doubled=(own.sum(1)-1).clamp(min=0).sum(1)
        conn=adj.clone()
        if c==0:conn[:,1:,:]|=adj[:,:-1,:]
        else: conn[:,:-1,:]|=adj[:,1:,:]
        connected=(own&conn).sum((1,2))
        ff.append(torch.stack([ps.sum((1,2)),9+advanced,16+isolated,25+doubled,33+connected],1))
    v=torch.stack(ff,1);stm=r[:,27].long();assert bool((stm<=1).all())
    batch=torch.arange(N,device=d)
    return torch.cat((v[batch,stm],42+v[batch,1-stm]),1)

def init(net,model):
    expected=net.state_dict();actual=set(model);missing=set(expected)-actual
    if missing=={'pl'} and actual==set(expected)-{'pl'}:
        assert all(expected[k].shape==model[k].shape for k in actual)
        r=net.load_state_dict(model,strict=False);assert r.missing_keys==['pl'] and not r.unexpected_keys
        assert torch.count_nonzero(net.pl)==0
    else:
        assert actual==set(expected) and all(expected[k].shape==model[k].shape for k in actual)
        net.load_state_dict(model,strict=True)

def create_arm(A):
    Base=A.Net
    class PL(Base):
        def __init__(s,H,seed=1):super().__init__(H,seed);s.pl=torch.nn.Parameter(torch.zeros(8,84,16))
        def forward(s,fs,fn,off,bucket,ids):
            w,b0,w1=s.weights();h=s.H//2
            def side(f):
                a=(F.embedding_bag(f,w,off,mode='sum')+b0).clamp(0,1)
                return a[:,:h]*a[:,h:]*(255*255/512/127)
            x=torch.cat([side(fs),side(fn)],1);s.act=x.mean()
            x=x+((x.detach()*127+1e-4).floor()/127-x.detach());n=torch.arange(len(bucket),device=x.device)
            # Learned rows share existing L1 quant units, and no accumulator extra channels.
            pl=s.pl.clamp(-1,1);pl=pl+((pl.detach()*Q).round()/Q-pl.detach())
            extra=pl[bucket[:,None],ids].sum(1)
            y=F.linear(x,w1.reshape(A.B*A.L1,s.H),s.b1.reshape(-1)).view(-1,A.B,A.L1)[n,bucket]+extra
            a=torch.cat([y.clamp(0,1),(y*y).clamp(max=1)],1)
            z=(torch.einsum('ni,nij->nj',a,s.w2[bucket])+s.b2[bucket]).clamp(0,1)**2
            return (z*s.w3[bucket]).sum(1)+s.b3[bucket]
    def loss(net,r,lam,pw=2.):
        fs,fn,off,b,sc,wdl=A.decode(r);ids=descriptor(r)
        t=torch.sigmoid(sc/A.SCALE)*(1-lam)+wdl*lam
        return (torch.sigmoid(net(fs,fn,off,b,ids))-t).abs().pow(pw).mean()
    def export(net,path):
        with torch.no_grad():w,b0,w1=[x.double().cpu() for x in net.weights()]
        H=net.H; wt=(w*255).round().numpy().astype('<i2'); b=(b0*255).round().numpy().astype('<i2')
        p=(net.pl.detach().double().cpu().clamp(-1,1)*Q).round().numpy().astype('<i2')
        assert np.all(np.abs(b.astype(np.int64))+40*np.max(np.abs(wt.astype(np.int64)),axis=0)<=32767)
        assert np.max(np.abs(p.astype(np.int64)))<=Q
        w1i=(w1*64).round().numpy().astype(np.int8);f=lambda x:x.detach().float().cpu().numpy().astype('<f4').tobytes()
        pay=wt.tobytes()+b.tobytes()+p.tobytes()+w1i.reshape(A.B,A.L1,H//4,4).transpose(0,2,1,3).tobytes()+f(net.b1)+f(net.w2)+f(net.b2)+f(net.w3)+f(net.b3)
        pathlib.Path(path).write_bytes(b'BTPL'+struct.pack('<III',H,A.L1,A.L2)+hashlib.sha256(pay).digest()+pay)
    return PL,loss,export

def synthetic(A):
    import chess
    fens=[chess.STARTING_FEN,'8/5k2/8/8/PP6/P7/8/K7 w - - 0 1',
          '8/8/4k3/3p4/3P4/4K3/8/8 w - - 0 1','4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2',
          '8/8/4k3/8/8/4K3/8/8 b - - 0 1']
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
    ids=descriptor(raw)
    for i,b in enumerate(bs):assert ids[i].tolist()==reference(b,b.turn)
    PL,loss,export=create_arm(A);base=A.Net(768,7);net=PL(768,7);init(net,base.state_dict())
    fs,fn,fo,b,*_=A.decode(raw)
    with torch.no_grad():assert torch.equal(net(fs,fn,fo,b,ids),base(fs,fn,fo,b))
    loss(net,raw,0.).backward();assert net.pl.grad is not None and torch.isfinite(net.pl.grad).all()
    print('PASS PL descriptors, zero-init output equality and finite gradient; no optimizer step')

def main():
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--base',required=True);parser.add_argument('--arm',choices=('pl','control'),required=True)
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
    if o.arm=='pl':A.Net,A.loss_of,A.export=create_arm(A)
    sys.argv=[sys.argv[0]]+args;A.main()
if __name__=='__main__':main()
