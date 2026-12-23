#!/usr/bin/env python3
"""CPU-only tests of n7_gpu_guard (no GPU load): triggers, latch, lease refusal, exclusivity, guard death, stopped trainer."""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_gpu_guard as g, n6_leases as nl
bad = 0
def check(name, ok):
    global bad; bad += not ok; print(('PASS ' if ok else 'FAIL ') + name, flush=True)
def root():
    d = Path(tempfile.mkdtemp(prefix='guard-')); (d / 'auto').mkdir(); g.cfg(d).write_text('{}'); return d
ok = dict(temp=60, fan=33, watt=55, limit=100, sm=900)
NIGHT = g.profile(root())   # a root without GPU_PROFILE.json: the night values
DAY = dict(g.DAY, name='day')
check('day profile: 80 C and 2700 MHz run, 82 C, 120 W and no reading pause', g.trigger(dict(ok, temp=80, sm=2700, fan=60), 0, prof=DAY) is None and all(g.trigger(x, 0, prof=DAY) for x in (dict(ok, temp=82), dict(ok, limit=120), None)))
check('normal reading passes', g.trigger(ok, 0, prof=NIGHT) is None)
check('no reading pauses', g.trigger(None, 0, prof=NIGHT) is not None)
check('70 C pauses', g.trigger(dict(ok, temp=70), 0, prof=NIGHT) is not None and g.trigger(dict(ok, temp=69), 0, prof=NIGHT) is None)
check('fan run of 5 samples pauses, 4 do not', g.trigger(dict(ok, fan=39), 5, prof=NIGHT) is not None and g.trigger(dict(ok, fan=39), 4, prof=NIGHT) is None)
check('clock 915 and limit 200 pause', all(g.trigger(dict(ok, **k), 0, prof=NIGHT) for k in (dict(sm=915), dict(limit=200))))
sleeper = [sys.executable, '-c', 'import time; time.sleep(60)']
for name, seq in (('fan above 38 % over 10 s', [dict(ok, fan=39)] * 20), ('monitor failure', [ok, None]), ('70 C', [ok, dict(ok, temp=70)])):
    d = root(); it = iter(seq); t = time.time()
    reason, rc, _ = g.watch(sleeper, d, out=subprocess.DEVNULL, sampler=lambda: next(it, seq[-1]), period=0.05)
    check(f'trainer ended and latched on {name}: {reason}', bool(reason) and rc == g.PAUSED_RC and g.latch_file(d).exists() and time.time() - t < 20)
    check('  gate refuses while latched', not g.gate(d, env={'BT_GPU_GUARD': '1'})[0])
    g.latch_file(d).unlink(); check('  gate opens after the owner removed the latch', g.gate(d, env={'BT_GPU_GUARD': '1'})[0])
d = root()
check('unguarded training gets no lease', nl.acquire(str(d), 'gpu_train', timeout=2, owner='unguarded') is None)
a = dict(kind='gpu_train', units=2); 
check('gpu training excludes every other kind', all(nl._conflict(a, dict(kind=k, units=1, owner='match-x'), 16, nl._policy(d / 'leases')) for k in ('selfplay', 'cpu_fixed', 'cpu_tc', 'export')))
d = root(); p = subprocess.run([sys.executable, '-c', 'import os; print(os.getpid())'], capture_output=True, text=True)
g.marker(d).write_text(json.dumps({'pid': int(p.stdout)}))
check('a vanished monitor counts as safety pause', not g.gate(d, env={'BT_GPU_GUARD': '1'})[0] and g.latch_file(d).exists())
# guard process killed while training: the trainer must die with it
d = root(); pidf = d / 'child.pid'
child = "import os,sys,time; open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(60)"
drv = (f"import sys; sys.path.insert(0, r'{Path(__file__).parent}'); import n7_gpu_guard as g, subprocess; "
       f"g.watch([sys.executable, '-c', {child!r}, r'{pidf}'], r'{d}', out=subprocess.DEVNULL, sampler=lambda: {ok!r})")
m = subprocess.Popen([sys.executable, '-c', drv]); t = time.time()
while not (pidf.exists() and pidf.read_text()) and time.time() - t < 20: time.sleep(0.2)
cpid = int(pidf.read_text()); m.kill(); m.wait(); time.sleep(1)
check('killing the guard ends the trainer', not nl.pid_alive(cpid))
print('FAILED' if bad else 'ALL PASSED')
