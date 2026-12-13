#!/usr/bin/env python3
"""Like-for-like native selfplay throughput; isolated experimental roots only."""
import argparse,concurrent.futures,hashlib,json,statistics,subprocess,time
from pathlib import Path
from n6_scale100 import check_block,sha,save,teacher_params,replay
from types import SimpleNamespace

def trial(a,profile,repeat):
    root=a.out/f'{repeat}-{profile}';root.mkdir()
    c=dict(schema='n6-scale100-v1',engine_sha256=sha(a.engine),net_sha256=sha(a.net),seed=a.seed+repeat,hash=a.hash,
           block_games=a.block_games,opening_plies=8,max_plies=400,sample_every=1,profile=profile,deep_percent=5,validation_percent=10,nodes=40000)
    params=teacher_params(a.teacher_param)
    if params:c["teacher_params"]=params
    save(root/"campaign.json",c)
    def one(j):
        p=root/f'chunk-{j:09}';p.mkdir()
        cmd=[str(a.engine),'--eval-file',str(a.net),'--btd-dir',str(p),'--native-openings','--split-seed',str(c['seed']),
            '--block-games',str(a.block_games),'--hash',str(a.hash),'--random-plies','8','--max-plies','400','--sample-every','1','--nodes','40000',
            '--experimental-soft-profile',profile,'--deep-sample-percent','5']
        for param in a.teacher_param:cmd+=['--param',param]
        start=j*a.block_games
        with (p/'worker.log').open('wb') as f:subprocess.run(cmd,input=''.join(f'{i}\n' for i in range(start,start+a.block_games)).encode(),stdout=f,check=True,timeout=600)
        r=check_block(p,j,c,False);save(p/'receipt.json',r);logs=[json.loads(l) for l in (p/'worker.log').read_text().splitlines()]
        return r,sum(g['nodes'] for g in logs),sum(g['searches'] for g in logs)
    t=time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:rs=list(pool.map(one,range(a.games//a.block_games)))
    dt=time.perf_counter()-t;train=sum(r[0]['rows']['train'] for r in rs);val=sum(r[0]['rows']['validation'] for r in rs);nodes=sum(r[1] for r in rs);searches=sum(r[2] for r in rs)
    if a.replay_games:replay(SimpleNamespace(root=root,games=a.replay_games))
    return dict(profile=profile,repeat=repeat,train=train,validation=val,seconds=dt,raw_train_rows_s=train/dt,nodes=nodes,searches=searches,
        rows_per_search=(train+val)/searches,nodes_per_train_row=nodes/max(1,train),unfinished=sum(r[0]['unfinished'] for r in rs),games=a.games)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('engine','net','out'):p.add_argument('--'+key,type=lambda x:Path(x).resolve(),required=True)
    p.add_argument('--workers',type=int,default=4);p.add_argument('--games',type=int,default=64);p.add_argument('--block-games',type=int,default=8)
    p.add_argument('--hash',type=int,default=32);p.add_argument('--seed',type=int,default=2001);p.add_argument('--repeats',type=int,default=2)
    p.add_argument('--replay-games',type=int,default=0,help='sample independent python-chess replay outside timing');p.add_argument('--teacher-param',action='append',default=[]);p.add_argument('--profiles',nargs='+',choices=('spike-narrow','spike-predict','spike-yield','spike-rapid','spike-forced','spike-rapid-forced'),default=['spike-narrow','spike-predict','spike-yield','spike-rapid','spike-forced','spike-rapid-forced'])
    p.add_argument('--exclusive-cpu-confirmed',action='store_true');p.add_argument('--owner-approved-datagen',action='store_true');a=p.parse_args()
    if not(a.exclusive_cpu_confirmed and a.owner_approved_datagen) or a.out.exists() or not 1<=a.workers<=16 or not 1<=a.block_games<=128 or a.games%a.block_games or a.games<a.block_games or not 1<=a.repeats<=4:p.error('explicit isolated pilot approval, new output, valid block geometry required')
    a.out.mkdir();r=[];pins={str(p):sha(p) for p in (a.engine,a.net)}
    for k in range(a.repeats):
        for profile in (a.profiles if k%2==0 else list(reversed(a.profiles))):
            report=trial(a,profile,k);r.append(report);print(json.dumps(report),flush=True)
    if any(sha(Path(p))!=h for p,h in pins.items()):raise ValueError('input changed')
    summary={p:{'median_train_rows_s':statistics.median(x['raw_train_rows_s'] for x in r if x['profile']==p),'median_nodes_per_train_row':statistics.median(x['nodes_per_train_row'] for x in r if x['profile']==p)} for p in a.profiles}
    result=dict(pins=pins,teacher_params=a.teacher_param,scope='raw training rows, not unique or QC-approved; different search policy changes games',replay_games=a.replay_games,results=r,summary=summary,release_approved=False)
    (a.out/'report.json').write_text(json.dumps(result,indent=2));print(json.dumps(summary))
if __name__=='__main__':main()
