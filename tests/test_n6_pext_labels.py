"""Full fixed-node output equivalence and ABBA timing on the same fixtures."""
import sys,subprocess,time,json
from pathlib import Path
base,new,net,fixture=sys.argv[1:5]
count=int(sys.argv[5]) if len(sys.argv)>5 else 160
rows=Path(fixture).read_bytes().splitlines(keepends=True)[:count]
jobs=b"".join(rows)
for policy in ("fresh","retain"):
    times=[];outs=[]
    for e in (base,new,new,base):
        t=time.perf_counter()
        r=subprocess.run([e,"label-batch",net,"40000","16",policy],input=jobs,capture_output=True,check=True,timeout=300)
        times.append(time.perf_counter()-t);outs.append(r.stdout)
    assert all(o==outs[0] for o in outs)
    assert len(outs[0].splitlines())==len(rows)
    print(json.dumps({"policy":policy,"count":len(rows),"exact":len(rows)*3,"times":times,
                      "ratio":(times[0]+times[3])/(times[1]+times[2])}),flush=True)
