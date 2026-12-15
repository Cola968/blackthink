#!/usr/bin/env python3
"""Labeling throughput benchmark: same fixed positions labeled with different worker counts (progressive rule, T=60).
Writes timing only (no label file, nothing enters any pack). Needs exclusive CPU.
usage: n6_label_bench.py selection start count workers_list out.json   e.g. ... 990000 1536 8,12,14,16 bench.json"""
import sys,json,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from n6_human_pack import load_selection,ENGINE_SHA,sha
from n6_wdl_pilot import TEACHER_SHA
from n6_scale_label import block_labels
W=Path(r"C:/Users/astad/Documents/Codex/2026-12-06/du-bist-f-r-unabh-ngige/work")
R=W/"blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13"
eng,net=R/"blackthink-n51.exe",R/"C_R2-calibrated.bnn"
assert sha(eng)==ENGINE_SHA and sha(net)==TEACHER_SHA
sel,start,count,wl,out=Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),[int(x) for x in sys.argv[4].split(",")],sys.argv[5]
m,rows,games=load_selection(sel);sub=rows[start:start+count];blocks=[sub[i:i+64] for i in range(0,len(sub),64)]
res=[]
for nw in wl:
    t=time.time()
    with ThreadPoolExecutor(nw) as p:n=sum(len(x) for x in p.map(lambda b:block_labels(str(eng),str(net),b,games,60),blocks))
    dt=time.time()-t;res.append({"workers":nw,"rows":n,"seconds":round(dt,1),"rows_per_s":round(n/dt,1)});print(res[-1],flush=True)
Path(out).write_text(json.dumps({"start":start,"count":count,"results":res},indent=1))
