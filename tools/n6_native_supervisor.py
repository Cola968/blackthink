#!/usr/bin/env python3
"""Run/resume a fixed native selfplay campaign, quarantine only. No training/deploy.
Requires python-chess for the legacy deterministic opening generator.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
import time
import chess
from n6_native_qc import expected_split, validate_record, sha, REASONS

BLOCK = re.compile(r'block-(\d+)(\.partial)?$')

def opening(seed, game, length):
    rng=random.Random(int(hashlib.sha256(f'{seed}:game:{game}'.encode()).hexdigest()[:16],16))
    b=chess.Board(); moves=[]
    for _ in range(length):
        if b.is_game_over(claim_draw=True): break
        m=rng.choice(sorted(b.legal_moves,key=lambda m:m.uci())); moves.append(m.uci()); b.push(m)
    return ' '.join(moves) or '-'

def scan_worker(root, worker, cfg):
    """Verify complete committed prefix of this worker's fixed modulo partition."""
    next_game=worker; next_block=0; positions=0; committed=0; entries=[]
    for item in root.iterdir():
        m=BLOCK.fullmatch(item.name)
        if not m or not item.is_dir(): continue
        n=int(m[1]); next_block=max(next_block,n+1)
        if not m[2]: entries.append((n,item))
    for _,block in sorted(entries):
        seen=0
        with (block/'games.tsv').open() as ledger, (block/'train.btd').open('rb') as t, (block/'validation.btd').open('rb') as v:
            fs=(t,v)
            for row in ledger:
                g,s,w,n,reason=row.rstrip('\n').split('\t'); g,s,w,n=map(int,(g,s,w,n))
                if not(g==next_game and g<cfg['games'] and s==expected_split(cfg['seed'],g,cfg['validation_percent'])
                       and w in (-2,-1,0,1) and 0<=n<=cfg['max_plies'] and reason in REASONS
                       and (w==-2)==(reason=='ply-limit') and (w in (0,1))==(reason=='checkmate')
                       and (w!=-2 or n==0)):
                    raise ValueError(f'bad ledger/prefix {block}: {row}')
                for _ in range(n):
                    raw=fs[s].read(32)
                    game,stm,wdl=validate_record(raw)
                    if game!=g or wdl!=(1 if w==-1 else 2 if stm==w else 0): raise ValueError(f'bad record {block}')
                next_game+=cfg['workers']; positions+=n; committed+=1; seen+=1
            if not seen or seen>cfg['block_games'] or any(f.read(1) for f in fs):
                raise ValueError(f'empty/oversized block or extra rows: {block}')
    return next_game,next_block,positions,committed

def params(values):
    out={}
    for v in values:
        name,sep,value=v.partition('=')
        if not sep or not name or name in out: raise ValueError('unique --param Name=Value required')
        out[name]=int(value)
    return out

def campaign(a):
    if not (1<=a.workers<=64 and 0<a.games<=2**32 and a.nodes>0 and a.fast_nodes>0 and 0<=a.random_plies<=a.max_plies
            and a.max_plies>0 and a.sample_every>0 and a.sample_every%2==1 and a.hash>0 and a.block_games>0 and 0<a.validation_percent<100 and a.seed>=0):
        raise ValueError('invalid campaign configuration')
    if a.eval_file is None and not a.smoke_classical: raise ValueError('teacher network required (or explicit --smoke-classical)')
    if a.eval_file is not None and a.smoke_classical: raise ValueError('choose one teacher mode')
    engine=a.engine.resolve(); net=a.eval_file.resolve() if a.eval_file else None
    root=a.out.resolve(); root.mkdir(parents=True,exist_ok=True)
    lock=root/'owner.lock'
    # Never auto-remove a stale lock: previous worker processes may still be alive.
    lock.mkdir()
    processes=[]; files=[]; cleanup_ok=False
    try:
        (lock/'pid.txt').write_text(str(__import__('os').getpid()))
        cfg={'schema':'N6-native-quarantine-v1','engine':str(engine),'engine_sha256':sha(engine),'network':str(net) if net else None,
             'network_sha256':sha(net) if net else None,'python_chess':chess.__version__,'python_version':__import__('sys').version,
             'workers':a.workers,'games':a.games,'nodes':a.nodes,'fast_nodes':a.fast_nodes,'random_plies':a.random_plies,'max_plies':a.max_plies,
             'sample_every':a.sample_every,'hash':a.hash,'block_games':a.block_games,'seed':a.seed,'validation_percent':a.validation_percent,
             'params':params(a.param)}
        manifest=root/'run.json'
        if manifest.exists():
            if json.loads(manifest.read_text())!=cfg: raise ValueError('resume configuration/teacher mismatch')
        else:
            if any(root.glob('worker-*')): raise ValueError('worker data exists without manifest')
            with manifest.open('x') as f: json.dump(cfg,f,indent=2); f.write('\n')
        scans=[]
        for w in range(a.workers):
            d=root/f'worker-{w:02d}'; d.mkdir(exist_ok=True)
            scans.append(scan_worker(d,w,cfg))
        print(json.dumps({'preflight_committed_games':sum(s[3] for s in scans),'preflight_records':sum(s[2] for s in scans)}),flush=True)
        for w,(first,block,_,_) in enumerate(scans):
            if first>=a.games: continue
            d=root/f'worker-{w:02d}'; jobs=d/f'jobs-{block}.txt'; log=d/f'run-{block}.log'
            # Files prevent stdin/stdout pipe deadlock and avoid a full list in memory.
            with jobs.open('w') as f:
                for game in range(first,a.games,a.workers): f.write(f'{game} {opening(a.seed,game,a.random_plies)}\n')
            cmd=[str(engine),'--btd-dir',str(d),'--start-block',str(block),'--block-games',str(a.block_games),
                 '--nodes',str(a.nodes),'--fast-nodes',str(a.fast_nodes),'--hash',str(a.hash),'--random-plies',str(a.random_plies),
                 '--max-plies',str(a.max_plies),'--sample-every',str(a.sample_every),'--split-seed',str(a.seed),'--validation-percent',str(a.validation_percent)]
            if net: cmd+=['--eval-file',str(net)]
            for k,v in sorted(cfg['params'].items()): cmd+=['--param',f'{k}={v}']
            inp=jobs.open(); out=log.open('a'); files.extend((inp,out))
            processes.append((w,subprocess.Popen(cmd,stdin=inp,stdout=out,stderr=subprocess.STDOUT)))
        while any(p.poll() is None for _,p in processes):
            if any(p.poll() not in (None,0) for _,p in processes): raise RuntimeError('worker failed; see logs; completed blocks preserved')
            time.sleep(.2)
        if any(p.returncode for _,p in processes): raise RuntimeError('worker failed; see logs')
        final=[scan_worker(root/f'worker-{w:02d}',w,cfg) for w in range(a.workers)]
        if sum(s[3] for s in final)!=a.games: raise RuntimeError('incomplete campaign')
        report={'status':'quarantine-complete-not-D1-D6-approved','games':a.games,'records':sum(s[2] for s in final),'config_sha256':sha(manifest)}
        print(json.dumps(report),flush=True);return report
    finally:
        # Only terminate workers launched by this invocation, not other chess jobs.
        try:
            for _,p in processes:
                if p.poll() is None: p.terminate()
            for _,p in processes:
                try: p.wait(timeout=10)
                except subprocess.TimeoutExpired: p.kill();p.wait(timeout=10)
            cleanup_ok=True
        finally:
            for f in files:f.close()
            if cleanup_ok:
                (lock/'pid.txt').unlink(missing_ok=True);lock.rmdir()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',type=Path,required=True); p.add_argument('--eval-file',type=Path);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--smoke-classical',action='store_true');p.add_argument('--param',action='append',default=[])
    for k,v in [('workers',8),('games',10000),('nodes',40000),('fast-nodes',8000),('random-plies',8),('max-plies',300),('sample-every',3),('hash',16),('block-games',500),('seed',7),('validation-percent',10)]:
        p.add_argument('--'+k,type=int,default=v)
    campaign(p.parse_args())

if __name__=='__main__':main()
