"""Read-only, bounded-memory audit of the actual BTDATA1 pack bound into H512.
No learning. No training on evaluation cases. NumPy only.
Exact network keys omit special rights/counters by contract; include rank/color mirrors.
"""
import argparse, csv, json, struct, hashlib
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from n6_training_reference import Net, sha, pack_fen, key_record, unpack_record, pieces_from_fen

REC=np.dtype([('occ','<u8'),('pieces','V16'),('score','<i2'),('wdl','u1'),('stm','u1'),('game','<u4')])
assert REC.itemsize==32

def key_board(pp,stm):
    occ=sum(1<<s for s,_,_ in pp); nib=bytearray(16)
    for k,(_,c,t) in enumerate(sorted(pp)):nib[k//2]|=(6*c+t)<<(4*(k%2))
    return struct.pack('<Q',occ)+bytes(nib)+bytes([stm])

def targets(suite,probe,holdout):
    keys=defaultdict(list)
    def add(fen,ident,kind):
        pp,stm=pieces_from_fen(fen)
        keys[key_board(pp,stm)].append((ident,kind,'exact'))
        keys[key_board([(sq^56,1-c,t) for sq,c,t in pp],1-stm)].append((ident,kind,'mirror'))
    for line in Path(suite).read_text().splitlines():
        idx,fen,*_=line.split('\t');add(fen,idx,'dev_root')
    if probe:
        # Only the officially adjudicated two child moves of the 24 discordant gross cases.
        for r in csv.DictReader(open(probe,encoding='utf-8'),delimiter='\t'):
            if r['budget']=='7000':add(r['child_fen'],r['idx']+'/'+r['role'],'dev_child')
    if holdout:
        for i,r in enumerate(csv.DictReader(open(holdout,encoding='utf-8-sig'))):
            if 'fen' not in r:raise ValueError('holdout CSV needs fen column')
            add(r['fen'],str(i),'holdout_root')
    return keys

def score_stats(y,p):
    y=np.asarray(y,dtype=np.float64);p=np.asarray(p,dtype=np.float64)
    if not len(y):return None
    diff=p-y
    logistic=lambda z:1/(1+np.exp(-np.clip(z/400,-60,60)))
    return {'n':len(y),'mae_cp':float(np.abs(diff).mean()),'median_abs_cp':float(np.median(np.abs(diff))),
            'mean_signed_cp':float(diff.mean()),'score_mse_sigmoid':float(np.mean((logistic(p)-logistic(y))**2))}

def wdl_target_audit(records):
    """Measure actual label conflict and fits, without equating a game result to chess truth."""
    y=np.array([r['score_stm'] for r in records],dtype=np.float64)
    w=np.array([r['wdl_stm'] for r in records],dtype=np.int16)
    if not len(y):return {'n':0}
    sigmoid=lambda z:1/(1+np.exp(-np.clip(z/400,-60,60)))
    p=sigmoid(y);known=w!=255
    pred={h:sigmoid(np.array([r[h+'_stm'] for r in records],dtype=np.float64)) for h in ('h256','h512')}
    out={'n':len(y),'known_wdl':int(known.sum()),'opposite_decisive_result':int(((y>0)&(w==0) | (y<0)&(w==2)).sum()),'lambda_sweep':{}}
    for lam in (0.,.05,.1,.25,.5):
        mix=np.where(known,(1-lam)*p+lam*w/2,p)
        flipped=((p>.5)&(mix<.5)) | ((p<.5)&(mix>.5))
        stats={'teacher_sign_reversals':int(flipped.sum()),'reversals_abs_score_ge_100':int((flipped&(np.abs(y)>=100)).sum()),
               'reversals_abs_score_ge_150':int((flipped&(np.abs(y)>=150)).sum()),
               'mean_abs_target_shift':float(np.abs(mix-p).mean()),
               'mse':{h:float(np.mean((v-mix)**2)) for h,v in pred.items()}}
        out['lambda_sweep'][str(lam)]=stats
    return out

def score_wdl_histogram(scores, wdl):
    """Exact counts for all signed int16 scores and the four permitted WDL encodings."""
    idx=np.where(wdl==255,3,wdl).astype(np.int32)*65536+scores.astype(np.int32)+32768
    return np.bincount(idx,minlength=4*65536).reshape(4,65536)

def full_wdl_diagnostics(hist):
    """Exact dataset-wide objective conflicts, no evaluation-network sampling required."""
    w=np.array([0,1,2,255],dtype=np.int16)[:,None]
    y=np.arange(-32768,32768,dtype=np.int32)[None,:]
    p=1/(1+np.exp(-np.clip(y/400,-60,60)))
    n=int(hist.sum())
    if not n:return {'n':0}
    out={'n':n,'known_wdl':int(hist[:3].sum()),
         'opposite_decisive_result':int(hist[((y>0)&(w==0))|((y<0)&(w==2))].sum()),'lambda_sweep':{}}
    for lam in (0.,.05,.1,.25,.5):
        mix=np.where(w!=255,(1-lam)*p+lam*w/2,p)
        flipped=((p>.5)&(mix<.5))|((p<.5)&(mix>.5))
        out['lambda_sweep'][str(lam)]={'teacher_sign_reversals':int(hist[flipped].sum()),
            'reversals_abs_score_ge_100':int(hist[flipped&(np.abs(y)>=100)].sum()),
            'reversals_abs_score_ge_150':int(hist[flipped&(np.abs(y)>=150)].sum()),
            'mean_abs_target_shift':float((hist*np.abs(mix-p)).sum()/n)}
    return out

def campaign_binding(manifest, campaign_path, teacher_receipt_path):
    """Confirm manifest->campaign bytes->receipt engine/net/settings; not a replay audit."""
    if sha(campaign_path)!=manifest['source_campaign_sha256']:
        raise ValueError('wrong source campaign: manifest campaign SHA256 differs')
    campaign=json.loads(Path(campaign_path).read_text())
    receipt=json.loads(Path(teacher_receipt_path).read_text())
    expected={}
    for entry in receipt['search_params']:
        k,v=entry.split('=',1)
        if k in expected:raise ValueError('duplicate teacher receipt parameter')
        expected[k]=int(v)
    comparisons={'native_engine_sha256':campaign.get('engine_sha256')==receipt['native_engine_sha256'],
                 'net_sha256':campaign.get('net_sha256')==receipt['net_sha256'],
                 'hash_mb':campaign.get('hash')==receipt['hash_mb'],
                 'search_params':campaign.get('teacher_params',{})==expected}
    return {'campaign_sha256':sha(campaign_path),'teacher_receipt_sha256':sha(teacher_receipt_path),
            'comparisons':comparisons,'all_match':all(comparisons.values()),
            'campaign':{k:campaign[k] for k in ('schema','engine_sha256','net_sha256','seed','hash','block_games','opening_plies','max_plies','sample_every','profile','deep_percent','validation_percent','nodes','teacher_params') if k in campaign},
            'scope':'Byte binding and parameter check only; no actual label, approval or trajectory replay verification.'}

def scan(pack, h512, h256, keys, sample_rows=4096, seed=20261215):
    pack=Path(pack);mp=pack/'manifest.json';manifest_sha=sha(mp)
    if manifest_sha!=h512.meta['pack_manifest_sha256']:raise ValueError('wrong pack: manifest SHA256 differs from target BTNN provenance')
    m=json.loads(mp.read_text());assert m['format']=='BTDATA1' and m['record_bytes']==REC.itemsize
    files=m['files'];splits=['train','validation']
    counts=Counter()
    for f in files:
        if f['split'] not in splits or f['rows']<0:raise ValueError('bad split or row count')
        counts[f['split']]+=f['rows']
    for split in splits:
        if counts[split]!=m['rows'][split]:raise ValueError('manifest total mismatch')
    if len({f['file'] for f in files})!=len(files):raise ValueError('duplicate file')
    rng=np.random.default_rng(seed)
    take={s:np.sort(rng.choice(counts[s],min(sample_rows,counts[s]),replace=False)) for s in splits}
    offset=Counter(); totals=Counter(); matches=[]; sampled=defaultdict(list); by_split=defaultdict(Counter)
    hist={s:np.zeros((4,65536),dtype=np.int64) for s in splits}
    occ=np.array(sorted({int.from_bytes(k[:8],'little') for k in keys}),dtype=np.uint64)
    for f in files:
        path=(pack/f['file']).resolve()
        if not path.is_relative_to(pack.resolve()):raise ValueError('shard escapes pack')
        if path.stat().st_size!=f['rows']*32 or sha(path)!=f['sha256']:raise ValueError('shard checksum/size mismatch: '+str(path))
        split=f['split'];shape=(f['rows'],)
        if not f['rows']:continue
        arr=np.memmap(path,mode='r',dtype=REC,shape=shape)
        for start in range(0,len(arr),262144):
            b=arr[start:start+262144]
            labels=b['score'];wdl=b['wdl'];stm=b['stm']
            if np.any(stm>1) or np.any(~np.isin(wdl,[0,1,2,255])):raise ValueError('invalid label encoding')
            hist[split]+=score_wdl_histogram(labels,wdl)
            counts0=by_split[split];counts0['rows']+=len(b);counts0['black']+=int((stm==1).sum())
            counts0['score_zero']+=int((labels==0).sum());counts0['abs_ge_150']+=int((np.abs(labels.astype(np.int32))>=150).sum())
            counts0['abs_gt_1000']+=int((np.abs(labels.astype(np.int32))>1000).sum())
            for w in (0,1,2,255):counts0['wdl_'+str(w)]+=int((wdl==w).sum())
            for j in np.flatnonzero(np.isin(b['occ'],occ)):
                row=b[int(j)].tobytes();key=key_record(row)
                if key in keys:
                    pp,side,y,res,game=unpack_record(row)
                    a=h256.eval_board(pp,side)[0];c=h512.eval_board(pp,side)[0]
                    matches.append({'split':split,'file':f['file'],'row':int(start+j),'game_index':game,'targets':keys[key],'score_stm':y,'wdl_stm':res,'h256_stm':a,'h512_stm':c})
            lo=int(np.searchsorted(take[split],offset[split]+start))
            hi=int(np.searchsorted(take[split],offset[split]+start+len(b)))
            for j in take[split][lo:hi]-offset[split]-start:
                row=b[int(j)].tobytes();pp,side,y,res,game=unpack_record(row)
                a=h256.eval_board(pp,side)[0];c=h512.eval_board(pp,side)[0]
                sampled[split].append({'score_stm':y,'wdl_stm':res,'h256_stm':a,'h512_stm':c,'game_index':game,
                     'shard':f['file'],'row':int(start+j),'network_key':key_record(row).hex()})
        offset[split]+=len(arr);del arr
    assert offset==counts
    for s in splits:
        if len(sampled[s])!=len(take[s]):raise ValueError('sample count mismatch')
    # Source labels, not independent engine truth. Both nets receive exactly the same sampled records.
    quality={}
    for s in splits:
        x=sampled[s];y=[r['score_stm'] for r in x]
        quality[s]={h:score_stats(y,[r[h+'_stm'] for r in x]) for h in ('h256','h512')}
    return {'manifest_sha256':manifest_sha,'manifest_metadata':{k:v for k,v in m.items() if k!='files'},
            'sample_seed':seed,'sample_rows_per_split':sample_rows,'exact_or_mirrored_matches':matches,
            'scan_counts':{k:dict(v) for k,v in by_split.items()},'quality_against_pack_labels':quality,
            'wdl_target_diagnostics':{s:wdl_target_audit(sampled[s]) for s in splits},
            'full_pack_wdl_target_diagnostics':{s:full_wdl_diagnostics(hist[s]) for s in splits},
            'sampled_records':dict(sampled),'holdout_note':'matches are network-key exposure, not proof of same full legal FEN or entire game; absence does not prove game-level independence'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pack',required=True);p.add_argument('--h512',required=True);p.add_argument('--h256',required=True)
    p.add_argument('--suite',required=True);p.add_argument('--teacher-probe');p.add_argument('--holdout-csv');p.add_argument('--sample-rows',type=int,default=4096);p.add_argument('--out',required=True);p.add_argument('--summary-only',action='store_true',help='Omit sampled record keys from written result');p.add_argument('--campaign',help='Original source campaign.json');p.add_argument('--teacher-receipt',help='Teacher match receipt JSON');a=p.parse_args()
    if a.sample_rows<=0:p.error('sample rows must be positive')
    if bool(a.campaign)!=bool(a.teacher_receipt):p.error('--campaign and --teacher-receipt must be provided together')
    binding=campaign_binding(json.loads((Path(a.pack)/'manifest.json').read_text()),a.campaign,a.teacher_receipt) if a.campaign else None
    k=targets(a.suite,a.teacher_probe,a.holdout_csv)
    result=scan(a.pack,Net(a.h512),Net(a.h256),k,a.sample_rows)
    result['campaign_teacher_binding']=binding
    if a.summary_only:
        result.pop('sampled_records',None)
        sources=result['manifest_metadata'].pop('sources',None)
        if sources is not None:result['manifest_metadata']['source_receipt_count']=len(sources)
    Path(a.out).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({x:result[x] for x in ('manifest_sha256','scan_counts','quality_against_pack_labels','wdl_target_diagnostics','full_pack_wdl_target_diagnostics','exact_or_mirrored_matches')},indent=2))
