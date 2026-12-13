#!/usr/bin/env python3
"""Replay-only experiment: compare warm soft-node labels with 40k references.
Input is strictly increasing game ID and legal UCI moves from startpos.
One game per line; each worker owns its complete game history. No training export.
"""
import argparse, concurrent.futures, hashlib, json, statistics, subprocess, time
from pathlib import Path

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def measure(a, mode, jobs):
    def one(j):
        sid=int(j.split()[0])
        r=subprocess.run([str(a.engine),'label-soft-pilot',str(a.net),str(a.hash),mode,str(a.opening)],
                         input=j,capture_output=True,check=True,timeout=300)
        rows={}
        for line in r.stdout.decode('ascii').splitlines():
            game,ply,score,depth,move,nodes,spike,soft=line.split('\t')
            k,v=score.split()
            idx=(int(game),int(ply))
            if idx[0]!=sid or idx in rows or k not in ('cp','mate') or int(nodes)<1 or int(depth)<1 or spike not in ('0','1') or soft not in ('0','1'):
                raise ValueError('bad native output')
            rows[idx]=(k,int(v),int(depth),move,int(nodes),int(spike),int(soft))
        if not rows:raise ValueError('empty game output')
        return rows
    t=time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
        rows={}
        for result in pool.map(one,jobs):
            if rows.keys() & result.keys():raise ValueError('duplicate output')
            rows.update(result)
    return rows,time.perf_counter()-t
def compare(ref,cur,dt):
    if ref.keys()!=cur.keys():raise ValueError('replay mismatch')
    errors=[];mate=miss=move=0
    for i,x in ref.items():
        y=cur[i]
        if x[0]==y[0]=='cp':
            diff=abs(x[1]-y[1]);errors.append(diff);miss+=diff>=150
        elif x[:2]!=y[:2]:mate+=1
        move+=x[3]!=y[3]
    n=len(cur)
    return dict(rows=n,games=len({i[0] for i in cur}),cp_mae=statistics.mean(errors) if errors else None,
                severe_cp=miss,mate_score_changes=mate,severe_total=miss+mate,bestmove_changes=move,
                mean_nodes=statistics.mean(r[4] for r in cur.values()),
                median_depth=statistics.median(r[2] for r in cur.values()),
                spike_rows=sum(r[5] for r in cur.values()),soft_stops=sum(r[6] for r in cur.values()),
                seconds=dt,rows_per_second=n/dt)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('engine','net','games','out'):p.add_argument('--'+k,type=lambda x:Path(x).resolve(),required=True)
    p.add_argument('--hash',type=int,default=32);p.add_argument('--opening',type=int,default=4)
    p.add_argument('--workers',type=int,default=4);p.add_argument('--training-only-confirmed',action='store_true')
    p.add_argument('--exclusive-cpu-confirmed',action='store_true')
    p.add_argument('--modes',nargs='+',choices=('warm40','warm7','hard7','spike','spike-narrow','spike-predict','spike-yield','spike-rapid'),default=('warm40','warm7','hard7','spike'))
    a=p.parse_args()
    if not(a.training_only_confirmed and a.exclusive_cpu_confirmed) or a.out.exists() or not 1<=a.workers<=16 or not 1<=a.hash<=256 or not 0<=a.opening<=40:
        p.error('explicit isolated diagnostic on own training/development games required; output must be new')
    jobs=a.games.read_bytes().splitlines(keepends=True)
    ids=[int(j.split()[0]) for j in jobs]
    if not ids or any(y<=x for x,y in zip(ids,ids[1:])) or any(not j.endswith(b'\n') for j in jobs):
        raise ValueError('invalid game IDs')
    before={str(v):sha(v) for v in (a.engine,a.net,a.games)}
    ref,dt=measure(a,'fresh40',jobs)
    results={'fresh40':compare(ref,ref,dt)}
    print('fresh40',json.dumps(results['fresh40']),flush=True)
    for mode in a.modes:
        cur,sec=measure(a,mode,jobs)
        results[mode]=compare(ref,cur,sec)
        print(mode,json.dumps(results[mode]),flush=True)
    if any(sha(Path(x))!=h for x,h in before.items()):raise ValueError('changed sources')
    a.out.write_text(json.dumps({'hashes':before,'results':results,'training_approved':False,'release_approved':False},indent=2)+'\n')
if __name__=='__main__':main()
