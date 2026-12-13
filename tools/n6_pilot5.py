#!/usr/bin/env python3
"""Resume-safe one-command 5M pilot. Never launch competing tests or deploy."""
import argparse, importlib.util, json, math, sys, time
from pathlib import Path
from types import SimpleNamespace
from n6_scale100 import run, pack, replay, sha
from n6_mix_packs import build, load_pack

TOTAL=5_000_000
FIRST_RAW=5_000_000
RAW_CAP=8_000_000

def next_target(raw, unique, goal, cap=RAW_CAP):
    if unique>=goal:return None
    if raw>=cap:raise ValueError('pilot raw cap reached; inspect yield before expanding')
    return min(cap,max(raw+100_000,math.ceil(raw*goal/max(1,unique)*1.03)))

def load_broad(path, campaign, exclusions):
    m,_=load_pack(path)
    if m.get('source_campaign_sha256')!=sha(campaign) or m.get('excluded_keys_sha256')!=sha(exclusions):
        raise ValueError('existing pack has wrong campaign/holdout pin')
    return m

def checked_replay(root,games):
    lock=root/'owner.lock';lock.mkdir()
    try:replay(SimpleNamespace(root=root,games=games))
    finally:lock.rmdir()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ('engine','net','root','out','exclude-keys'):
        p.add_argument('--'+x,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument('--targeted',type=lambda s:Path(s).resolve())
    p.add_argument('--expected-net-sha',required=True)
    p.add_argument('--expected-engine-sha',required=True)
    p.add_argument('--workers',type=int,default=12,choices=range(1,17))
    p.add_argument('--hash',type=int,default=32,choices=range(1,257))
    p.add_argument('--teacher-param',action='append',default=[])
    p.add_argument('--percent',type=int,default=15,choices=(10,15))
    p.add_argument('--first-raw',type=int,default=FIRST_RAW,help='first dedup checkpoint; extend only if verified broad unique goal misses')
    p.add_argument('--profile',choices=('spike-narrow','spike-predict','spike-yield','spike-rapid','spike-forced','spike-rapid-forced','warm40'),default='spike-narrow')
    p.add_argument('--exclusive-cpu-confirmed',action='store_true')
    p.add_argument('--owner-approved-datagen',action='store_true')
    p.add_argument('--same-teacher-confirmed',action='store_true')
    a=p.parse_args()
    if not(a.exclusive_cpu_confirmed and a.owner_approved_datagen):
        p.error('requires explicit exclusive CPU and pilot approval')
    if not TOTAL*(100-a.percent)//100<=a.first_raw<=FIRST_RAW:p.error("first raw checkpoint must cover broad quota and stay within 5M")
    if a.targeted and not a.same_teacher_confirmed:p.error('targeted mix requires same teacher confirmation')
    if importlib.util.find_spec('chess') is None:p.error('run from QA venv with python-chess')
    if sha(a.net)!=a.expected_net_sha.lower() or sha(a.engine)!=a.expected_engine_sha.lower():
        p.error('teacher hash mismatch')
    if not a.exclude_keys.is_file() or not a.exclude_keys.stat().st_size:p.error('missing frozen exclusions')
    if a.root==a.out or a.root in a.out.parents or a.out in a.root.parents:
        p.error('root and output must be separate, non-nested directories')
    a.out.mkdir(parents=True,exist_ok=True)
    lock=a.out/'pilot.lock';lock.mkdir()
    try:
        # Fixed geometry, including seed, so every milestone reuses the same immutable prefix.
        opts=dict(engine=a.engine,net=a.net,root=a.root,workers=a.workers,hash=a.hash,seed=7,teacher_param=a.teacher_param,
                  block_games=64,opening=8,max_plies=400,sample_every=1,deep_percent=0 if a.profile=='warm40' else 5,
                  max_games=1_000_000,timeout=1800,profile=a.profile,execute=True,
                  exclusive_cpu_confirmed=True,owner_approved_datagen=True,
                  experimental_profile_confirmed=a.profile!='warm40',scale_approved=False)
        campaign=a.root/'campaign.json'
        started=time.monotonic()
        # Small early run + independent replay before burning hours on the full pilot.
        run(SimpleNamespace(**opts,raw_train_target=5_000))
        checked_replay(a.root,128)
        goal=TOTAL*(100-a.percent)//100
        raw=a.first_raw
        # The 5M final mixed target may need >5M raw selfplay rows due to dedup/retention.
        # The explicit pilot approval authorizes up to RAW_CAP only for this exact 5M stage.
        while True:
            dest=a.out/f'broad-rawtarget-{raw}'
            if dest.exists():
                m=load_broad(dest,campaign,a.exclude_keys)
            else:
                run(SimpleNamespace(**(opts|{'scale_approved':raw>FIRST_RAW}),raw_train_target=raw))
                checked_replay(a.root,512)
                pack(SimpleNamespace(root=a.root,out=dest,exclude_keys=a.exclude_keys,exclusive_cpu_confirmed=True))
                m=load_broad(dest,campaign,a.exclude_keys)
            unique=m['rows']['train']
            print(json.dumps(dict(stage='pilot-broad',unique_train_rows=unique,goal=goal,
                  pack=str(dest),elapsed_s=round(time.monotonic()-started),
                  target_source_required=TOTAL-goal)),flush=True)
            nxt=next_target(raw,unique,goal)
            if nxt is None:break
            raw=nxt
        if not a.targeted:
            print(json.dumps(dict(status='broad-pilot-ready-targeted-source-pending',broad_pack=str(dest),
                                  required_target_unique=TOTAL-goal,release_approved=False)),flush=True)
            return
        mixed=a.out/'mixed-5m'
        if mixed.exists():
            m,_=load_pack(mixed);_,targetpin=load_pack(a.targeted)
            if m.get('source_manifests')!={'broad':sha(dest/'manifest.json'),'targeted':targetpin} or m['rows']['train']!=TOTAL or m.get('excluded_keys_sha256')!=sha(a.exclude_keys) or m.get('source_campaign_sha256')!=sha(campaign):
                raise ValueError('existing mixed pack provenance mismatch')
        else:
            m=build(dest,a.targeted,campaign,a.exclude_keys,mixed,TOTAL,a.percent,6,True,True)
        print(json.dumps(dict(status='mixed-5m-ready-for-QC-and-training',pack=str(mixed),
                              rows=m['rows'],train_source_rows=m['train_source_rows'],release_approved=False)),flush=True)
    finally:
        lock.rmdir()
if __name__=='__main__':main()
