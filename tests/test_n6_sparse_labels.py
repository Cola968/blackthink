"""Fresh/sparse exact equivalence and ABBA runtime for distinct hash sizes."""
import json,subprocess,sys,time
from pathlib import Path
exe,net,fixture=sys.argv[1:4]
count=int(sys.argv[4]) if len(sys.argv)>4 else 120
jobs=b"".join(row.split(b"\t")[0]+b"\t"+row.split(b"\t",2)[2] for row in Path(fixture).read_bytes().splitlines(keepends=True)[:count])
for h in (16,128):
    output=[]; times=[]
    for mode in ("fresh","fresh-sparse","fresh-sparse","fresh"):
        start=time.perf_counter()
        r=subprocess.run([exe,"label-batch",net,"40000",str(h),mode],input=jobs,capture_output=True,check=True,timeout=300)
        output.append(r.stdout);times.append(time.perf_counter()-start)
    assert all(v==output[0] for v in output)
    assert len(output[0].splitlines())==count
    print(json.dumps({"hash":h,"rows":count,"parity":count*3,"seconds":times,
                      "speedup":(times[0]+times[3])/(times[1]+times[2])}),flush=True)
