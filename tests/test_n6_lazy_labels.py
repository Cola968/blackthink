"""Deterministic old/new fixed-node parity and alternating wall-time measurements.
Usage: python tests/test_n6_lazy_labels.py OLD NEW NET FENS [count] [nodes]
Run on an otherwise idle host. A time result is not an Elo result.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

def main():
    old, new, net, fens = [str(Path(p).resolve()) for p in sys.argv[1:5]]
    count = int(sys.argv[5]) if len(sys.argv)>5 else 100
    nodes = int(sys.argv[6]) if len(sys.argv)>6 else 40000
    positions = [f for f in Path(fens).read_text().splitlines() if f.strip()][:count]
    assert positions
    jobs = "".join(f"{i}\t{fen}\n" for i,fen in enumerate(positions))
    for policy in ("retain", "fresh"):
        outputs=[]; times=[]
        for exe in (old,new,new,old):
            start=time.perf_counter()
            r=subprocess.run([exe,"label-batch",net,str(nodes),"16",policy],
                             input=jobs,text=True,capture_output=True,check=True,timeout=600)
            times.append(time.perf_counter()-start)
            lines=r.stdout.splitlines()
            assert len(lines)==len(positions)
            assert all(int(s.split("\t")[0])==i for i,s in enumerate(lines))
            outputs.append(lines)
        assert all(o==outputs[0] for o in outputs), "score/depth/move/node mismatch"
        print(json.dumps({"policy":policy,"positions":len(positions),"nodes":nodes,
                          "verified_outputs":len(positions)*3,
                          "seconds_ABBA":times,"speed_ratio":(times[0]+times[3])/(times[1]+times[2])}),flush=True)
if __name__=="__main__":
    main()
