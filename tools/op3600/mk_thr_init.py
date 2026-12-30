"""plain checkpoint -> start checkpoint with attack inputs, all attack weights zero (same function as the plain net). mk_thr_init.py in.pt out.pt width"""
import sys,torch
i,o,w=sys.argv[1:4]; c=torch.load(i,map_location='cpu',weights_only=True); assert 'thr' not in c['model']; m=dict(c['model']); m['thr']=torch.zeros(9216,int(w)); torch.save(dict(model=m,hidden=c['hidden'],step=0),o)
