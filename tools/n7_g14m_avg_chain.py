#!/usr/bin/env python3
"""Checkpoint-averaging screening on the N7-A seed-2 run (ONE training trajectory only): avg3 (epochs 18-20), avg5 (16-20), epoch-20 (last), best.pt.
Export each (cross-check vs engine), fixed-node 25k screening vs Gen13 c0 (control) AND vs the seed-2 best export. Multiplicity: 4 candidates -> report all, confirm only the best with an independent opening set.
Starts after n7a_s2_chain wrote 'done:' into chain-g14m.log. Lease: export 1 unit, cpu_fixed 5 units (<=8 with GPU training)."""
import json, subprocess, sys, time, hashlib
from pathlib import Path
import torch
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); RUN = R / 'h512-n7a-g14m'; PACK = R / 'pack-auto-14-train-p4'; ENGINE = str(N / 'build/n7.exe'); LOG = N / 'chain-avg-g14m.log'
CTL = R / 'champions' / 'h512-a14c0.bnn'; OPEN = str(W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
def L(m): LOG.open('a').write(time.strftime('%F %T ') + m + '\n')
def run(cmd, log):
    with open(log, 'a') as f: return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W)).returncode
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
while not (RUN / 'epoch-20.pt').exists() or not CTL.exists(): time.sleep(60)   # mirror training finished and the Gen14 c0 control net exported
L('g14m chain done; averaging')
eps = {e: torch.load(RUN / f'epoch-{e:02d}.pt', map_location='cpu', weights_only=True) for e in range(16, 21)}
def avg(es, name):
    sd = {k: sum(eps[e]['model'][k].float() for e in es) / len(es) for k in eps[es[0]]['model']}
    for k in sd: sd[k] = sd[k].to(eps[es[0]]['model'][k].dtype)
    torch.save({'model': sd, 'step': eps[es[-1]]['step'], 'val_loss': float('nan'), 'config': eps[es[-1]]['config'], 'averaged_epochs': es}, RUN / name)
avg([18, 19, 20], 'avg3.pt'); avg([16, 17, 18, 19, 20], 'avg5.pt'); L('val_loss per epoch: ' + json.dumps({e: round(eps[e]['val_loss'], 6) for e in eps}))
cands = {'avg3': 'avg3.pt', 'avg5': 'avg5.pt', 'last20': 'epoch-20.pt', 'best': 'best.pt'}
import datetime
def night_wait():
    # owner rule: no further night exception - CPU work (export/screening) pauses 22:40-09:20 and resumes automatically
    while True:
        n = datetime.datetime.now(); m = n.hour * 60 + n.minute
        if not (m >= 22 * 60 + 40 or m < 9 * 60 + 20): return
        time.sleep(300)
for name, ck in cands.items():
    night_wait()
    out = N / f'h512-n7a-g14m-{name}.bnn'; rep = N / f'export-g14m-{name}.json'
    if not out.exists():
        with Lease(R, 'export', units=1, owner='n7_avg_chain', note=f'export {name}', max_hold=3600, timeout=3600):
            rc = run([PY, '-u', str(W / 'bt-nr/tools/nnue_export.py'), '--run', str(RUN), '--pack', str(PACK), '--checkpoint', ck, '--out', str(out), '--report', str(rep), '--engine', ENGINE, '--fast-validation'], N / 'export-avg.log')
        if rc != 0 or not out.exists(): L(f'FAIL export {name} rc {rc}'); continue
    d = json.loads(rep.read_text()); L(f'{name} sha {sha(out)[:16]} xcheck {d.get("engine_cross_check")} fid {d.get("fidelity_export_grid", {}).get("max_abs_cp")}')
    if d.get('engine_cross_check', {}).get('mismatches', 1) != 0: L(f'SKIP test {name}: cross-check mismatch'); continue
    night_wait()
    cmd = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', ENGINE, '--baseline', ENGINE, '--concurrency', '5', '--max-pairs', '300', '--no-sprt-stop', '--nodes', '25000', '--openings', OPEN,
           '--pgn', str(N / f'screen-g14m-{name}.pgn'), '--state', str(N / f'screen-g14m-{name}.state.jsonl'), '--cand-opt', f'EvalFile={out}', '--base-opt', f'EvalFile={CTL}']
    with Lease(R, 'cpu_fixed', units=5, owner='n7_avg_chain', note=f'screen {name}', max_hold=3 * 3600, timeout=6 * 3600):
        run(cmd, N / f'screen-g14m-{name}.log')
    L(f'{name}: ' + ' | '.join([l for l in (N / f'screen-g14m-{name}.log').read_text().splitlines() if l.startswith('final')][-1:]))
L('done')
