#!/usr/bin/env python3
"""Real process lifecycle, partial recovery, immutable teacher configuration."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

engine=Path(sys.argv[1]).resolve(); script=Path(__file__).resolve().parents[1]/'tools'/'n6_native_supervisor.py'
with tempfile.TemporaryDirectory() as td:
    root=Path(td)/'campaign'
    args=[sys.executable,str(script),'--engine',str(engine),'--out',str(root),'--smoke-classical','--workers','2','--games','12',
        '--nodes','150','--fast-nodes','150','--random-plies','8','--block-games','2','--param','ThreatOrdering=1']
    def run(extra=(),ok=True):
        r=subprocess.run(args+list(extra),capture_output=True,text=True,timeout=60)
        assert (r.returncode==0)==ok,(r.returncode,r.stdout,r.stderr)
        return r
    r=run(); complete=json.loads(r.stdout.splitlines()[-1]); assert complete['games']==12
    assert complete['records']>0
    worker=root/'worker-00'; last=worker/'block-2'; want={f.name:f.read_bytes() for f in last.iterdir()}
    # Model interruption before publication. Keep the abandoned partial immutable.
    partial=worker/'block-2.partial';last.rename(partial)
    r=run(); assert json.loads(r.stdout.splitlines()[0])['preflight_committed_games']==10
    got=worker/'block-3'; assert {f.name:f.read_bytes() for f in got.iterdir()}==want
    assert {f.name:f.read_bytes() for f in partial.iterdir()}==want
    assert json.loads(r.stdout.splitlines()[-1])==complete
    r=run(); assert json.loads(r.stdout.splitlines()[0])['preflight_committed_games']==12
    run(['--seed','8'],ok=False)
    (root/'owner.lock').mkdir();run(ok=False);(root/'owner.lock').rmdir()
    corrupt=got/'train.btd'; corrupt.write_bytes(corrupt.read_bytes()+b'x'); run(ok=False)
    assert not (root/'owner.lock').exists()
print('native supervisor: 2 workers, exact resume, partial isolation, lock, config and corruption checks PASS')
