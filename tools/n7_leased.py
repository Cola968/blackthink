#!/usr/bin/env python3
"""usage: n7_leased.py KIND UNITS OWNER -- cmd args...   Runs cmd while holding the resource lease (autopilot jobs)."""
import subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from n6_leases import Lease
import ctypes; ctypes.windll.kernel32.SetErrorMode(0x8003)   # no error dialogs (nobody there to click them); inherited by all child processes
R = r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run'
kind, units, owner = sys.argv[1], int(sys.argv[2]), sys.argv[3]; cmd = sys.argv[sys.argv.index('--') + 1:]
with Lease(R, kind, units=units, owner=owner, note='autopilot job', max_hold=12 * 3600, timeout=24 * 3600):
    if kind == 'gpu_train':   # owner 2026-12-22: verify the actual power limit before every GPU training
        import n7_power
        ok, msg = n7_power.check(); print(msg, flush=True)
        if not ok: sys.exit(3)
    sys.exit(subprocess.call(cmd, stdout=sys.stdout, stderr=sys.stderr, creationflags=0x4000 | 0x08000000))
