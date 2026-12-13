"""Integration with small fixed-node jobs. A prefix cannot masquerade as full completion."""
import json,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_label_blocks import campaign,sha
with tempfile.TemporaryDirectory() as d:
    p=Path(d); jobs=p/"jobs.tsv"
    rows=Path(sys.argv[3]).read_bytes().splitlines()[:16]
    jobs.write_bytes(b"".join(row.split(b"\t")[0]+b"\t"+row.split(b"\t",2)[2]+b"\n" for row in rows))
    a=SimpleNamespace(input=jobs,out=p/"out",engine=Path(sys.argv[1]).resolve(),
        net=Path(sys.argv[2]).resolve(),workers=2,block=4,nodes=4000,hash=16,timeout=60,policy="fresh-sparse",max_blocks=2)
    r=campaign(a);assert r["verified_rows"]==8 and r["new_rows"]==8
    assert not (a.out/"complete.json").exists()
    h=sha(a.out/"block-000000000.tsv")
    a.max_blocks=3;r=campaign(a);assert r["verified_rows"]==12 and r["new_rows"]==4
    a.max_blocks=0;r=campaign(a);assert r["verified_rows"]==16 and r["new_rows"]==4
    assert sha(a.out/"block-000000000.tsv")==h and (a.out/"complete.json").exists()
    print("prefix expansion 8 -> 12 -> 16, immutable first block PASS")
