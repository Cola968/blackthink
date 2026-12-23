#!/usr/bin/env python3
"""Independent test set (owner 2026-12-22): NEW self-play games (own seed, never packed), every 7th ply (odd: an even step records one side to move only; fixed 2026-12-23); positions occurring anywhere in any
pack are excluded; 20,000 positions, deep reference by n7_label_quality's engine settings. Final hold-out: not for checkpoint selection or
tuning. usage: n7_testset_job.py generate | select"""
import json, subprocess, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from n6_leases import Lease
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; O = R / 'n7/testset'; O.mkdir(parents=True, exist_ok=True)
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); N = W / 'gen2-native'; SEED = 99173001
if sys.argv[1] == 'generate':
    workers = 4 if (R / 'auto/SILENT').exists() else 12
    with Lease(R, 'selfplay', units=workers, owner='claude-testset', note='independent test set games', max_hold=3 * 3600, timeout=24 * 3600):
        sys.exit(subprocess.call([PY, '-u', str(N / 'tools/n6_native_supervisor.py'), '--engine', str(N / 'build/bt_selfplay.exe'), '--eval-file', str(R / 'champions/h512-a16c0.bnn'), '--out', str(O / 'games'),
                                  '--workers', str(workers), '--games', '4000', '--nodes', '2500', '--fast-nodes', '2500', '--sample-every', '7', '--block-games', '500', '--seed', str(SEED)], creationflags=0x4000 | 0x08000000))
files = sorted((O / 'games').rglob('*.btd'))
if not files: raise SystemExit('no game records found')
with open(O / 'source.btd', 'wb') as f:
    for p in files: f.write(p.read_bytes())
sys.exit(subprocess.call([PY, str(Path(__file__).with_name('n7_data_audit.py')), '--testset', str(O / 'source.btd'), str(O), '20000']))
