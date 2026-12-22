#!/usr/bin/env python3
"""usage: n7_leased.py KIND UNITS OWNER -- cmd args...   Runs cmd while holding the resource lease (autopilot jobs)."""
import shutil, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from n6_leases import Lease
import ctypes; ctypes.windll.kernel32.SetErrorMode(0x8003)   # no error dialogs (nobody there to click them); inherited by all child processes
R = r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run'
kind, units, owner = sys.argv[1], int(sys.argv[2]), sys.argv[3]; cmd = sys.argv[sys.argv.index('--') + 1:]
def waiting(me, blockers, waited):   # keeps the job log alive, so that the supervisor does not mistake waiting for a stall
    print(f'waiting {waited / 60:.0f} min for {kind}: ' + ', '.join(str(b.get('owner')) for b in blockers)[:200], flush=True)
def out_dir():
    return Path(cmd[cmd.index('--out') + 1]) if any('nnue_train' in c for c in cmd) and '--out' in cmd else None
def valid(ck):
    """loadable the way the trainer resumes it (checked in a separate process)"""
    test = "import sys,torch; s=torch.load(sys.argv[1], map_location='cpu', weights_only=True); s['model']; s['optimizer']; int(s['step'])"
    return subprocess.run([cmd[0], '-c', test, str(ck)], capture_output=True, creationflags=0x08000000).returncode == 0
def checkpoint_ok():
    """a damaged checkpoint: fall back to the newest valid resume point (previous save, then the periodic backup); only if there is none
    does the training start from its initial weights. Damaged files are renamed and kept."""
    d = out_dir()
    if d is None: return
    for name in ('checkpoint.pt', 'checkpoint.prev.pt', 'checkpoint.backup.pt'):
        ck = d / name
        if not ck.exists(): continue
        if valid(ck):
            if name != 'checkpoint.pt': shutil.copyfile(ck, d / 'checkpoint.pt'); print(f'resuming from the last valid intermediate state: {name}', flush=True)
            return
        ck.rename(ck.with_name(f'{ck.stem}.corrupt-{time.time_ns()}.pt')); print(f'damaged {name} moved aside', flush=True)
    if d.exists() and list(d.glob('*.corrupt-*.pt')): print('no valid intermediate state: training starts from its initial weights', flush=True)
def backups(stop, every=600):
    """a validated copy every 10 min, also for trainer copies that do not keep a previous save"""
    d = out_dir()
    while d is not None and not stop.wait(every):
        try:
            if (d / 'checkpoint.pt').exists():
                shutil.copyfile(d / 'checkpoint.pt', d / 'checkpoint.backup.tmp')
                if valid(d / 'checkpoint.backup.tmp'): (d / 'checkpoint.backup.tmp').replace(d / 'checkpoint.backup.pt')
        except OSError: pass
import os, n7_gpu_guard
guarded = kind == 'gpu_train' and n7_gpu_guard.required(R)
if guarded: os.environ['BT_GPU_GUARD'] = '1'
with Lease(R, kind, units=units, owner=owner, note='autopilot job', max_hold=12 * 3600, timeout=24 * 3600, on_wait=waiting, wait_every=300.0):
    checkpoint_ok()
    stop = threading.Event(); threading.Thread(target=backups, args=(stop,), daemon=True).start()
    if kind == 'gpu_train':   # owner 2026-12-22: verify the actual power limit before every GPU training
        import n7_power
        ok, msg = n7_power.check(); print(msg, flush=True)
        if not ok: sys.exit(3)
    if guarded: sys.exit(n7_gpu_guard.supervise(cmd, R))
    sys.exit(subprocess.call(cmd, stdout=sys.stdout, stderr=sys.stderr, creationflags=0x4000 | 0x08000000))
