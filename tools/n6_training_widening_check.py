"""Verify teacher prefix remains bit-exact in an expanded/after-training BTNN.
With --initial, additionally require duplicate active pairs cancelling exactly.
No optimizer, no GPU, no network output written.
"""
import argparse,json
from pathlib import Path
import numpy as np
from n6_training_reference import Net

def check(teacher,candidate,initial=False):
    a,b=Net(teacher),Net(candidate);h=a.h;g=b.h
    if not (a.arch==b.arch and a.scheme==b.scheme and h<g):raise ValueError('architecture not a compatible width expansion')
    old=[a.w0,a.b0,a.w1[:,:h],a.w1[:,h:],a.b1]
    new=[b.w0[:,:h],b.b0[:h],b.w1[:,:h],b.w1[:,g:g+h],b.b1]
    mismatches={k:int(np.count_nonzero(x!=y)) for k,x,y in zip(('w0','b0','w1_stm','w1_nstm','b1'),old,new)}
    out={'teacher_sha256':a.meta['sha256'],'candidate_sha256':b.meta['sha256'],'old_width':h,'new_width':g,'frozen_prefix_mismatches':mismatches,'pass':not any(mismatches.values())}
    if initial:
        cancel=(g-h)%2==0 and bool(np.array_equal(b.w0[:,h::2],b.w0[:,h+1::2]) and np.array_equal(b.b0[h::2],b.b0[h+1::2]))
        for off in (0,g):
            x=b.w1[:,off+h:off+g:2];y=b.w1[:,off+h+1:off+g:2]
            cancel=cancel and bool(np.array_equal(x,-y) and np.all(x!=0))
        out['active_pairs_cancel']=cancel
        out['pass']=out['pass'] and cancel
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--teacher',required=True);p.add_argument('--candidate',required=True);p.add_argument('--initial',action='store_true');p.add_argument('--out',required=True);a=p.parse_args()
    res=check(a.teacher,a.candidate,a.initial)
    Path(a.out).write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2));sys_exit=0 if res['pass'] else 1
    raise SystemExit(sys_exit)
