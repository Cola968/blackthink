"""Exercise scarce-category selection and final mix using real native smoke packs."""
import json,sys,tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_fresh_target import select,balanced_quota,classify,CATEGORIES
from n6_mix_packs import build,ROW,BIT
b=Path(sys.argv[1]);rng=np.random.default_rng(16)
for _ in range(1000):
    avail=rng.integers(0,200,size=5);avail[0]=0
    if not avail.sum():continue
    n=int(rng.integers(1,avail.sum()+1));desired,actual=balanced_quota(n,avail)
    assert desired.sum()==actual.sum()==n and np.all(actual<=avail)
    assert np.all(actual>=np.minimum(desired,avail))
assert list(balanced_quota(100,[0,100,100,100,100])[1])==[0,40,35,15,10]
with tempfile.TemporaryDirectory() as d:
    d=Path(d);source=b/'target-smoke-independent-pack';cfg=b/'target-smoke-independent/campaign.json';broad_cfg=b/'smoke-v2/campaign.json';ex=b/'exclusions.hex'
    for balance in (False,True):
        path=d/('balanced' if balance else 'weighted')
        rep=select(source,cfg,broad_cfg,ex,path,100,5,verified_target_engine_sha=json.loads(cfg.read_text())["engine_sha256"],balance_categories=balance)
        print(rep['category_policy'],rep['selection']['train'])
        for e in rep['files']:
            raw=np.fromfile(path/e['file'],dtype='u1').reshape(-1,32)
            observed=dict(zip(CATEGORIES,np.bincount(classify(raw),minlength=len(CATEGORIES)).tolist()))
            assert observed==rep['selection'][e['split']]['selected']
    assert rep['selection']['train']['selected']['quiet_defence_proxy']==rep['selection']['train']['available']['quiet_defence_proxy']
    # Old broad driver matched the new driver's spike-predict prefix bytewise.
    broad=b/'smoke-v2-pack'
    mixed=d/'mixed'; m=build(broad,d/'balanced',broad_cfg,ex,mixed,100,same_teacher_confirmed=True,exclusive_cpu_confirmed=True)
    raw=np.concatenate([np.fromfile(mixed/e['file'],dtype=ROW) for e in m['files'] if e['split']=='train'])
    spec=raw[raw['game']>=BIT];assert len(spec)==15
    observed=dict(zip(CATEGORIES,np.bincount(classify(spec.view('u1').reshape(-1,32)),minlength=len(CATEGORIES)).tolist()))
    assert observed==m['target_train_categories']['selected']
    print('final mix',m['target_train_categories'])
print('PASS: bounded quota, actual category counts, final mix after dedup')
