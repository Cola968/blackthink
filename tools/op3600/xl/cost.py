"""parameters and expected cost of the eight teachers, counted (not measured): multiply-adds per position for a full evaluation, weights, optimiser memory, activations kept for a batch. cost.py ROWS"""
import sys, torch, numpy as np, xl as X
from torch.utils.flop_counter import FlopCounterMode
f=sys.argv[1]; r=torch.from_numpy(np.fromfile(f,np.uint8,count=32*4096).reshape(-1,32).copy()); N,row,k,rel,sq,i,j,e,b=X.pieces(r); men,att=len(row)/N,len(i)/N; print('men %.1f attacks on occupied squares %.1f per position'%(men,att))
for kind in X.KINDS:
    m=X.make(kind); n=sum(p.numel() for p in m.parameters()); r1=r[:1024]; keep=[0]; seen=set()
    def pack(t):
        s=t.untyped_storage()
        if s.data_ptr() not in seen and not any(s.data_ptr()==p.untyped_storage().data_ptr() for p in m.parameters()): seen.add(s.data_ptr()); keep[0]+=s.nbytes()
        return t
    hold=[]
    with torch.autograd.graph.saved_tensors_hooks(lambda t:(hold.append(t),pack(t))[1],lambda t:t): m(r1)
    with torch.no_grad(),FlopCounterMode(display=False) as c: m(r1)
    fl=c.get_total_flops()/2/1024   # the counter reports 2 per multiply-add
    if hasattr(m,'thr'): fl+=2*men*m.H+2*att*m.tw*(2 if m.both else 1)   # embedding_bag rows are additions, not counted by the tool
    big=2*(6144+768)*m.H*4 if hasattr(m,'H') else 0
    print(f'{kind:8s} weights {n/1e6:6.2f} M = {n*4/2**20:6.1f} MB | with optimiser, gradient, average {n*4*5/2**20:6.0f} MB | kept per position {(keep[0]-0)/1024/1024:7.1f} KB | operations per position {fl/1e3:8.0f} k',flush=True)
