#!/usr/bin/env python3
"""Fail-closed teacher prefix and held-out-label guard (NumPy, no GPU).

A passing gate permits chess evaluation only. Labels are not independent chess truth.
Never trains, deploys or labels evaluation positions; all input files are read-only.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
from n6_widen_nnue import read_bnn
from n6_training_reference import Net, unpack_record, sha

def exact_prefix(teacher, candidate):
    """Both inputs are read_bnn tuples. Raise on architecture or quantized prefix drift."""
    tr, ti, tw, tb, th, to = teacher
    cr, ci, cw, cb, ch, co = candidate
    h, H = ti[3], ci[3]
    if H <= h or (ti[:3],ti[4]) != (ci[:3],ci[4]):
        raise ValueError("incompatible teacher and widened architecture")
    for a,b in ((tw,cw[:,:h]),(tb,cb[:h]),(th[:,:h],ch[:,:h]),
                (th[:,h:],ch[:,H:H+h]),(to,co)):
        if not np.array_equal(a,b):
            raise ValueError("quantized teacher prefix changed")
    return h,H

def check_active(teacher, initial):
    """Validate function equality analytically for every legal position."""
    h,H=exact_prefix(teacher,initial)
    _,_,w,b,out,_=initial
    if (H-h)%2 or not (np.array_equal(w[:,h::2],w[:,h+1::2])
                       and np.array_equal(b[h::2],b[h+1::2])):
        raise ValueError("initial added features are not cancelling pairs")
    for off in (0,H):
        left=out[:,off+h:off+H:2].astype(np.int32)
        right=out[:,off+h+1:off+H:2].astype(np.int32)
        if not np.array_equal(left,-right) or not np.all(left!=0):
            raise ValueError("initial extra head pairs do not cancel or are inactive")
    return h,H

def check_float_init(teacher_path, model):
    """Require the exact quantized teacher prefix AND active cancellation on the QAT grid.

    model consists of CPU numpy float32 tensors from a trusted own checkpoint.
    This checks the actual values, not merely metadata supplied by the checkpoint.
    """
    t=read_bnn(teacher_path);h=t[1][3]
    vals=[model[k] for k in ("ft.weight","b0","w1","b1")]
    if any(v.dtype!=np.float32 or not np.isfinite(v).all() for v in vals):
        raise ValueError("initial state must be finite float32")
    w,b,o,bias=vals;H=len(b);nf=t[1][2]
    if w.shape!=(nf+1,H) or o.shape!=(8,2*H) or bias.shape!=(8,) or H%16 or H>1024 or np.any(w[-1]):
        raise ValueError("bad init shape/pad")
    q=[]
    for v,scale,dtype in zip((w[:-1],b,o,bias),(255,255,64,255*255*64),(np.int16,np.int16,np.int16,np.int32)):
        z=np.rint(v.astype(np.float64)*scale)
        lim=np.iinfo(dtype)
        if (z<lim.min).any() or (z>lim.max).any(): raise ValueError("quantization overflow")
        q.append(z.astype(dtype))
    # Exact QAT grid reconstruction; no half-grid drift in frozen weights.
    for v,z,scale in zip((w[:-1],b,o,bias),q,(255,255,64,255*255*64)):
        if not np.array_equal(v,(z.astype(np.float64)/scale).astype(np.float32)):
            raise ValueError("initial state is not exactly reconstructed from the quantized grid")
    info=list(t[1]);info[3]=H
    return check_active(t,(b'',tuple(info),*q))

def metrics(label, teacher, candidate, lam=.25, wdl=None, drift_cp=150, max_drift_cp=500):
    """Evaluate absolute teacher/candidate predictions against identical targets.

    Thresholds are predeclared safety controls, not evidence of playing strength.
    Require strict label-proxy improvement, <=5% drift > limit, no drift > max.
    """
    y,t,c=[np.asarray(z,dtype=np.float64) for z in (label,teacher,candidate)]
    if not 0<=lam<=1 or not 0<drift_cp<=max_drift_cp: raise ValueError("invalid policy")
    if len(y)==0 or not (y.shape==t.shape==c.shape) or not all(np.isfinite(z).all() for z in (y,t,c)):
        raise ValueError("missing, mismatched or nonfinite predictions")
    sigmoid=lambda v: 1/(1+np.exp(-np.clip(v/400,-60,60)))
    pure=sigmoid(y)
    target=pure
    mixed=pure
    if wdl is not None:
        w=np.asarray(wdl)
        if w.shape!=y.shape or not np.isin(w,[0,1,2,255]).all(): raise ValueError("invalid WDL")
        target=np.where(w==255,pure,(1-lam)*pure+lam*w/2)
        mixed=np.where(w==255,pure,.75*pure+.25*w/2)
    tp,cp=sigmoid(t),sigmoid(c)
    a=float(np.mean((tp-target)**2));b=float(np.mean((cp-target)**2))
    common={str(k):dict(teacher_mse=float(np.mean((tp-v)**2)),candidate_mse=float(np.mean((cp-v)**2)))
            for k,v in ((0.0,pure),(0.25,mixed))}
    drift=np.abs(c-t);frac=float(np.mean(drift>drift_cp));mx=float(np.max(drift))
    return dict(n=len(y),teacher_loss=a,candidate_loss=b,delta_loss=b-a,mean_abs_drift_cp=float(drift.mean()),
                fraction_over_drift=frac,max_abs_drift_cp=mx,drift_cp=drift_cp,max_drift_cp=max_drift_cp,wdl_lambda=lam,
                common_objectives=common,
                pass_guard=bool(b<a and frac<=0.05 and mx<=max_drift_cp))

def validation_sample(pack, count, seed):
    """Verify every declared validation shard; sample uniformly without replacement."""
    p=Path(pack).resolve(); mp=p/'manifest.json'; m=json.loads(mp.read_text())
    if m.get('format')!='BTDATA1' or m.get('record_bytes')!=32 or count<=0:
        raise ValueError("invalid BTDATA1 pack/sample")
    fs=[f for f in m['files'] if f['split']=='validation']
    if not fs or len({f['file'] for f in fs})!=len(fs) or any(not isinstance(f['rows'],int) or f['rows']<=0 for f in fs):
        raise ValueError("invalid validation shard list")
    n=sum(f['rows'] for f in fs)
    if n!=m['rows']['validation']:raise ValueError("validation count mismatch")
    ids=np.sort(np.random.default_rng(seed).choice(n,min(n,count),replace=False))
    result=[]; start=0
    for f in fs:
        path=(p/f['file']).resolve()
        if not path.is_relative_to(p) or path.stat().st_size!=f['rows']*32 or sha(path)!=f['sha256']:
            raise ValueError("validation shard hash/size/path mismatch")
        rec=np.memmap(path,mode='r',dtype='u1',shape=(f['rows'],32))
        for i in ids[(ids>=start)&(ids<start+len(rec))]-start: result.append(rec[int(i)].tobytes())
        start+=len(rec); del rec
    if len(result)!=len(ids):raise ValueError("validation sample count mismatch")
    return sha(mp),result

def exported_gate(teacher_path, candidate_path, pack, count=4096, seed=20261215, lam=.25, drift_cp=150,max_drift_cp=500):
    t,c=read_bnn(teacher_path),read_bnn(candidate_path)
    exact_prefix(t,c)
    manifest,records=validation_sample(pack,count,seed)
    if c[0][88:120].hex()!=manifest:raise ValueError("candidate is not bound to this validation pack")
    tn,cn=Net(teacher_path),Net(candidate_path);y=[];wdl=[];a=[];b=[]
    for row in records:
        pp,side,score,result,_=unpack_record(row)
        y.append(score);wdl.append(result);a.append(tn.eval_board(pp,side)[0]);b.append(cn.eval_board(pp,side)[0])
    r=metrics(y,a,b,lam,wdl,drift_cp,max_drift_cp)
    r.update(teacher_sha256=sha(teacher_path),candidate_sha256=sha(candidate_path),pack_manifest_sha256=manifest,
             sample_seed=seed,prefix_exact=True,release_approved=False,
             decision='eligible_for_independent_chess_tests' if r['pass_guard'] else 'reject_candidate_keep_teacher')
    return r

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--teacher',required=True,type=Path);p.add_argument('--candidate',required=True,type=Path)
    p.add_argument('--pack',required=True,type=Path);p.add_argument('--sample-rows',type=int,default=4096)
    p.add_argument('--seed',type=int,default=20261215);p.add_argument('--wdl-lambda',type=float,required=True,help='match the candidate training config explicitly')
    p.add_argument('--drift-cp',type=float,default=150);p.add_argument('--max-drift-cp',type=float,default=500)
    p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    r=exported_gate(a.teacher,a.candidate,a.pack,a.sample_rows,a.seed,a.wdl_lambda,a.drift_cp,a.max_drift_cp)
    with a.out.open('x') as f:json.dump(r,f,indent=2);f.write('\n')
    print(json.dumps(r,indent=2))
    return 0 if r['pass_guard'] else 2
if __name__=='__main__':raise SystemExit(main())
