"""Cross-check full output, scheduling, errors, and native block resume."""
import tempfile,sys
from pathlib import Path
from types import SimpleNamespace
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_label_tune import invoke
from n6_label_blocks import campaign,sha
exe,net,fixture=[Path(p).resolve() for p in sys.argv[1:4]]
count=int(sys.argv[4]) if len(sys.argv)>4 else 120
rows=fixture.read_bytes().splitlines(keepends=True)[:count]
checks=0
for policy in ("fresh","fresh-sparse"):
    ref=invoke(exe,net,policy,16,rows,1,40000)
    for n in (2,4,8,12,16):
        data=invoke(exe,net,policy,16,rows,n,40000)
        assert data==ref,(policy,n)
        checks+=len(rows)
    print(policy,"exact",len(rows)*5,flush=True)
for inp in (b"0\tinvalid\n",rows[0]+rows[0],b""):
    r=subprocess.run([exe,"label-parallel",net,"40000","16","fresh","4"],input=inp,capture_output=True)
    assert r.returncode!=0 and not r.stdout
with tempfile.TemporaryDirectory() as td:
    p=Path(td);job=p/"jobs.tsv";job.write_bytes(b"".join(rows[:24]))
    a=SimpleNamespace(input=job,out=p/"out",engine=exe,net=net,workers=1,native_workers=4,
                      block=8,nodes=40000,hash=16,timeout=60,policy="fresh",max_blocks=2)
    first=campaign(a);assert first["new_rows"]==16
    h=sha(a.out/"block-000000000.tsv")
    a.native_workers=8;a.max_blocks=0
    second=campaign(a);assert second["new_rows"]==8 and second["verified_rows"]==24
    assert sha(a.out/"block-000000000.tsv")==h
print(f"{checks} exact comparisons; invalid input rejection and native resume passed")
