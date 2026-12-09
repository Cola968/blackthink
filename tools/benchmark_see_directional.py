import os, subprocess, re, statistics, random, json, sys
from pathlib import Path
assert len(sys.argv)==5, "usage: benchmark_see.py BASE CANDIDATE NET DEPTH"
base,candidate,net,depth=sys.argv[1:]
if hasattr(os,"sched_setaffinity"): os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
rng=random.Random(741); rows=[]; reference=None
for i in range(6):
    order=[("base",base),("candidate",candidate)];rng.shuffle(order)
    for name,exe in order:
        s=subprocess.check_output([exe,"bench",depth,net],text=True)
        identity=s.split("Time (ms):")[0]
        if reference is None: reference=identity
        if reference!=identity: raise RuntimeError("Search result changed: "+name)
        nps=int(re.search(r"NPS:\s*(\d+)",s)[1])
        rows.append({"repeat":i,"variant":name,"nps":nps,"nodes":int(re.search(r"Nodes searched:\s*(\d+)",s)[1])})
    print(i+1,flush=True)
summary={v:statistics.median(r["nps"] for r in rows if r["variant"]==v) for v in ("base","candidate")}
report={"depth":int(depth),"exact_result_parity":True,"median_nps":summary,"gain_pct":100*(summary["candidate"]/summary["base"]-1),"rows":rows}
print(json.dumps(report,indent=2))
Path(f"see-directional-d{depth}.json").write_text(json.dumps(report,indent=2)+"\n")
