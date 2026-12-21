#!/usr/bin/env python3
"""Owner order 2026-12-21: guaranteed Lichess window 18:00-19:00 (earlier if the machine is free from 17:40).
Holds a placeholder cpu_fixed lease of 12 units (jump=True, owner lichess-window) from the first moment it is grantable after 17:40 until 19:00. 12+16 > cap => no NEW exclusive cpu_tc test can be granted (old and new lease code alike);
the bot's own 2-unit lease still fits (12+2 <= 16). A running exclusive test or fixed-node/selfplay job is never interrupted: the placeholder simply waits for its lease (an already running 12-unit job also blocks exclusive tests by itself).
Releases at 19:00 (or on exit)."""
import datetime, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
d = datetime.date.today(); at = lambda h, m: datetime.datetime.combine(d, datetime.time(h, m))
while datetime.datetime.now() < at(17, 40): time.sleep(30)
left = (at(19, 0) - datetime.datetime.now()).total_seconds()
if left > 0:
    with Lease(R, 'cpu_fixed', units=12, owner='lichess-window', note='reserved Lichess window (until 19:00); blocks new exclusive TC grants only', max_hold=left + 600, timeout=left, jump=True):
        while datetime.datetime.now() < at(19, 0): time.sleep(20)
