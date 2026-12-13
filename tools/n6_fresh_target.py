#!/usr/bin/env python3
"""Select a fresh, deep native-label targeted pack; never relabel old N3 rows.
Board geometry proxies rank positions, not proof of a missed tactic.
Requires an independently generated warm40 campaign and a verified QC pack.
"""
import argparse,json,math,os,tempfile
from pathlib import Path
import numpy as np
from n6_mix_packs import load_pack
from n6_scale100 import sha,save,publish

CHUNK=16384
CATEGORIES=('other','quiet_defence_proxy','conversion_proxy','king_pressure_proxy','draw_endgame_proxy')
# pawn knight bishop rook queen king, white then black.
MATERIAL=np.array([100,320,330,500,900,0]*2,dtype=np.int32)
WEIGHTS=np.array([0.,4.,3.,2.,1.])
BALANCED_WEIGHTS=np.array([0,40,35,15,10],dtype=np.int64)

def apportioned(total, weights):
    """Integer largest-remainder allocation, stable category tie-break."""
    weights=np.asarray(weights,dtype=np.int64)
    if total<0 or weights.sum()<=0:raise ValueError("bad quota")
    q,r=np.divmod(total*weights,weights.sum())
    for i in np.argsort(-r,kind="stable")[:total-int(q.sum())]:q[i]+=1
    return q

def balanced_quota(want,available):
    """Keep rare categories, redistribute unfillable quotas deterministically."""
    available=np.asarray(available,dtype=np.int64).copy();available[0]=0
    if want<=0 or available.sum()<want:raise ValueError("too few eligible category rows")
    desired=apportioned(want,BALANCED_WEIGHTS)
    chosen=np.minimum(desired,available)
    while int(chosen.sum())<want:
        remaining=want-int(chosen.sum());capacity=available-chosen
        add=np.minimum(capacity,apportioned(remaining,BALANCED_WEIGHTS*(capacity>0)))
        chosen+=add
    return desired,chosen


def classify(raw):
    n=len(raw);occ=np.unpackbits(raw[:,:8],axis=1,bitorder='little')
    ri,sq=np.nonzero(occ);counts=occ.sum(axis=1,dtype=np.int32)
    if np.any((counts<2)|(counts>32)):raise ValueError('bad piece count')
    idx=np.arange(len(ri))-np.repeat(np.cumsum(counts)-counts,counts)
    code=(raw[ri,8+idx//2]>>(4*(idx%2)))&15
    if np.any(code>11):raise ValueError('bad piece')
    side=raw[:,27]
    if np.any(side>1):raise ValueError('bad side')
    enemy=code//6!=side[ri]
    king=(code%6==5)&~enemy
    if not np.all(np.bincount(ri[king],minlength=n)==1):raise ValueError('bad own king')
    ks=np.empty(n,dtype=np.int32);ks[ri[king]]=sq[king]
    dist=np.maximum(np.abs(sq%8-ks[ri]%8),np.abs(sq//8-ks[ri]//8))
    # Opponent major/minor pieces close to the king: only a geometry proxy.
    danger=np.bincount(ri,weights=(enemy&(code%6!=5)&(dist<=3))*np.where(code%6==4,3.,np.where(code%6==3,2.,1.)),minlength=n)
    mat=np.bincount(ri,weights=MATERIAL[code]*np.where(enemy,-1,1),minlength=n)
    score=np.ascontiguousarray(raw[:,24:26]).view('<i2').reshape(n).astype(np.int32)
    if np.any(abs(score)>1000):raise ValueError('bad score')
    cat=np.zeros(n,dtype=np.uint8)
    cat[(counts<=12)&(abs(score)<=80)]=4
    cat[(danger>=3)&(counts>=13)]=3
    cat[(score>=150)&(mat>=100)&(counts>=8)]=2
    cat[(danger>=3)&(counts>=13)&(score<=100)&(mat-score>=100)]=1
    return cat

def select(pack,cfg_path,broad_cfg_path,exclude,out,train=850000,val=90000,seed=61,verified_target_engine_sha=None,balance_categories=False):
    m,pin=load_pack(pack);cfg=json.loads(cfg_path.read_text());broad=json.loads(broad_cfg_path.read_text())
    cpin=sha(cfg_path);bpin=sha(broad_cfg_path);xpin=sha(exclude)
    if cfg.get('profile') not in ('warm40','target40') or cfg.get('nodes')!=40000 or cfg.get('seed')==broad.get('seed'):
        raise ValueError('require independent-seed native 40k campaign')
    for key in ('schema','net_sha256','teacher_params','hash'):
        if cfg.get(key)!=broad.get(key):raise ValueError('teacher/config mismatch: '+key)
    if cfg.get('engine_sha256')!=broad.get('engine_sha256') and verified_target_engine_sha!=cfg.get('engine_sha256'):
        raise ValueError('different native binary; verify unchanged search/build and pin new binary hash explicitly')
    if m.get('source_campaign_sha256')!=cpin or m.get('excluded_keys_sha256')!=xpin:
        raise ValueError('wrong source campaign or holdout exclusions')
    if not all(cfg.get(k) for k in ('engine_sha256','net_sha256')):raise ValueError('missing frozen teacher')
    if out.exists() or min(train,val)<1:raise ValueError('invalid output or selection count')
    rng=np.random.default_rng(seed);quotas={'train':train,'validation':val};out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.fresh-target-',dir=out.parent) as tmp:
        dest=Path(tmp)/'pack';dest.mkdir();files=[];stats={}
        for sp,want in quotas.items():
            entries=[e for e in m['files'] if e['split']==sp]
            available=np.zeros(len(CATEGORIES),dtype=np.int64)
            # Bounded top-k weighted random sample without replacement.
            pri=np.empty(0); ids=np.empty(0,dtype=np.int64);cats=np.empty(0,dtype=np.uint8);base=0
            pools={c:(np.empty(0),np.empty(0,dtype=np.int64)) for c in range(1,len(CATEGORIES))}
            for e in entries:
                if not e['rows']:continue
                a=np.memmap(pack/e['file'],mode='r',dtype='u1',shape=(e['rows'],32))
                for lo in range(0,len(a),CHUNK):
                    b=a[lo:lo+CHUNK]; cat=classify(b);available+=np.bincount(cat,minlength=len(CATEGORIES))
                    ix=np.flatnonzero(cat); c=cat[ix]
                    if balance_categories:
                        # Uniform random priorities per category, with bounded reservoirs.
                        p=rng.random(len(ix))
                        for k,(kp,ki) in pools.items():
                            match=c==k
                            kp=np.concatenate((kp,p[match]));ki=np.concatenate((ki,base+lo+ix[match]))
                            if len(kp)>want+CHUNK*4:
                                keep=np.argpartition(kp,want-1)[:want];kp,ki=kp[keep],ki[keep]
                            pools[k]=kp,ki
                        continue
                    p=-np.log(np.maximum(rng.random(len(ix)),1e-300))/WEIGHTS[c]
                    pri=np.concatenate((pri,p));ids=np.concatenate((ids,base+lo+ix));cats=np.concatenate((cats,c))
                    # Prune in amortized batches, not once for every record.
                    if len(pri)>want+CHUNK*16:
                        keep=np.argpartition(pri,want-1)[:want];pri,ids,cats=pri[keep],ids[keep],cats[keep]
                base+=len(a);del a
            if available[1:].sum()<want:raise ValueError(f'{sp}: only {int(available[1:].sum())} eligible for {want}; extend targeted campaign')
            quota_info={}
            if balance_categories:
                desired,allocation=balanced_quota(want,available)
                pieces=[];labels=[]
                for k,(kp,ki) in pools.items():
                    take=int(allocation[k])
                    if take:
                        keep=np.argpartition(kp,take-1)[:take];pieces.append(ki[keep]);labels.append(np.full(take,k,dtype=np.uint8))
                ids=np.concatenate(pieces);cats=np.concatenate(labels)
                quota_info={'desired':dict(zip(CATEGORIES,map(int,desired))),
                            'shortfall':dict(zip(CATEGORIES,map(int,np.maximum(desired-allocation,0)))),
                            'redistributed':int(np.maximum(desired-allocation,0).sum())}
            else:
                keep=np.argpartition(pri,want-1)[:want];ids,cats=ids[keep],cats[keep]
            order=np.argsort(ids);ids,cats=ids[order],cats[order]
            chosen=np.bincount(cats,minlength=len(CATEGORIES))
            fpath=dest/f'{sp}-00000.btd';base=0;written=0
            with fpath.open('wb') as f:
                for e in entries:
                    n=e['rows']
                    if not n:continue
                    a=np.memmap(pack/e['file'],mode='r',dtype='u1',shape=(n,32))
                    l,h=np.searchsorted(ids,[base,base+n])
                    for j in range(l,h,CHUNK):
                        ix=ids[j:min(j+CHUNK,h)]-base;a[ix].tofile(f);written+=len(ix)
                    base+=n;del a
                f.flush();os.fsync(f.fileno())
            if written!=want:raise ValueError('write count mismatch')
            files.append(dict(file=fpath.name,split=sp,rows=want,sha256=sha(fpath)))
            stats[sp]={'available':dict(zip(CATEGORIES,map(int,available))),'selected':dict(zip(CATEGORIES,map(int,chosen))),**quota_info}
        if sha(pack/'manifest.json')!=pin or sha(cfg_path)!=cpin or sha(broad_cfg_path)!=bpin or sha(exclude)!=xpin:
            raise ValueError('source metadata changed')
        result=dict(schema=1,format='BTDATA1',record_bytes=32,rows=quotas,files=files,status='fresh-deep-targeted-quarantine',category_policy='balanced-40-35-15-10' if balance_categories else 'weighted',
          teacher_engine_sha256=cfg['engine_sha256'],teacher_net_sha256=cfg['net_sha256'],teacher_score_field='score_cp',
          source_campaign_sha256=cpin,source_pack_manifest_sha256=pin,broad_campaign_sha256=bpin,
          source_profile=cfg['profile'],broad_engine_sha256=broad['engine_sha256'],
          excluded_keys_sha256=xpin,seed=seed,selection=stats,release_approved=False,
          category_note='heuristic geometry/material/score proxies, not verified historical blunders')
        save(dest/'manifest.json',result);publish(dest,out)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('pack','campaign','broad-campaign','exclude','out'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--train',type=int,default=850000);p.add_argument('--val',type=int,default=90000);p.add_argument('--seed',type=int,default=61)
    p.add_argument('--verified-target-engine-sha',help='only after verifying identical native search source/options; selection driver differs')
    p.add_argument('--balance-categories',action='store_true',help='40/35/15/10 quota; report and redistribute rare-category shortfalls')
    p.add_argument('--exclusive-cpu-confirmed',action='store_true')
    a=p.parse_args()
    if not a.exclusive_cpu_confirmed:p.error('exclusive CPU required')
    print(json.dumps(select(a.pack,a.campaign,a.broad_campaign,a.exclude,a.out,a.train,a.val,a.seed,a.verified_target_engine_sha,a.balance_categories),indent=2))
if __name__=='__main__':main()
