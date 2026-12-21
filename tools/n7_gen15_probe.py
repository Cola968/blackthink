#!/usr/bin/env python3
"""Gen15 selfplay throughput probe (owner approved Gen15-B 2026-12-21): 5,000 nodes, 128 games per case, 6/8/10/12/16 workers, exclusive CPU window (cpu_tc lease, a few minutes), teacher Gen13 c0, production bt_selfplay.exe (A2).
Uses gen2-native/tools/n6_gen2_throughput.py (existing, QC-checked, trial packs discarded). Result: n7/gen15-probe/report.json + summary.txt (games/s, per-thread efficiency, GPU temperature before/after)."""
import hashlib, json, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); ENG = W / 'gen2-native/build/bt_selfplay.exe'; NET = R / 'champions/h512-a13c0.bnn'; OUT = N / 'gen15-probe'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def temp():
    r = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,power.draw', '--format=csv,noheader'], capture_output=True, text=True); return r.stdout.strip()
with Lease(R, 'cpu_tc', owner='claude-gen15-probe', note='Gen15 selfplay throughput probe 6/8/10/12/16 workers (exclusive, ~5 min)', max_hold=1800, timeout=24 * 3600):
    t0 = temp(); cases = []
    for w in (6, 8, 10, 12, 16): cases += ['--case', f'5000:{w}:1']
    env = {'PYTHONPATH': str(W / 'gen2-native/tools')}; import os; env = {**os.environ, **env}
    t = time.time()
    r = subprocess.run([PY, str(W / 'gen2-native/tools/n6_gen2_throughput.py'), '--engine', str(ENG), '--engine-sha256', sha(ENG), '--eval-file', str(NET), '--net-sha256', sha(NET), '--exclude-keys', str(R / 'exclude-keys.hex'),
                        '--out', str(OUT / time.strftime('run-%H%M%S')), '--games', '128', *cases, '--exclusive-cpu-confirmed', '--owner-approved-datagen'], capture_output=True, text=True, env=env, cwd=str(W / 'gen2-native'))
    OUT.mkdir(exist_ok=True); (OUT / 'summary.txt').write_text(f'rc {r.returncode} wall {time.time() - t:.0f}s gpu before {t0} after {temp()}\n{r.stdout[-3000:]}\n{r.stderr[-1500:]}\n')
