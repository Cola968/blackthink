#!/usr/bin/env python3
"""Build a deduplicated, exact broad/targeted BTDATA1 training mix, never train."""
import argparse, hashlib, json, os, shutil, tempfile
from pathlib import Path
import numpy as np
from n6_btd_exact_dedup import ROW, audit, sha
from n6_scale100 import key_array, save, publish

CHUNK=262144
SPLITS=('train','validation')
SOURCES=('broad','targeted')
BIT=1<<31

def load_pack(path):
    mf=path/'manifest.json'; pin=sha(mf); m=json.loads(mf.read_text())
    if (m.get('schema'),m.get('format'),m.get('record_bytes'))!=(1,'BTDATA1',32):
        raise ValueError('unsupported manifest')
    names=set(); totals=dict.fromkeys(SPLITS,0)
    for e in m['files']:
        n=e['file']; s=e['split']; r=e['rows']
        if Path(n).name!=n or n in names or s not in SPLITS or type(r)!=int or r<0:
            raise ValueError('invalid shard')
        names.add(n); totals[s]+=r
        if (path/n).stat().st_size!=r*32 or sha(path/n)!=e['sha256']:
            raise ValueError('source checksum/size mismatch')
    if totals!=m['rows'] or not all(totals.values()) or names!={p.name for p in path.glob('*.btd')}:
        raise ValueError('invalid source totals')
    return m,pin

def build(broad,targeted,campaign,exclude,out,total,percent=15,seed=6,
          same_teacher_confirmed=False,exclusive_cpu_confirmed=False):
    if not same_teacher_confirmed or not exclusive_cpu_confirmed:
        raise ValueError('confirm identical teacher search configuration and exclusive CPU')
    if not 1<=total<=100_000_000 or not 10<=percent<=15 or out.exists():
        raise ValueError('bad target, fraction or existing output')
    pairs={s:load_pack(p) for s,p in zip(SOURCES,(broad,targeted))}
    bm,bpin=pairs['broad']; tm,tpin=pairs['targeted']
    cfg=json.loads(campaign.read_text()); cpin=sha(campaign)
    if bm.get('source_campaign_sha256')!=cpin or not cfg.get('net_sha256') or cfg['net_sha256']!=tm.get('teacher_net_sha256'):
        raise ValueError('teacher provenance mismatch: re-label targeted pool with frozen teacher')
    if not cfg.get('engine_sha256') or not tm.get('teacher_engine_sha256'):
        raise ValueError('missing teacher binary provenance')
    if tm.get('teacher_score_field')!='score_cp':
        raise ValueError('target pack must use native score_cp, not calibrated legacy values')
    raw_count=sum(sum(m['rows'].values()) for m,pin in pairs.values())
    quota={'targeted':total*percent//100,'broad':total-total*percent//100}
    if not all(quota.values()) or any(pairs[s][0]['rows']['train']<quota[s] for s in SOURCES):
        raise ValueError('insufficient source rows for exact quota')
    xpin=sha(exclude); xs=[]
    for line in exclude.read_text().splitlines():
        if line.strip():
            k=bytes.fromhex(line.strip())
            if len(k)!=25 or k[-1]>1:raise ValueError('bad holdout key')
            xs.append(k[:24]+b'\0\0\0'+k[24:]+b'\0'*4)
    if not xs:raise ValueError('empty holdout exclusions')
    ex=key_array(np.frombuffer(b''.join(xs),dtype='u1').reshape(-1,32));ex.sort()
    out.parent.mkdir(parents=True,exist_ok=True)
    # Includes stage copies, partition scratch and both selection/output streams.
    reserve=raw_count*70+(total+sum(pairs[s][0]['rows']['validation'] for s in SOURCES))*64+512*1024**2
    if shutil.disk_usage(out.parent).free<reserve:raise OSError('insufficient disk reserve: '+str(reserve))
    rng=np.random.default_rng(seed)
    with tempfile.TemporaryDirectory(prefix='.n6-mix-',dir=out.parent) as tmp:
        tmp=Path(tmp); stage=tmp/'stage';stage.mkdir(); entries=[]; origins={}
        # Prioritize both validation splits; targeted train before broad train.
        # Source namespaces keep fresh selfplay game IDs separate from historical games.
        for s,path in (('targeted',targeted),('broad',broad)):
            games={k:set() for k in SPLITS}
            for i,e in enumerate(pairs[s][0]['files']):
                sp=e['split']; src=path/e['file']; name=f'{sp}-{s}-{i:05}.btd'
                h=hashlib.sha256()
                with src.open('rb') as f,(stage/name).open('wb') as g:
                    while data:=f.read(CHUNK*32):
                        h.update(data)
                        a=np.frombuffer(data,dtype=ROW).copy()
                        if np.any(a['game']>=BIT) or np.any(a['stm']>1) or np.any(a['wdl']>2) or np.any(abs(a['score'].astype('i4'))>1000):
                            raise ValueError('invalid record fields or game namespace')
                        games[sp].update(map(int,np.unique(a['game'])))
                        if s=='targeted':a['game']|=np.uint32(BIT)
                        a.tofile(g)
                if h.hexdigest()!=e['sha256']:raise ValueError('source changed')
                entries.append(dict(file=name,split=sp,rows=e['rows'],sha256=sha(stage/name)))
                origins[name]=s
            if games['train']&games['validation']:raise ValueError('source game split overlap')
        sums={sp:sum(e['rows'] for e in entries if e['split']==sp) for sp in SPLITS}
        save(stage/'manifest.json',dict(schema=1,format='BTDATA1',record_bytes=32,rows=sums,files=entries))
        masks=tmp/'masks';rep=audit(stage,masks,chunk_rows=CHUNK)
        eligible={(s,sp):0 for s in SOURCES for sp in SPLITS}; excluded=0
        # Stream filtered rows to temp files; source scans bounded by CHUNK.
        for e in rep['files']:
            s=origins[e['file']];sp=e['split']
            if not e['rows']:continue
            a=np.memmap(stage/e['file'],dtype='u1',mode='r',shape=(e['rows'],32))
            k=np.memmap(masks/e['mask'],dtype='u1',mode='r')
            if len(k)!=len(a) or sha(masks/e['mask'])!=e['mask_sha256']:raise ValueError('bad dedup mask')
            with (tmp/f'{s}-{sp}.raw').open('ab') as f:
                for lo in range(0,len(a),CHUNK):
                    b=np.ascontiguousarray(a[lo:lo+CHUNK][k[lo:lo+CHUNK]==1])
                    keys=key_array(b); ix=np.searchsorted(ex,keys)
                    hit=(ix<len(ex))&(ex[np.minimum(ix,len(ex)-1)]==keys)
                    excluded+=int(hit.sum()); b=b[~hit];b.tofile(f);eligible[s,sp]+=len(b)
            del a,k
        if sum(eligible.values())+excluded+rep['duplicates']!=raw_count:
            raise ValueError('filter accounting mismatch')
        category_report=None
        for s in SOURCES:
            if eligible[s,'train']<quota[s] or not eligible[s,'validation']:
                raise ValueError('insufficient distinct rows after dedup/holdout filtering: '+s)
            if s=='targeted' and tm.get('category_policy')=='balanced-40-35-15-10':
                # Rebalance after cross-source dedup, so the final 15% mix is
                # not silently dominated by the easiest available category.
                from n6_fresh_target import classify,balanced_quota,CATEGORIES
                src=tmp/'targeted-train.raw';counts_by_cat=np.zeros(len(CATEGORIES),dtype=np.int64)
                with src.open('rb') as f:
                    while data:=f.read(16384*32):
                        cat=classify(np.frombuffer(data,dtype='u1').reshape(-1,32))
                        counts_by_cat+=np.bincount(cat,minlength=len(CATEGORIES))
                if counts_by_cat[0]:raise ValueError('balanced target contains unclassified rows')
                desired,allocation=balanced_quota(quota[s],counts_by_cat)
                remaining_by_cat=counts_by_cat.copy();need_by_cat=allocation.copy()
                with src.open('rb') as f,(tmp/'targeted-chosen.raw').open('wb') as g:
                    while data:=f.read(16384*32):
                        a=np.frombuffer(data,dtype=ROW);cat=classify(a.view('u1').reshape(-1,32));chosen=[]
                        for k in range(1,len(CATEGORIES)):
                            ix=np.flatnonzero(cat==k);n=len(ix)
                            if not n:continue
                            rem=int(remaining_by_cat[k]);need=int(need_by_cat[k])
                            take=int(rng.hypergeometric(need,rem-need,n)) if n<rem else need
                            if take:chosen.append(ix if take==n else rng.choice(ix,size=take,replace=False))
                            remaining_by_cat[k]-=n;need_by_cat[k]-=take
                        if chosen:a[np.sort(np.concatenate(chosen))].tofile(g)
                if remaining_by_cat.any() or need_by_cat.any():raise AssertionError('category sampling mismatch')
                category_report=dict(policy=tm['category_policy'],available=dict(zip(CATEGORIES,map(int,counts_by_cat))),
                    desired=dict(zip(CATEGORIES,map(int,desired))),selected=dict(zip(CATEGORIES,map(int,allocation))),
                    shortfall=dict(zip(CATEGORIES,map(int,np.maximum(desired-allocation,0)))))
                continue
            # Exact uniform sampling without replacement, streaming by hypergeometric blocks.
            remaining=eligible[s,'train']; need=quota[s]
            with (tmp/f'{s}-train.raw').open('rb') as f,(tmp/f'{s}-chosen.raw').open('wb') as g:
                while data:=f.read(CHUNK*32):
                    a=np.frombuffer(data,dtype=ROW); n=len(a)
                    take=int(rng.hypergeometric(need,remaining-need,n)) if n<remaining else need
                    if take==n:a.tofile(g)
                    elif take:a[np.sort(rng.choice(n,size=take,replace=False))].tofile(g)
                    remaining-=n;need-=take
            if remaining or need:raise AssertionError('sampling mismatch')
        dest=tmp/'pack';dest.mkdir();files=[];counts={}
        for sp in SPLITS:
            ns=quota if sp=='train' else {s:eligible[s,sp] for s in SOURCES}
            n=sum(ns.values());counts[sp]=n;done=0
            suffix='chosen' if sp=='train' else 'validation'
            with (tmp/f'broad-{suffix}.raw').open('rb') as f,(tmp/f'targeted-{suffix}.raw').open('rb') as g:
                while done<n:
                    count=min(CHUNK,n-done)
                    special=(done+count)*ns['targeted']//n-done*ns['targeted']//n
                    a=np.fromfile(f,dtype=ROW,count=count-special); b=np.fromfile(g,dtype=ROW,count=special)
                    if len(a)+len(b)!=count or len(b)!=special:raise ValueError('truncated selected stream')
                    rows=np.concatenate((a,b));rows=rows[rng.permutation(count)]
                    name=f'{sp}-{done//CHUNK:05}.btd';p=dest/name
                    with p.open('wb') as h:rows.tofile(h);h.flush();os.fsync(h.fileno())
                    files.append(dict(file=name,split=sp,rows=count,sha256=sha(p)))
                    done+=count
                if f.read(1) or g.read(1):raise ValueError('unexpected surplus')
        if any(sha(p/'manifest.json')!=pairs[s][1] for s,p in zip(SOURCES,(broad,targeted))) or sha(campaign)!=cpin or sha(exclude)!=xpin:
            raise ValueError('input metadata changed')
        manifest=dict(schema=1,format='BTDATA1',record_bytes=32,rows=counts,files=files,
            status='quarantine-not-training-approved',release_approved=False,seed=seed,
            source_manifests={'broad':bpin,'targeted':tpin},source_campaign_sha256=cpin,
            teacher_net_sha256=cfg['net_sha256'],teacher_binaries={'selfplay':cfg['engine_sha256'],'relabel':tm['teacher_engine_sha256']},
            confirmed_same_teacher_configuration=True,excluded_keys_sha256=xpin,
            train_source_rows=quota,validation_source_rows={s:eligible[s,'validation'] for s in SOURCES},
            duplicates=rep['duplicates'],excluded=excluded,game_id_namespace='targeted high bit set',
            historical_wdl_warning='Targeted WDL may be historical; compare score-only and WDL mix separately.')
        if category_report is not None:manifest['target_train_categories']=category_report
        save(dest/'manifest.json',manifest);publish(dest,out)
        return manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('broad','targeted','campaign','exclude','out'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--total',type=int,required=True);p.add_argument('--percent',type=int,default=15)
    p.add_argument('--seed',type=int,default=6)
    p.add_argument('--same-teacher-confirmed',action='store_true')
    p.add_argument('--exclusive-cpu-confirmed',action='store_true')
    a=p.parse_args();m=build(**vars(a));print(json.dumps({k:v for k,v in m.items() if k!='files'},indent=2))
if __name__=='__main__':main()
