"""Native target40 smoke audit; run after generating the three profile roots."""
import json,shutil,sys,tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from n6_scale100 import scan,check_block
from n6_fresh_target import classify
b=Path(sys.argv[1])
for profile in ('warm40','target40','spike-predict'):
    root=b/f'target-smoke-{profile}'
    cfg=json.loads((root/'campaign.json').read_text())
    found=scan(root,cfg); assert found
    if profile=='target40':
        with tempfile.TemporaryDirectory() as d:
            chunk=Path(d)/'chunk';shutil.copytree(root/'chunk-000000000',chunk)
            log=chunk/'worker.log';rows=[json.loads(l) for l in log.read_text().splitlines()]
            rows[0]['target_deep_rows']+=1
            log.write_text('\n'.join(map(json.dumps,rows))+'\n')
            try:check_block(chunk,0,cfg,False);raise AssertionError('bad deep count accepted')
            except ValueError as e:assert 'deep-search accounting' in str(e)
    elif profile=='spike-predict':
        for d in root.glob('chunk-*'):
            for name in ('block-0/train.btd','block-0/validation.btd','worker.log'):
                assert (d/name).read_bytes()==(b/'smoke-v2'/d.name/name).read_bytes()
print('target40 accounting / corrupt marker rejection / unchanged broad-mode parity passed')
