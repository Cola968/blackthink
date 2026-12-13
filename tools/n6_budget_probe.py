#!/usr/bin/env python3
"""Measure signal fidelity vs 40k on representative TRAIN FENs.
A shallow label is not a 40k label. No production config is changed.
All difficult categories remain 40k; final training & independent gates mandatory.
"""
import argparse
import hashlib,json,math,random,subprocess,time
from pathlib import Path
from n6_label_blocks import block_iter,sha,validate

def score(row):
    i,s,d,m,n=row.split(b"\t");k,v=s.split()
    return k,int(v),m,int(n)
def run(a,rows,budget):
    ids=[int(row.split(b"\t")[0]) for row in rows];start=time.perf_counter()
    r=subprocess.run([str(a.engine),"label-parallel",str(a.net),str(budget),str(a.hash),"fresh",str(a.workers)],
                     input=b"".join(rows),capture_output=True,check=True,timeout=900)
    dt=time.perf_counter()-start;validate(r.stdout,ids)
    return [score(row) for row in r.stdout.splitlines()],dt
def metrics(a,ref,current,budget,dt,full_dt):
    errors=sorted(abs(x[1]-y[1]) for x,y in zip(ref,current) if x[0]==y[0]==b"cp")
    mate_changes=sum(x[:2]!=y[:2] for x,y in zip(ref,current) if x[0]==b"mate" or y[0]==b"mate")
    n=len(ref);bad=sum(e>=150 for e in errors)+mate_changes
    mae=sum(errors)/len(errors) if errors else None
    z=1.96;p=bad/n;upper=(p+z*z/(2*n)+z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)
    # Node cost is deterministic; measured wall speed can differ because of setup and cache.
    shallow=sum(x[3] for x in current)/n;deep=sum(x[3] for x in ref)/n
    mean=shallow*(1-a.hard_fraction)+deep*a.hard_fraction
    return {"budget":budget,"rows":n,"cp_pairs":len(errors),"cp_mae":mae,"cp_p95_abs_error":errors[min(len(errors)-1,int(.95*len(errors)))] if errors else None,
            "mate_score_changes":mate_changes,
            "bad_150cp_or_mate":bad,"bad_upper_95":upper,"bestmove_changes":sum(x[2]!=y[2] for x,y in zip(ref,current)),
            "seconds":dt,"actual_representative_speedup":full_dt/dt,
            "mixed_mean_nodes":mean,"mixed_node_speedup":deep/mean,
            "projected_mixed_labels_s_at_baseline":a.baseline_rate*deep/mean,
            "fidelity_gate":n>=600 and bad==0 and upper<=.01 and mae is not None and mae<=25}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","net","input","out"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--rows",type=int,default=2000);p.add_argument("--workers",type=int,default=12)
    p.add_argument("--hash",type=int,default=16);p.add_argument("--hard-fraction",type=float,default=.25)
    p.add_argument("--baseline-rate",type=float,default=500)
    p.add_argument("--representative-only-confirmed",action="store_true");p.add_argument("--exclusive-cpu-confirmed",action="store_true")
    a=p.parse_args()
    if not(a.representative_only_confirmed and a.exclusive_cpu_confirmed):p.error("verified representative training jobs and exclusive CPU required")
    if a.out.exists() or not (1<=a.rows<=10000 and 1<=a.workers<=16 and 1<=a.hash<=1024 and 0<=a.hard_fraction<1 and a.baseline_rate>0):
        p.error("configuration/output")
    before={str(x):sha(x) for x in (a.engine,a.net,a.input)}
    rng=random.Random(631);sample=[];n=0
    for _,_,raw in block_iter(a.input,1000):
        for row in raw.splitlines(keepends=True):
            if len(row.strip().split(b"\t"))!=2 or len(row.split(b"\t",1)[1].split())!=6:raise ValueError("ID TAB FEN required")
            n+=1
            if len(sample)<a.rows:sample.append(row)
            else:
                j=rng.randrange(n)
                if j<a.rows:sample[j]=row
    sample.sort(key=lambda r:int(r.split(b"\t")[0]))
    if not sample:raise ValueError("empty")
    full,dt=run(a,sample,40000)
    results=[]
    for budget in (4000,8000,12000,16000,24000):
        current,sec=run(a,sample,budget)
        result=metrics(a,full,current,budget,sec,dt);results.append(result)
        print(json.dumps(result),flush=True)
    if any(sha(Path(x))!=h for x,h in before.items()):raise ValueError("source changed")
    report={"hashes":before,"sample_sha256":hashlib.sha256(b"".join(sample)).hexdigest(),
            "hard_fraction":a.hard_fraction,"baseline_rate_assumption":a.baseline_rate,"full_seconds":dt,"rows":len(sample),
            "results":results,"release_approved":False,"training_approved":False}
    a.out.write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
