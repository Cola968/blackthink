#!/usr/bin/env python3
"""Owner order 2026-12-21 ~12:30: after Mirror M1 finishes, Lichess online for 90 minutes (strongest approved build = frozen Gen13 c0), no exclusive tests / GPU training in parallel, then the plan continues automatically.
Mechanism: a placeholder cpu_fixed lease (12 units, owner lichess-window90) whose queue ticket carries seq=1 (= first in strict FIFO, so every conflicting waiter - cpu_tc tests, gpu_train M2 - queues behind it, also processes with old lease code).
It is granted as soon as the running M1 gpu_train lease ends, is held for 90 minutes from the grant (heartbeat), then released; the queue continues in its normal order. The bot's own 2-unit lease fits next to it (12+2<=16)."""
import os, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import _dirs, _Mutex, _reap_locked, _can_grant, _write, release, heartbeat, cap_default, FAIR_S, HB_TTL
L = _dirs(R); cap = cap_default(); pid = os.getpid(); now = time.time()
me = dict(kind='cpu_fixed', pid=pid, owner='lichess-window90', units=12, start=now, hb=now, note='Lichess 90 min after Mirror M1 (placeholder: no exclusive tests / GPU training in parallel)', max_hold=2 * 3600, hb_ttl=HB_TTL, cap=cap, seq=1)
tp = L / 'queue' / f"{1:020d}.cpu_fixed.{pid}.json"; lp = L / f'cpu_fixed.{pid}.json'
with _Mutex(L): _reap_locked(L, now); _write(tp, me)
try:
    while True:
        with _Mutex(L):
            t = time.time(); _reap_locked(L, t)
            if _can_grant(L, me, t, cap, FAIR_S): me['start'] = me['hb'] = t; _write(lp, me); tp.unlink(); break
        time.sleep(0.5)
    end = time.time() + 90 * 60; (R / 'lichess' / 'window90.log').open('a').write(time.strftime('%F %T') + ' window granted, ends ' + time.strftime('%T', time.localtime(end)) + '\n')
    while time.time() < end: heartbeat(R, 'cpu_fixed'); time.sleep(20)
finally:
    if tp.exists(): tp.unlink()
    release(R, 'cpu_fixed'); (R / 'lichess' / 'window90.log').open('a').write(time.strftime('%F %T') + ' window released\n')
