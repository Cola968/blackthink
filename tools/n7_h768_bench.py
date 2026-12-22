#!/usr/bin/env python3
"""Short GPU benchmark of the fast pilot trainer (owner 2026-12-22): H768 and H512 separately, same arguments as the pilot; throughput, GPU,
VRAM, RAM/commit, temperature and loss. For H768 the losses are compared step by step with the stopped slow run (same data, same order)."""
import json, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; O = R / 'n7/h768'; B = O / 'bench'; B.mkdir(exist_ok=True)
sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
import n7_pipeline as pl, n7_power, n7_resources
NOWIN, BELOW = 0x08000000, 0x4000; MEASURE_S = 150
def L(m): print(m, flush=True); open(B / 'bench.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def steps(p):
    try: return [json.loads(l) for l in p.read_text().splitlines() if '"train_loss"' in l]
    except FileNotFoundError: return []
def bench(h):
    out = B / f'h{h}-{time.strftime("%H%M%S")}'
    cmd = [str(W / 'pytorch-v05-cu132/Scripts/python.exe'), '-u', str(W / 'bt-windowA2/tools/nnue_train_fast.py'), '--pack', str(R / 'pack-auto-16-train-p4'), '--out', str(out), '--hidden', str(h), '--arch', '3',
           '--bucket-scheme', '1', '--qat', '--epochs', '20', '--batch', '16384', '--lr', '0.0002', '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu',
           '--init-checkpoint', str(R / 'h512-n7a-g14m/avg3.pt')] + (['--widen-init'] if h > 512 else [])
    ok, msg = n7_power.check(); L(f'H{h}: {msg}')
    if not ok: raise SystemExit('power limit wrong')
    p = subprocess.Popen(cmd, stdout=open(B / f'h{h}.log', 'a'), stderr=subprocess.STDOUT, cwd=str(W), creationflags=BELOW | NOWIN)
    q = ['nvidia-smi', '--query-gpu=utilization.gpu,memory.used,temperature.gpu,power.draw,fan.speed', '--format=csv,noheader,nounits']
    started = None; rows = []; mem = []; t0 = time.time(); bad = None
    while p.poll() is None:
        v = [float(x) for x in subprocess.run(q, capture_output=True, text=True, creationflags=NOWIN, timeout=10).stdout.split(',')]
        if not 1 <= v[2] <= 120 or v[2] >= 83: bad = f'GPU {v[2]} C'; break
        if started is None and steps(out / 'metrics.jsonl'): started = time.time()
        if started:
            rows.append(v); s = n7_resources.sample().split(','); mem.append((float(s[1]), float(s[2])))
            if time.time() - started > MEASURE_S: break
        if time.time() - t0 > 420: bad = 'no progress'; break
        time.sleep(2)
    rc = p.poll()
    for x in reversed(pl.tree(p.pid)): subprocess.run(['taskkill', '/F', '/PID', str(x)], capture_output=True, creationflags=NOWIN)
    m = steps(out / 'metrics.jsonl')
    if bad or len(m) < 3: L(f'H{h} FAILED: {bad or f"trainer ended rc={rc}"}'); raise SystemExit(1)
    a, b = m[0], m[-1]; rate = (b['step'] - a['step']) / (b['elapsed_s'] - a['elapsed_s']); c = lambda i: sum(r[i] for r in rows) / len(rows)
    res = dict(h=h, steps=b['step'], steps_per_s=round(rate, 2), positions_per_s=int(rate * 16384), startup_s=round(started - t0), gpu_util=round(c(0)), vram_mib=int(max(r[1] for r in rows)), temp_mean=round(c(2), 1),
               temp_max=max(r[2] for r in rows), power_w=round(c(3)), fan=round(c(4)), ram_free_min_gb=min(x for x, _ in mem), commit_used_max_gb=max(y for _, y in mem),
               loss_first=a['train_loss'], loss_last=b['train_loss'], eta_20_epochs_min=round(62560 / rate / 60))
    if h == 768:
        old = {x['step']: x['train_loss'] for x in steps(O / 'h768-slow-stopped/metrics.jsonl')}
        common = [x for x in m if x['step'] in old]; d = [abs(x['train_loss'] - old[x['step']]) / old[x['step']] for x in common]
        res.update(compared_steps=len(common), max_rel_loss_diff=max(d) if d else None, identical_losses=sum(v == 0 for v in d))
    L(json.dumps(res)); (B / f'h{h}.json').write_text(json.dumps(res, indent=1)); return res
with Lease(R, 'gpu_train', owner='claude-h768-bench', note='fast trainer benchmark', max_hold=1200, timeout=600):
    for h in (768, 512): bench(h); time.sleep(20)
L('done')
