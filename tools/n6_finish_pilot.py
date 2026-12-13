#!/usr/bin/env python3
"""Finish a broad N6 pilot using fresh deep target40 labels. Never train/deploy.
A data-ready receipt is NOT the Codex acceptance-ready/CPU-release handoff.
"""
import argparse,json,math,sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from n6_scale100 import cfg,run,pack,scan,totals,sha,save
from n6_pilot5 import checked_replay,load_broad
from n6_fresh_target import classify,select,CATEGORIES
from n6_mix_packs import build,load_pack

def inventory(path):
    m,_=load_pack(path);counts={s:np.zeros(len(CATEGORIES),dtype=np.int64) for s in ('train','validation')}
    for e in m['files']:
        if not e['rows']:continue
        a=np.memmap(path/e['file'],mode='r',dtype='u1',shape=(e['rows'],32))
        for lo in range(0,len(a),16384):counts[e['split']]+=np.bincount(classify(a[lo:lo+16384]),minlength=len(CATEGORIES))
        del a
    return {s:dict(zip(CATEGORIES,map(int,c))) for s,c in counts.items()}

def next_raw(current,counts,targets,cap):
    if all(counts[s]>=targets[s] for s in targets):return None
    if current>=cap:raise ValueError('target source cap reached; inspect category yield, no silent scale-up')
    return min(cap,max(current+max(1,current//10),math.ceil(max(current*targets[s]/max(1,counts[s]) for s in targets)*1.05)))

def finish(a):
    if not(a.exclusive_cpu_confirmed and a.owner_approved_datagen and a.native_build_confirmed):
        raise ValueError('explicit CPU, datagen and driver-only build confirmation required')
    roots=(a.broad_root,a.broad_pack,a.target_root,a.out)
    if any(x==y or x in y.parents or y in x.parents for i,x in enumerate(roots) for y in roots[i+1:]):
        raise ValueError('separate, non-nested input/campaign/output paths required')
    bp=a.broad_root/'campaign.json';bc=json.loads(bp.read_text());bm=load_broad(a.broad_pack,bp,a.exclude_keys)
    if sha(a.net)!=bc['net_sha256'] or sha(a.net)!=a.expected_net_sha or sha(a.engine)!=a.expected_engine_sha:
        raise ValueError('frozen net or driver hash mismatch')
    if not 0<a.initial_raw<=a.raw_cap<=5_000_000 or not 1<=a.total<=5_000_000 or a.percent not in (10,15):
        raise ValueError('pilot limit exceeded')
    q=a.total*a.percent//100
    if not q or bm['rows']['train']<a.total-q:raise ValueError('broad pack too small')
    if a.seed==bc['seed']:raise ValueError('target requires a fresh seed')
    opts=dict(engine=a.engine,net=a.net,root=a.target_root,workers=a.workers,hash=bc['hash'],seed=a.seed,
        teacher_param=[f'{k}={v}' for k,v in bc.get('teacher_params',{}).items()],block_games=bc['block_games'],opening=bc['opening_plies'],
        max_plies=bc['max_plies'],sample_every=bc['sample_every'],deep_percent=0,max_games=(1_000_000//bc['block_games'])*bc['block_games'],
        timeout=1800,profile='target40',execute=True,exclusive_cpu_confirmed=True,owner_approved_datagen=True,
        experimental_profile_confirmed=True,scale_approved=False)
    tc=a.target_root/'campaign.json';a.out.mkdir(parents=True,exist_ok=True);lock=a.out/'finish.lock';lock.mkdir()
    try:
        mixed=a.out/'mixed';ready=a.out/'DATA-READY.json'
        pins=dict(broad_campaign_sha256=sha(bp),broad_pack_sha256=sha(a.broad_pack/'manifest.json'),excluded_keys_sha256=sha(a.exclude_keys),
                  target_engine_sha256=a.expected_engine_sha,teacher_net_sha256=a.expected_net_sha,total=a.total,percent=a.percent,seed=a.seed,raw_cap=a.raw_cap)
        plan=a.out/'plan.json'
        if plan.exists():
            if json.loads(plan.read_text())!=pins:raise ValueError('finish plan differs')
        else:save(plan,pins)
        if ready.exists():
            r=json.loads(ready.read_text());load_pack(mixed)
            if r.get('plan_sha256')!=sha(plan) or r.get('mixed_manifest_sha256')!=sha(mixed/'manifest.json'):
                raise ValueError('data-ready receipt mismatch')
            print(json.dumps(r),flush=True);return r
        if mixed.exists():raise ValueError('mixed output without receipt: inspect before retry')
        goal={'train':math.ceil(q*1.14),'validation':max(1,math.ceil(q*.12))}
        want=a.initial_raw
        while True:
            if tc.exists():
                c=json.loads(tc.read_text())
                if cfg(SimpleNamespace(**opts))!=c:raise ValueError('target config mismatch')
                found=scan(a.target_root,c);raw=totals(found)['train'];want=max(want,raw)
            else:raw=0
            # Existing last wave can overshoot cap, but never schedule further above cap.
            if raw<want:run(SimpleNamespace(**opts,raw_train_target=min(want,a.raw_cap)))
            c=json.loads(tc.read_text());found=scan(a.target_root,c);raw=totals(found)['train'];blocks=len(found)
            if not found:raise ValueError('empty target campaign')
            checked_replay(a.target_root,min(512,blocks*c['block_games']))
            source=a.out/f'deep-pack-{blocks}'
            if not source.exists():pack(SimpleNamespace(root=a.target_root,out=source,exclude_keys=a.exclude_keys,exclusive_cpu_confirmed=True))
            sm=load_broad(source,tc,a.exclude_keys)
            expected=[(i,sha(a.target_root/f'chunk-{i:09}'/'receipt.json')) for i in sorted(found)]
            if [(r['index'],r['receipt_sha256']) for r in sm['sources']]!=expected:raise ValueError('target pack changed or stale')
            inv=inventory(source);counts={s:sum(inv[s][k] for k in CATEGORIES[1:]) for s in goal}
            print(json.dumps(dict(stage='target-inventory',raw_train=raw,eligible=counts,categories=inv,goal=goal)),flush=True)
            nxt=next_raw(raw,counts,goal,a.raw_cap)
            if nxt is not None:want=nxt;continue
            # Quota may be oversampled further on retry; no duplicate records.
            selected=a.out/f'targeted-{blocks}'
            if not selected.exists():select(source,tc,bp,a.exclude_keys,selected,goal['train'],goal['validation'],a.seed,a.expected_engine_sha,True)
            else:
                m,_=load_pack(selected)
                if m.get('source_pack_manifest_sha256')!=sha(source/'manifest.json') or m.get('broad_campaign_sha256')!=sha(bp) or m.get('category_policy')!='balanced-40-35-15-10' or m['rows']!=goal:raise ValueError('stale selection')
            try:r=build(a.broad_pack,selected,bp,a.exclude_keys,mixed,a.total,a.percent,a.seed,True,True)
            except ValueError as e:
                if 'insufficient distinct rows after dedup/holdout filtering: targeted' not in str(e) or raw>=a.raw_cap:raise
                want=min(a.raw_cap,max(raw+1,math.ceil(raw*1.15)));continue
            result=dict(schema=1,status='data-ready',cpu_release_confirmed=False,release_approved=False,
                plan_sha256=sha(plan),mixed_pack=str(mixed),mixed_manifest_sha256=sha(mixed/'manifest.json'),rows=r['rows'],
                train_source_rows=r['train_source_rows'],target_train_categories=r.get('target_train_categories'),
                next_stage='training/export first; separate acceptance handoff after CPU release')
            save(ready,result);print(json.dumps(result),flush=True);return result
    finally:lock.rmdir()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('broad-root','broad-pack','target-root','out','engine','net','exclude-keys'):
        p.add_argument('--'+name,type=lambda s:Path(s).resolve(),required=True)
    for name in ('expected-net-sha','expected-engine-sha'):p.add_argument('--'+name,required=True)
    p.add_argument('--total',type=int,default=5_000_000);p.add_argument('--percent',type=int,default=15)
    p.add_argument('--workers',type=int,default=16,choices=range(1,17));p.add_argument('--seed',type=int,default=991)
    p.add_argument('--initial-raw',type=int,default=100_000);p.add_argument('--raw-cap',type=int,default=3_000_000)
    for name in ('exclusive-cpu-confirmed','owner-approved-datagen','native-build-confirmed'):p.add_argument('--'+name,action='store_true')
    finish(p.parse_args())
if __name__=='__main__':main()
