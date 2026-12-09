"""Isolated native self-play worker scaling, without modifying production files.

Run with production paused at a safe checkpoint (or on another machine).
Compare real node/sample throughput and exact non-timing records.  Repeated
openings are timing fixtures, not a dataset. Never train on these outputs.
"""
import argparse
import concurrent.futures
import hashlib
import json
import statistics
import subprocess
import time
from pathlib import Path

def run_worker(exe, opts, jobs):
    if not jobs:
        return []
    p = subprocess.run([exe, *opts], input="".join(jobs), text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    records = [json.loads(line) for line in p.stdout.splitlines()]
    expected = [int(j.split()[0]) for j in jobs]
    if [r["index"] for r in records] != expected:
        raise RuntimeError("job/result mismatch")
    for record in records:
        for field in ("game_seconds", "seconds_sampled", "seconds_fast"):
            record["stats"].pop(field, None)
    return records

def measure(exe, opts, jobs, workers):
    start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_worker, exe, opts, jobs[i::workers])
                   for i in range(workers)]
        rows = [r for f in futures for r in f.result()]
    seconds = time.perf_counter() - start
    rows.sort(key=lambda r:r["index"])
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True,
                          separators=(",",":")).encode()).hexdigest()
    nodes = sum(r["stats"]["nodes_sampled"] + r["stats"]["nodes_fast"] for r in rows)
    samples = sum(len(r["samples"]) for r in rows)
    return dict(seconds=seconds, games=len(rows), nodes=nodes, samples=samples,
                nodes_per_s=nodes/seconds, games_per_min=len(rows)*60/seconds,
                raw_samples_per_hour=samples*3600/seconds, digest=digest)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--native",required=True)
    p.add_argument("--net",required=True)
    p.add_argument("--openings",required=True)
    p.add_argument("--workers",nargs="+",type=int,default=[8,12,16])
    p.add_argument("--repeat",type=int,default=32)
    p.add_argument("--runs",type=int,default=3)
    p.add_argument("--nodes",type=int,default=4000)
    p.add_argument("--fast-nodes",type=int,default=400)
    p.add_argument("--hash",type=int,default=16)
    p.add_argument("--out",required=True)
    a=p.parse_args()
    if min([a.repeat,a.runs,*a.workers,a.nodes,a.hash])<1 or a.fast_nodes<0:
        p.error("non-positive configuration")
    exe=str(Path(a.native).resolve()); net=str(Path(a.net).resolve())
    openings=[line.split(maxsplit=1)[1] for line in Path(a.openings).read_text().splitlines() if line.strip()]
    jobs=[f"{i} {op}\n" for i,op in enumerate(openings*a.repeat)]
    if not jobs: p.error("empty fixture")
    opts=["--eval-file",net,"--nodes",str(a.nodes),"--fast-nodes",str(a.fast_nodes),
          "--hash",str(a.hash),"--random-plies","8","--max-plies","300","--sample-every","3"]
    ref=None; results={str(w):[] for w in a.workers}
    for run in range(a.runs):
        order=a.workers if run%2==0 else list(reversed(a.workers))
        for w in order:
            m=measure(exe,opts,jobs,w)
            ref=ref or m["digest"]
            if m["digest"] != ref: raise RuntimeError("deterministic parity failed")
            results[str(w)].append(m)
            print(w, m["games_per_min"], flush=True)
    summary={w:statistics.median(m["games_per_min"] for m in v) for w,v in results.items()}
    report=dict(runs=results, median_games_per_min=summary,
                best_workers=int(max(summary,key=summary.get)), exact_parity=True,
                note="Raw native samples; not filtered or deduplicated training positions.")
    Path(a.out).write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(summary))
if __name__=="__main__": main()
