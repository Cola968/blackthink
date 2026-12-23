#!/usr/bin/env python3
"""Tests of the RAM rules: gate of the lease manager, waiting, stopping and resuming a job."""
import os, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_ram as m
import n6_leases as nl

bad = []


def check(name, ok):
    print('PASS' if ok else 'FAIL', name)
    if not ok: bad.append(name)


seq = [4.0, 5.9, 6.5]
check('waits until reserve is free', m.wait_for(0, log=lambda s: None, free=lambda: seq.pop(0) if len(seq) > 1 else seq[0], sleep=lambda s: None) and len(seq) == 1)
check('gives up after the timeout', m.wait_for(2.0, log=lambda s: None, free=lambda: 7.0, sleep=lambda s: None, timeout=60) is False)
root = tempfile.mkdtemp(prefix='ram-')
real = m.free_gb
m.free_gb = lambda: 4.0
check('no compute lease below 6 GB', nl.acquire(root, 'cpu_fixed', units=2, timeout=1) is None)
m.free_gb = lambda: 20.0
lk = nl.acquire(root, 'cpu_fixed', units=2, timeout=5)
check('lease with enough memory', lk is not None)
nl.release(root, 'cpu_fixed', os.getpid())
m.free_gb = real

mark = Path(root) / 'runs.txt'
job = [sys.executable, '-c', f"import time; open(r'{mark}','a').write('x'); time.sleep(3)"]
state = dict(n=0)


def scripted_free():   # enough at start, critical once while the first run is active, then enough again
    state['n'] += 1
    return 1.0 if state['n'] in (3, 4) else 20.0


rc = m.run(job, 0.5, log=lambda s: None, free=scripted_free, poll=1.0)
check('stopped on critical memory and resumed', rc == 0 and mark.read_text() == 'xx')
print('ALL PASSED' if not bad else f'FAILED {bad}')
