#!/usr/bin/env python3
"""Run a command under a cpu lease. usage: n6_lease_run.py --kind cpu_fixed --units 2 --owner NAME --max-hold-min 90 -- cmd args..."""
import argparse, subprocess, sys
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease
ap = argparse.ArgumentParser(); ap.add_argument('--kind', default='cpu_fixed'); ap.add_argument('--units', type=int, default=2); ap.add_argument('--owner', required=True); ap.add_argument('--max-hold-min', type=int, default=90); ap.add_argument('--note', default=''); ap.add_argument('cmd', nargs=argparse.REMAINDER)
a = ap.parse_args(); cmd = a.cmd[1:] if a.cmd and a.cmd[0] == '--' else a.cmd
print('CMD', cmd, flush=True)
with Lease(W / 'gen2-run', a.kind, units=a.units, owner=a.owner, note=a.note, max_hold=a.max_hold_min * 60, timeout=7200):
    sys.exit(subprocess.run(cmd).returncode)
