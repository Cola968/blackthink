#!/usr/bin/env python3
"""usage: n7_leased.py KIND UNITS OWNER -- cmd args...   Runs cmd while holding the resource lease (autopilot jobs)."""
import subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from n6_leases import Lease
import ctypes; ctypes.windll.kernel32.SetErrorMode(0x8003)   # no error dialogs (nobody there to click them); inherited by all child processes
R = r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run'
kind, units, owner = sys.argv[1], int(sys.argv[2]), sys.argv[3]; cmd = sys.argv[sys.argv.index('--') + 1:]
def waiting(me, blockers, waited):   # keeps the job log alive, so that the supervisor does not mistake waiting for a stall
    print(f'waiting {waited / 60:.0f} min for {kind}: ' + ', '.join(str(b.get('owner')) for b in blockers)[:200], flush=True)
def checkpoint_ok():
    """a training that resumes from a damaged checkpoint would fail forever: move it aside (nothing is deleted)"""
    if not any('nnue_train.py' in c for c in cmd) or '--out' not in cmd: return
    ck = Path(cmd[cmd.index('--out') + 1]) / 'checkpoint.pt'
    if not ck.exists(): return
    test = "import sys,torch; torch.load(sys.argv[1], map_location='cpu', weights_only=False)['model']"
    if subprocess.run([cmd[0], '-c', test, str(ck)], capture_output=True, creationflags=0x08000000).returncode:
        ck.rename(ck.with_name(f'checkpoint.corrupt-{int(time.time())}.pt')); print('damaged checkpoint moved aside, training starts from its initial weights', flush=True)
with Lease(R, kind, units=units, owner=owner, note='autopilot job', max_hold=12 * 3600, timeout=24 * 3600, on_wait=waiting, wait_every=300.0):
    checkpoint_ok()
    if kind == 'gpu_train':   # owner 2026-12-22: verify the actual power limit before every GPU training
        import n7_power
        ok, msg = n7_power.check(); print(msg, flush=True)
        if not ok: sys.exit(3)
    sys.exit(subprocess.call(cmd, stdout=sys.stdout, stderr=sys.stderr, creationflags=0x4000 | 0x08000000))
