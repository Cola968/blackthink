"""Run from a QA environment with python-chess and previously built native smoke roots."""
import json,sys,tempfile
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_finish_pilot import finish,next_raw,sha
b,engine,net=map(lambda s:Path(s).resolve(),sys.argv[1:4])
assert next_raw(100,{'train':100,'validation':10},{'train':100,'validation':10},200) is None
assert next_raw(100,{'train':50,'validation':10},{'train':100,'validation':10},200)==200
try:next_raw(200,{'train':50},{'train':100},200);raise AssertionError('cap ignored')
except ValueError:pass
with tempfile.TemporaryDirectory() as d:
    a=SimpleNamespace(broad_root=b/'smoke-v2',broad_pack=b/'smoke-v2-pack',target_root=b/'target-smoke-independent',out=Path(d),
        engine=engine,net=net,exclude_keys=b/'exclusions.hex',expected_engine_sha=sha(engine),expected_net_sha=sha(net),
        total=100,percent=15,workers=4,seed=991,initial_raw=100,raw_cap=1000,
        exclusive_cpu_confirmed=True,owner_approved_datagen=True,native_build_confirmed=True)
    r=finish(a);assert r['status']=='data-ready' and not r['cpu_release_confirmed'] and not r['release_approved']
    assert r['train_source_rows']=={'broad':85,'targeted':15}
    assert r==finish(a)
    a.expected_net_sha='0'*64
    try:finish(a);raise AssertionError('incorrect net accepted')
    except ValueError:pass
print('PASS: replay, exact mixed pack, idempotent resume, cap and teacher pin, no acceptance-ready marker')
