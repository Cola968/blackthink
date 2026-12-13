"""Fresh cache integration with duplicate FENs and verified receipts."""
import sys,tempfile,time,subprocess
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from n6_exact_label_cache import pinned,connect,import_blocks,output_jobs
from n6_label_blocks import campaign
exe,net,fixture=[Path(p).resolve() for p in sys.argv[1:4]]
fens=[x.split(b"\t",1)[1] for x in fixture.read_bytes().splitlines()[:24]]
with tempfile.TemporaryDirectory() as d:
    p=Path(d);source=p/"input.tsv";source.write_bytes(b"".join(str(i).encode()+b"\t"+fen+b"\n" for i,fen in enumerate(fens*4)))
    a=SimpleNamespace(input=source,out=p/"missing.tsv",engine=exe,net=net,nodes=40000,hash=16,policy="fresh",
                      cache=p/"cache.sqlite",workers=1,native_workers=4,block=12,timeout=60,max_blocks=0,campaign=p/"labels")
    cfg=pinned(a);database=connect(a,cfg)
    ref=subprocess.run([exe,"label-parallel",net,"40000","16","fresh","4"],input=source.read_bytes(),capture_output=True,check=True)
    t=time.perf_counter()
    r=output_jobs(a,database,cfg,False)
    assert r["new_searches"]==24 and r["duplicate_missing"]==72
    a.input=a.out;a.out=a.campaign
    campaign(a)
    r=import_blocks(a,database,cfg);assert r["imported"]==24
    a.input=source;a.out=p/"materialized.tsv"
    r=output_jobs(a,database,cfg,True)
    assert r["cache_hits"]==96 and a.out.read_bytes()==ref.stdout
    print("96 full output rows exact, 24 actual searches, 72 eliminated,",round(time.perf_counter()-t,3),"seconds")
    a.out=p/"next.tsv";r=output_jobs(a,database,cfg,False)
    assert r["new_searches"]==0 and r["cache_hits"]==96
    try:
        connect(a,dict(cfg,nodes=8000));raise AssertionError("config mismatch accepted")
    except ValueError:pass
    a.input=p/"missing.tsv";receipt=a.campaign/"block-000000000.json";old=receipt.read_bytes()
    receipt.write_text("{}")
    try:
        import_blocks(a,database,cfg);raise AssertionError("bad receipt accepted")
    except ValueError:pass
    receipt.write_bytes(old)
    database.close()
    print("zero-work repeat, teacher mismatch and corrupt receipt refusal passed")
