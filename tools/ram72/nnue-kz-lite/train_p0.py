#!/usr/bin/env python3
"""P0 trainer wrapper for the exact G3-E04 handover train_a4.py; not a new experiment launcher.
No training without matching root-approved own-data and holdout gate, strict file hashes.
Usage: python train_p0.py --base path/train_a4.py --arm p0|control --selftest
       python train_p0.py --base ... --arm p0 --export-only ckpt --out net.bnn
       python train_p0.py --base ... --arm ... --train-gate validated.json [base trainer args]
"""
import argparse,hashlib,importlib.util,json,pathlib,struct,sys,types
import torch,torch.nn.functional as F,numpy as np
EXPECTED='2d951c66721de76aa951d7999e051ce248298f921e7c1136c7122064c75d4a11'
EMA='2adf6badde62b7227df50bf4ec81b06734d344b949e7ecfc352cce7c908a84bb'
WMAX=127/255
def sha(p):
    h=hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def one(s,a,b):
    if s.count(a)!=1:raise ValueError(f'not exact trainer anchor {a}')
    return s.replace(a,b)
def init(net,model):
    expected=net.state_dict(); actual=set(model); missing=set(expected)-actual
    if missing=={'p0'} and actual==set(expected)-{'p0'}:
        assert all(expected[k].shape==model[k].shape for k in actual)
        r=net.load_state_dict(model,strict=False);assert r.missing_keys==['p0'] and not r.unexpected_keys
        assert torch.count_nonzero(net.p0)==0
    else:
        assert actual==set(expected) and all(expected[k].shape==model[k].shape for k in actual)
        net.load_state_dict(model,strict=True)
def load_base(p):
    if sha(p)!=EXPECTED:raise ValueError('not exact source trainer from G3 handover')
    s=pathlib.Path(p).read_text()
    s=one(s,"a('--max-steps', type=int, default=0);","a('--max-steps', type=int, default=0); a('--steps',type=int,default=0);")
    s=one(s,'steps = n // o.batch * o.epochs; per = n // o.batch','steps = o.steps or n // o.batch * o.epochs; per = n // o.batch; assert per>0 and steps>0')
    s=one(s,"n.load_state_dict(c['model']); export(n, out)", "p0_init(n,c['model']); export(n, out)")
    s=one(s,"net.load_state_dict(torch.load(o.init, map_location=dev, weights_only=True)['model'])","p0_init(net,torch.load(o.init,map_location=dev,weights_only=True)['model'])")
    s=one(s,'[net.ft, net.fac, net.b0, net.w1, net.b1, net.w2, net.b2, net.w3, net.b3]','list(net.parameters())')
    # Validation collisions are errors, never silently overwritten across pack directories.
    s=one(s,'val = {f.stem:',"val = {str(f.resolve()):")
    a=types.ModuleType('g3_exact_control'); a.__file__=str(p);a.p0_init=init
    exec(compile(s,str(p),'exec'),a.__dict__);return a

def decode_features(r):
    """Own pawn tokens (STM and NSTM, identical offsets, multiset sorted by batch row)."""
    N=len(r);d=r.device
    bits=((r[:,:8].unsqueeze(-1)>>torch.arange(8,device=d))&1).reshape(N,64).bool()
    row,sq=bits.nonzero(as_tuple=True); cnt=bits.sum(1); off=torch.cumsum(cnt,0)-cnt
    k=torch.arange(len(row),device=d)-off[row];nib=r[:,8:24][row,k>>1].long()
    code=torch.where((k&1)==1,nib>>4,nib&15)
    assert bool((code<12).all())
    p=code%6==0
    masks=torch.zeros((N,2,8,8),dtype=torch.bool,device=d)
    masks[row[p],code[p]//6,sq[p]>>3,sq[p]&7]=True
    assert bool((masks.sum((1,2,3))<=16).all()) and not bool(masks[:,:,0,:].any()|masks[:,:,7,:].any())
    def adjacent(x):
        o=torch.zeros_like(x);o[:,:,1:] |= x[:,:,:-1];o[:,:,:-1] |= x[:,:,1:];return o
    ff=[]
    for c in range(2):
        own=masks[:,c];enemy=masks[:,1-c]; adj=adjacent(own)
        en=(enemy|adjacent(enemy)).long()
        ahead=en.flip(1).cumsum(1).flip(1)-en if c==0 else en.cumsum(1)-en
        conn=adj.clone()
        if c==0:conn[:,1:,:]|=adj[:,:-1,:]
        else: conn[:,:-1,:]|=adj[:,1:,:]
        flag=torch.stack((ahead==0,~adj.any(1,keepdim=True).expand_as(own),
                          (own.sum(1,keepdim=True)>=2).expand_as(own),conn),1)&own.unsqueeze(1)
        ff.append(flag)
    g,c,t,rank,f=torch.stack(ff,1).nonzero(as_tuple=True)
    rr=torch.where(c==0,rank,7-rank)
    assert bool(((rr>=1)&(rr<=6)).all())
    stm=r[:,27].long();assert bool((stm<=1).all())
    rel=(c!=stm[g]).long();base=t*6+rr-1
    counts=torch.bincount(g,minlength=N);offset=torch.cumsum(counts,0)-counts
    return base+rel*24,base+(1-rel)*24,offset

def create_arm(A):
    Base=A.Net
    class P0(Base):
        def __init__(s,H,seed=1): super().__init__(H,seed);s.p0=torch.nn.Parameter(torch.zeros(48,H))
        def forward(s,fs,fn,off,bucket,ps,pn,poff):
            w,b0,w1=s.weights();h=s.H//2
            tw=s.p0.clamp(-WMAX,WMAX);tw=tw+((tw.detach()*255).round()/255-tw.detach())
            def side(f,p):
                a=(F.embedding_bag(f,w,off,mode='sum')+b0+F.embedding_bag(p,tw,poff,mode='sum')).clamp(0,1)
                return a[:,:h]*a[:,h:]*(255*255/512/127)
            x=torch.cat([side(fs,ps),side(fn,pn)],1);s.act=x.mean()
            x=x+((x.detach()*127+1e-4).floor()/127-x.detach());n=torch.arange(len(bucket),device=x.device)
            y=F.linear(x,w1.reshape(A.B*A.L1,s.H),s.b1.reshape(-1)).view(-1,A.B,A.L1)[n,bucket]
            a=torch.cat([y.clamp(0,1),(y*y).clamp(max=1)],1)
            z=(torch.einsum('ni,nij->nj',a,s.w2[bucket])+s.b2[bucket]).clamp(0,1)**2
            return (z*s.w3[bucket]).sum(1)+s.b3[bucket]
    def loss(net,r,lam,pw=2.0):
        fs,fn,off,b,sc,wdl=A.decode(r);ps,pn,poff=decode_features(r)
        t=torch.sigmoid(sc/A.SCALE)*(1-lam)+wdl*lam
        return (torch.sigmoid(net(fs,fn,off,b,ps,pn,poff))-t).abs().pow(pw).mean()
    def export(net,path):
        with torch.no_grad(): w,b0,w1=[x.double().cpu() for x in net.weights()]
        H=net.H; wt=(w*255).round().numpy().astype('<i2'); b=(b0*255).round().numpy().astype('<i2')
        p=(net.p0.detach().double().cpu().clamp(-WMAX,WMAX)*255).round().numpy().astype(np.int8)
        assert np.all(np.abs(b.astype(np.int64))+40*np.max(np.abs(wt.astype(np.int64)),axis=0)+64*np.max(np.abs(p.astype(np.int64)),axis=0)<=32767)
        assert np.min(p)>=-127
        w1i=(w1*64).round().numpy().astype(np.int8);f=lambda x:x.detach().float().cpu().numpy().astype('<f4').tobytes()
        pay=wt.tobytes()+b.tobytes()+p.tobytes()+w1i.reshape(A.B,A.L1,H//4,4).transpose(0,2,1,3).tobytes()+f(net.b1)+f(net.w2)+f(net.b2)+f(net.w3)+f(net.b3)
        pathlib.Path(path).write_bytes(b'BTP0'+struct.pack('<III',H,A.L1,A.L2)+hashlib.sha256(pay).digest()+pay)
    return P0,loss,export
def synthetic(A):
    import chess
    from compact_feature_reference import p0
    fens=[chess.STARTING_FEN,'8/5k2/8/8/PP6/P7/8/K7 w - - 0 1',
          '8/8/4k3/3p4/3P4/4K3/8/8 w - - 0 1',
          '4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2',
          '8/8/4k3/8/8/4K3/8/8 b - - 0 1']
    bs=[]
    for fen in fens:
        b=chess.Board(fen)
        bs.extend([b,b.mirror(),b.transform(chess.flip_horizontal)])
    def pack(b):
        o=bytearray(32);o[:8]=int(b.occupied).to_bytes(8,'little')
        for k,sq in enumerate(chess.scan_forward(b.occupied)):
            piece=b.piece_at(sq);p=piece.piece_type-1+6*int(not piece.color)
            o[8+(k>>1)] |= p << (4*(k&1))
        o[27]=int(not b.turn);return o
    raw=torch.tensor([list(pack(b)) for b in bs],dtype=torch.uint8)
    ps,pn,off=decode_features(raw);ends=off.tolist()[1:]+[len(ps)]
    for i,b in enumerate(bs):
        assert sorted(ps[off[i]:ends[i]].tolist())==p0(b,b.turn)
        assert sorted(pn[off[i]:ends[i]].tolist())==p0(b,not b.turn)
    P0,loss,export=create_arm(A); base=A.Net(768,7);net=P0(768,7);init(net,base.state_dict())
    fs,fn,fo,b,*_=A.decode(raw)
    with torch.no_grad():
        assert torch.equal(net(fs,fn,fo,b,ps,pn,off),base(fs,fn,fo,b))
    # Nonzero p0 weight gets gradients; no optimizer step or model training here.
    loss(net,raw,0.).backward();assert net.p0.grad is not None and torch.isfinite(net.p0.grad).all()
    print('PASS synthetic P0 tensor parity, empty bags, zero-init base output bit equality, gradient finite')
def gate_validate(gate_path,argv):
    # This gate must be created by root only after actual full holdout clearance + owner approval.
    # This is an artifact integrity gate, not independent authority to fabricate a release.
    def require(ok,message):
        if not ok: raise RuntimeError(message)
    p=argparse.ArgumentParser(add_help=False)
    p.add_argument('--pack',nargs='+',required=True);p.add_argument('--out',required=True)
    p.add_argument('--init',required=True);p.add_argument('--steps',type=int,required=True)
    p.add_argument('--lam',type=float,default=0.);p.add_argument('--hidden',type=int,default=768)
    a,_=p.parse_known_args(argv)
    g=json.loads(pathlib.Path(gate_path).read_text())
    require(g.get('status')=='APPROVED_OWN_HOLDOUT_CLEARED' and g.get('own_labels_only') is True and g.get('holdout_complete') is True and g.get('owner_training_approved') is True,'training not released')
    receipt=g.get('holdout_receipt',{})
    require(isinstance(receipt.get('path'),str) and isinstance(receipt.get('sha256'),str) and sha(receipt['path'])==receipt['sha256'],'missing/changed holdout receipt')
    require(a.lam==0 and a.steps>0 and a.hidden==768 and sha(a.init)==EMA,'wrong H/EMA/steps/lambda')
    paths=[str(f.resolve()) for d in a.pack for kind in ('t*.btd','v*.btd') for f in sorted(pathlib.Path(d).glob(kind))]
    require(paths and len(paths)==len(set(paths)) and set(paths)==set(g['files']),'data inventory mismatch')
    require(any(pathlib.Path(f).name.startswith('t') for f in paths) and any(pathlib.Path(f).name.startswith('v') for f in paths),'missing train or validation')
    for f in paths:require(pathlib.Path(f).stat().st_size>0 and pathlib.Path(f).stat().st_size%32==0 and sha(f)==g['files'][f],'bad source file '+f)
    require(not pathlib.Path(a.out).exists(),'fresh independent output only; no implicit resume')
def main():
    parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--base',required=True);parser.add_argument('--arm',choices=('p0','control'),required=True)
    parser.add_argument('--selftest',action='store_true');parser.add_argument('--train-gate')
    o,args=parser.parse_known_args();A=load_base(pathlib.Path(o.base).resolve())
    if o.selftest:synthetic(A);return
    # A true nonempty export-only invocation is read-only with respect to training.
    # Reject duplicate/empty export flags, rather than accidentally entering base training.
    export_flags=[i for i,x in enumerate(args) if x=='--export-only' or x.startswith('--export-only=')]
    if export_flags:
        if len(export_flags)!=1 or args[export_flags[0]]!='--export-only' or export_flags[0]+1>=len(args) or not args[export_flags[0]+1] or args[export_flags[0]+1].startswith('-'):
            raise RuntimeError('invalid export-only invocation')
    else:
        if not o.train_gate:raise RuntimeError('training gate missing; quarantine never train')
        gate_validate(o.train_gate,args)
    if o.arm=='p0':A.Net,A.loss_of,A.export=create_arm(A)
    sys.argv=[sys.argv[0]]+args;A.main()
if __name__=='__main__':main()
