"""Integration: ordinary labels == shadow full labels; actual early == recorded probe."""
import json
from pathlib import Path
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_adaptive_labels import metrics,passed,parse,decode_input

def main():
    old,exe,net,fixture=[str(Path(s).resolve()) for s in sys.argv[1:5]]
    count=int(sys.argv[5]) if len(sys.argv)>5 else 300
    profile=sys.argv[6] if len(sys.argv)>6 else "strict"
    jobs=b"".join(Path(fixture).read_bytes().splitlines(keepends=True)[:count])
    expected=list(decode_input(jobs))
    normal="".join(f"{i}\t{f}\n" for i,t,f in expected).encode()
    def call(engine,command,mode,raw):
        t=time.perf_counter()
        r=subprocess.run([engine,command,net,"40000","16",mode]+([profile] if command=="label-adaptive" else []),input=raw,check=True,capture_output=True,timeout=300)
        return r.stdout,time.perf_counter()-t
    base,_=call(old,"label-batch","fresh",normal)
    shadow,full_time=call(exe,"label-adaptive","shadow",jobs)
    assert base.splitlines()==[b"\t".join(x.split(b"\t")[:5]) for x in shadow.splitlines()], "shadow changed full search"
    full=parse(shadow,expected,"shadow",profile)
    actual,early_time=call(exe,"label-adaptive","early",jobs)
    fast=parse(actual,expected,"early",profile)
    for a,b in zip(full,fast):
        if a[5] is not None:
            assert b[:4]==(a[5],a[6],a[7],a[8]),(a,b)
        else:
            assert a==b,(a,b)
    m=metrics(full)
    print(json.dumps({"parity":len(full),"metrics":m,"gate":passed(m),
                      "shadow_seconds":full_time,"early_seconds":early_time,
                      "actual_speedup":full_time/early_time},indent=2))
    assert not passed(metrics([]))
    assert not passed(dict(m,early=0))
if __name__=="__main__":main()
