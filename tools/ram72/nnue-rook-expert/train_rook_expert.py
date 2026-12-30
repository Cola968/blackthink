#!/usr/bin/env python3
"""BTRX own-label late-tail split, with frozen G3 common path. RESEARCH_ONLY.
No training without matching root-approved historical holdout receipt, frozen
EMA hash, source files and paired experiment configuration. EVAL_ONLY selftest.
"""
import argparse, hashlib, json, pathlib, struct, sys, types
import numpy as np
import torch
import torch.nn.functional as F

EXPECTED='2d951c66721de76aa951d7999e051ce248298f921e7c1136c7122064c75d4a11'
EMA='2adf6badde62b7227df50bf4ec81b06734d344b949e7ecfc352cce7c908a84bb'
TAIL=('w2','b2','w3','b3')

def sha(p):
    h=hashlib.sha256()
    with pathlib.Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def need(x,msg):
    if not x: raise RuntimeError(msg)
def one(s,a,b):
    need(s.count(a)==1,'trainer anchor changed: '+a)
    return s.replace(a,b)
def load_base(p):
    need(sha(p)==EXPECTED,'not exact G3 handover source')
    s=pathlib.Path(p).read_text()
    s=one(s,"a('--max-steps', type=int, default=0);","a('--max-steps', type=int, default=0); a('--steps',type=int,default=0);")
    s=one(s,'steps = n // o.batch * o.epochs; per = n // o.batch','steps = o.steps or n // o.batch * o.epochs; per = n // o.batch; assert per>0 and steps>0')
    s=one(s,"n.load_state_dict(c['model']); export(n, out)","init_tail(n,c['model']); export(n, out)")
    s=one(s,"net.load_state_dict(torch.load(o.init, map_location=dev, weights_only=True)['model'])","init_tail(net,torch.load(o.init,map_location=dev,weights_only=True)['model']); freeze(net)")
    s=one(s,'[net.ft, net.fac, net.b0, net.w1, net.b1, net.w2, net.b2, net.w3, net.b3]','[p for p in net.parameters() if p.requires_grad]')
    s=one(s,'net.ft.clamp_(-1.98, 1.98); net.w1.clamp_(-W1MAX, W1MAX); ','')
    s=one(s,'val = {f.stem:',"val = {str(f.resolve()):")
    a=types.ModuleType('g3_rook_expert_base');a.__file__=str(p);a.init_tail=init_tail;a.freeze=freeze
    exec(compile(s,str(p),'exec'),a.__dict__)
    return a
def init_tail(net,model):
    exp=net.state_dict(); actual=set(model)
    extra={'rx_'+x for x in TAIL}
    need(actual==set(exp) or actual==set(exp)-extra,'unexpected checkpoint parameter keys')
    need(all(model[k].shape==exp[k].shape and torch.isfinite(model[k]).all() for k in actual),'checkpoint shape or finite mismatch')
    if actual==set(exp): net.load_state_dict(model,strict=True); return
    need(set(exp)-actual==extra,'not a split network')
    copied={**model,**{'rx_'+k:model[k][1].detach().clone() for k in TAIL}}
    net.load_state_dict(copied,strict=True)
    for k in TAIL: need(torch.equal(getattr(net,'rx_'+k),getattr(net,k)[1]),'copy-start mismatch '+k)
def freeze(net):
    # All pre-existing non-bucket1 tails and all shared feature/hidden weights
    # are frozen; in both arms the only base parameters that can move are bucket1.
    for name,p in net.named_parameters():
        p.requires_grad_(name in TAIL or name in {'rx_'+x for x in TAIL})
        if name in TAIL:
            def mask(g):
                m=torch.zeros_like(g);m[1]=g[1];return m
            p.register_hook(mask)
def route(r):
    n=len(r);d=r.device
    occ=((r[:,:8].unsqueeze(-1)>>torch.arange(8,device=d))&1).reshape(n,64).bool()
    row,_=occ.nonzero(as_tuple=True);cnt=occ.sum(1);off=cnt.cumsum(0)-cnt
    k=torch.arange(len(row),device=d)-off[row]
    nib=r[:,8:24][row,k>>1].long();code=torch.where((k&1)==1,nib>>4,nib&15)
    need(bool((code<12).all()),'invalid packed code')
    counts=torch.bincount(row*12+code,minlength=n*12).reshape(n,12)
    return ((counts[:,5]==1)&(counts[:,11]==1)&(counts[:,3]==1)&(counts[:,9]==1)&
            ((counts[:,0]+counts[:,6])>0)&((counts[:,[1,2,4,7,8,10]]).sum(1)==0))
def create_arm(A):
    Base=A.Net
    class Rook(Base):
        def __init__(s,H,seed=1):
            super().__init__(H,seed)
            for k in TAIL:setattr(s,'rx_'+k,torch.nn.Parameter(getattr(s,k)[1].detach().clone()))
        def forward(s,fs,fn,off,bucket,rx):
            w,b0,w1=s.weights();h=s.H//2
            def side(f):
                a=(F.embedding_bag(f,w,off,mode='sum')+b0).clamp(0,1)
                return a[:,:h]*a[:,h:]*(255*255/512/127)
            x=torch.cat([side(fs),side(fn)],1);s.act=x.mean()
            x=x+((x.detach()*127+1e-4).floor()/127-x.detach());n=torch.arange(len(bucket),device=x.device)
            y=F.linear(x,w1.reshape(A.B*A.L1,s.H),s.b1.reshape(-1)).view(-1,A.B,A.L1)[n,bucket]
            a=torch.cat([y.clamp(0,1),(y*y).clamp(max=1)],1)
            # One selected tail, no interpolation or duplicate NNUE calculation.
            need(bool((bucket[rx]==1).all()),'route and parent bucket disagree')
            def pick(k):
                w=getattr(s,k)[bucket];extra=getattr(s,'rx_'+k)
                return torch.where(rx.reshape((len(rx),)+(1,)*(w.ndim-1)),extra,w)
            z=(torch.einsum('ni,nij->nj',a,pick('w2'))+pick('b2')).clamp(0,1)**2
            return (z*pick('w3')).sum(1)+pick('b3')
    def loss(net,r,lam,pw=2.):
        fs,fn,off,b,sc,wdl=A.decode(r); t=torch.sigmoid(sc/A.SCALE)*(1-lam)+wdl*lam
        return (torch.sigmoid(net(fs,fn,off,b,route(r)))-t).abs().pow(pw).mean()
    def export(net,path):
        with torch.no_grad():w,b0,w1=[x.double().cpu() for x in net.weights()]
        H=net.H; wt=(w*255).round().numpy().astype('<i2'); b=(b0*255).round().numpy().astype('<i2')
        need(np.all(np.abs(b.astype(np.int64))+40*np.max(np.abs(wt.astype(np.int64)),axis=0)<=32767),'overflow')
        w1i=(w1*64).round().numpy().astype(np.int8);need(np.max(np.abs(w1i.astype(np.int16)))<=63,'L1 bound')
        def f(x):
            v=x.detach().float().cpu().numpy().astype('<f4')
            need(np.isfinite(v).all() and (np.abs(v)<=1e4).all(),'invalid float')
            return v.tobytes()
        pay=wt.tobytes()+b.tobytes()+w1i.reshape(A.B,A.L1,H//4,4).transpose(0,2,1,3).tobytes()+f(net.b1)+b''.join(f(getattr(net,k)) for k in TAIL)+b''.join(f(getattr(net,'rx_'+k)) for k in TAIL)
        pathlib.Path(path).write_bytes(b'BTRX'+struct.pack('<III',H,A.L1,A.L2)+hashlib.sha256(pay).digest()+pay)
    return Rook,loss,export
def reference(board):
    import chess
    return (len(board.pieces(chess.ROOK,chess.WHITE))==len(board.pieces(chess.ROOK,chess.BLACK))==1 and
            bool(board.pawns) and not (board.knights|board.bishops|board.queens))
def fens():
    from test_rook_export import probes
    return probes()
def pack(b):
    import chess
    o=bytearray(32);o[:8]=int(b.occupied).to_bytes(8,'little')
    for k,sq in enumerate(chess.scan_forward(b.occupied)):
        piece=b.piece_at(sq);p=piece.piece_type-1+6*int(not piece.color)
        o[8+(k>>1)] |= p << (4*(k&1))
    o[27]=int(not b.turn);return o
def synthetic(A):
    bs=fens();raw=torch.tensor([list(pack(b)) for b in bs],dtype=torch.uint8)
    rx=route(raw);need(rx.tolist()==[reference(b) for b in bs],'Python route reference mismatch')
    need(0<int(rx.sum())<len(rx),'insufficient route coverage')
    Rook,loss,export=create_arm(A);base=A.Net(64,7);net=Rook(64,9);init_tail(net,base.state_dict())
    freeze(net);fs,fn,fo,b,*_=A.decode(raw)
    with torch.no_grad():need(torch.equal(net(fs,fn,fo,b,rx),base(fs,fn,fo,b)),'copy-start exact parity failed')
    loss(net,raw,0.).backward()
    for name,p in net.named_parameters():
        if name in TAIL:
            need(p.grad is not None and not p.grad[:1].count_nonzero() and not p.grad[2:].count_nonzero(),'wrong bucket gradient')
        elif name.startswith('rx_'): need(p.grad is not None and torch.isfinite(p.grad).all(),'bad expert gradient')
        else: need(p.grad is None,'unexpected shared gradient')
    print(f'EVAL_ONLY PASS {len(bs)} probes, {int(rx.sum())} routed; copy-start exact parity, frozen parameters and gradient masks; no optimizer step')
def gate_validate(path,args):
    g=json.loads(pathlib.Path(path).read_text())
    need(g.get('status')=='APPROVED_OWN_HOLDOUT_CLEARED' and g.get('holdout_complete') is True and g.get('own_labels_only') is True and g.get('owner_training_approved') is True,'training not released')
    receipt=g.get('holdout_receipt',{});need(sha(receipt['path'])==receipt['sha256'],'changed holdout receipt')
    p=argparse.ArgumentParser(add_help=False)
    for flag in ('pack','init','out'):p.add_argument('--'+flag,required=True,nargs='+' if flag=='pack' else None)
    for flag,val in [('steps',0),('batch',16384),('hidden',768),('seed',1),('epochs',30),('max-steps',0)]:
        p.add_argument('--'+flag,type=int,default=val)
    for flag,val in [('lr',1e-3),('final',.005),('lam',0.),('reg',0.),('pow',2.)]:
        p.add_argument('--'+flag,type=float,default=val)
    a=p.parse_args(args); need(sha(a.init)==EMA and a.hidden==768 and a.lam==0 and a.reg==0 and a.max_steps==0 and a.steps>0 and a.batch>0,'wrong EMA / training recipe')
    recipe=vars(a).copy()
    for k in ('pack','init','out'):recipe.pop(k)
    need(recipe==g.get('rook_expert_recipe'),'paired recipe not frozen by release')
    need(not pathlib.Path(a.out).exists(),'fresh independent output only')
    files=[str(f.resolve()) for d in a.pack for kind in ('t*.btd','v*.btd') for f in sorted(pathlib.Path(d).glob(kind))]
    need(files and len(files)==len(set(files)) and set(files)==set(g['files']),'data inventory mismatch')
    need(any(pathlib.Path(f).name.startswith('t') for f in files) and any(pathlib.Path(f).name.startswith('v') for f in files),'missing data partitions')
    for f in files:need(pathlib.Path(f).stat().st_size>0 and pathlib.Path(f).stat().st_size%32==0 and sha(f)==g['files'][f],'bad source file '+f)
def main():
    p=argparse.ArgumentParser(add_help=False);p.add_argument('--base',required=True);p.add_argument('--arm',choices=('rx','control'),required=True)
    p.add_argument('--selftest',action='store_true');p.add_argument('--train-gate')
    o,args=p.parse_known_args();A=load_base(pathlib.Path(o.base).resolve())
    if o.selftest:synthetic(A);return
    flags=[i for i,x in enumerate(args) if x=='--export-only' or x.startswith('--export-only=')]
    if flags:
        need(len(flags)==1 and args[flags[0]]=='--export-only' and flags[0]+1<len(args) and bool(args[flags[0]+1]) and not args[flags[0]+1].startswith('-'),'invalid export-only invocation')
        q=argparse.ArgumentParser();q.add_argument('--export-only',required=True);q.add_argument('--out',required=True);v=q.parse_args(args)
        need(bool(v.export_only) and bool(v.out) and not pathlib.Path(v.out).exists(),'empty path or output exists')
    else:
        need(o.train_gate,'training gate missing; quarantine never train');gate_validate(o.train_gate,args)
    if o.arm=='rx':A.Net,A.loss_of,A.export=create_arm(A)
    sys.argv=[sys.argv[0]]+args;A.main()
if __name__=='__main__':main()
