#!/usr/bin/env python3
"""Pure preflight for paired depth arms. Does not create packs, train, or grant authorization."""
import hashlib
import numpy as np
NON_SCORE=np.r_[0:24,26:32]
def sha(x):return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()
def match_indices(a_indices,b_indices,eligible,rows,seed):
    """Use immutable original source indices, NEVER post-filter positional indices."""
    a,b=np.asarray(a_indices,dtype='<u8'),np.asarray(b_indices,dtype='<u8')
    if len(np.unique(a))!=len(a) or len(np.unique(b))!=len(b): raise ValueError('duplicate original source indices')
    common=np.intersect1d(a,b);eligible=np.asarray(eligible,dtype='<u8')
    if len(np.unique(eligible))!=len(eligible):raise ValueError('duplicate eligible indices')
    common=np.intersect1d(common,eligible)
    if rows<1 or rows>len(common):raise ValueError('too few common eligible source indices; reduce both arms identically or stop')
    # RNG sees common length once, not the two different post-filter arrays.
    choose=np.sort(np.random.default_rng(seed).choice(common,rows,replace=False))
    ai=np.argsort(a);bi=np.argsort(b)
    ia=ai[np.searchsorted(a[ai],choose)];ib=bi[np.searchsorted(b[bi],choose)]
    assert np.array_equal(a[ia],choose) and np.array_equal(b[ib],choose)
    return choose,ia,ib

def verify_membership(a,b,source_a,source_b):
    a,b=np.asarray(a,dtype='u1'),np.asarray(b,dtype='u1');source_a=np.asarray(source_a,dtype='<u8');source_b=np.asarray(source_b,dtype='<u8')
    if a.ndim!=2 or b.ndim!=2 or a.shape!=b.shape or a.shape[1]!=32 or len(source_a)!=len(a) or len(source_b)!=len(b):raise ValueError('BTDATA1 shape mismatch')
    if len(np.unique(source_a))!=len(source_a) or not np.array_equal(source_a,source_b):raise ValueError('unequal ordered original source membership')
    if not np.array_equal(a[:,NON_SCORE],b[:,NON_SCORE]):raise ValueError('non-score board/STM/WDL/game-index bytes differ')
    return {'rows':len(a),'ordered_source_index_sha256':sha(source_a),'identical_non_score_bytes_sha256':sha(a[:,NON_SCORE]),'arm_a_sha256':sha(a),'arm_b_sha256':sha(b)}

if __name__=='__main__':
    # Synthetic test only; invalid asymmetry, distinct order and source identity, same board but changed WDL.
    a0=np.arange(200,dtype='<u8');b0=np.delete(a0,[10,20,30]);b0=b0[::-1]
    rng=np.random.default_rng(42);records=rng.integers(0,256,(200,32),dtype=np.uint8)
    a,b=records[a0].copy(),records[b0].copy();b[:,24:26]=0
    ids,ia,ib=match_indices(a0,b0,a0,150,1); good=verify_membership(a[ia],b[ib],a0[ia],b0[ib]);assert good['rows']==150
    for AA,BB,sa,sb in [(a[ia],b[ib][::-1],a0[ia],b0[ib]),(a[ia],b[ib],a0[ia],b0[ib][::-1]),(a[ia].copy(),b[ib].copy(),a0[ia],b0[ib])]:
        if np.array_equal(AA[:,NON_SCORE],BB[:,NON_SCORE]) and np.array_equal(sa,sb): BB[0,26]^=1
        try:verify_membership(AA,BB,sa,sb)
        except ValueError:pass
        else:raise AssertionError('bad pair passed')
    for X,Y,N in [(np.r_[a0,0],b0,150),(a0,b0,198)]:
        try:match_indices(X,Y,a0,N,1)
        except ValueError:pass
        else:raise AssertionError('invalid membership passed')
    print('PASS: common valid source-index selection; 5 negative membership/byte cases rejected; no BTDATA1 created.')
