import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_stage_jobs import stages
source=Path(sys.argv[1])
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    m=stages(source,p/"a",5)
    n=stages(source,p/"b",5)
    assert m==n
    original=source.read_bytes().splitlines()
    result=[]
    for s in m["stages"]:
        lines=(p/"a"/s["path"]).read_bytes().splitlines()
        assert len(lines)==s["rows"]
        ids=[int(l.split(b"\t")[0]) for l in lines];assert ids==sorted(ids)
        result+=lines
    assert sorted(result)==sorted(original)
    print(f"{len(original)} rows preserved, all stage manifests deterministic")
