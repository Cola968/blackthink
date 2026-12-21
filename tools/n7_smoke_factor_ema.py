#!/usr/bin/env python3
"""Real small GPU smoke test (a few minutes) of the optional trainer features --virtual-features and --ema on the Gen14 pool (1 shard), BT-A3, H512, QAT, init = Mirror best.pt (function-preserving: virtual rows start at 0):
 1 train 2 epochs with --stop-after-steps 300 (checkpoint saved), 2 RESUME with the identical command to the end, 3 checks: metrics has val_loss_ema, ema-last.pt / epoch-02-ema.pt exist, vft is non-zero after training, EMA differs from the raw weights,
 4 fold checkpoint.pt (and ema-last.pt) with n7_fold_virtual.py, 5 export the folded checkpoint with nnue_export.py (QAT quantisation, --engine n7.exe bit-exact cross-check = the engine loads and evaluates the exported net), 6 report.
Not a training result: only a function test. Output n7/smoke/ ; lease gpu_train (waits behind exclusive tests)."""
import json, subprocess, sys, time
from pathlib import Path
import torch
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; S = N / 'smoke'; S.mkdir(exist_ok=True); sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); PACK = R / 'pack-auto-14-train-p4'; RUN = S / 'run'; ENGINE = str(N / 'build/n7.exe'); INIT = R / 'h512-n7a-g14m' / 'best.pt'
def L(m): open(S / 'smoke.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n'); print(m, flush=True)
def run(cmd, log):
    with open(log, 'a') as f: return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W)).returncode
base = [PY, '-u', str(W / 'bt-nr/tools/nnue_train.py'), '--pack', str(PACK), '--out', str(RUN), '--hidden', '512', '--arch', '3', '--bucket-scheme', '1', '--qat', '--epochs', '2', '--batch', '16384', '--lr', '0.0001', '--lr-final-ratio', '0.1',
        '--wdl-lambda', '0.0', '--save-best', '--seed', '6', '--save-every-epoch', '--device', 'cuda', '--owner-approved-gpu', '--stream-chunk-rows', '262144', '--train-shard-limit', '1',
        '--init-checkpoint', str(INIT), '--virtual-features', '--ema', '0.99', '--log-every', '20']
ok = True
with Lease(R, 'gpu_train', units=2, owner='claude-smoke', note='factorisation+EMA smoke test', max_hold=3600, timeout=24 * 3600):
    rc1 = run(base + ['--stop-after-steps', '300'], S / 'train1.log'); L(f'train part 1 (stop after 300 steps) rc {rc1}')
    rc2 = run(base, S / 'train2.log'); L(f'RESUME to the end rc {rc2}'); ok &= rc1 == 0 and rc2 == 0
txt = (S / 'train2.log').read_text(errors='replace'); L('resumed line: ' + ' | '.join(l for l in txt.splitlines() if 'resumed' in l)[:200]); ok &= 'resumed at step' in txt
m = [json.loads(l) for l in (RUN / 'metrics.jsonl').read_text().splitlines()]; ve = [r for r in m if 'val_loss_ema' in r]; vl = [r for r in m if 'val_loss' in r]
L(f'val_loss {[round(r["val_loss"], 6) for r in vl]} val_loss_ema {[round(r["val_loss_ema"], 6) for r in ve]}'); ok &= len(ve) == 2 and len(vl) == 2
for f in ('ema-last.pt', 'epoch-02-ema.pt', 'checkpoint.pt', 'epoch-02.pt'): L(f'{f} exists {(RUN / f).exists()}'); ok &= (RUN / f).exists()
ck = torch.load(RUN / 'checkpoint.pt', map_location='cpu', weights_only=True); ema = torch.load(RUN / 'ema-last.pt', map_location='cpu', weights_only=True)
vn = ck['model']['vft'].abs().max().item(); de = (ck['model']['ft.weight'] - ema['model']['ft.weight']).abs().max().item(); L(f'max|vft| {vn:.3e} (must be > 0), max|ft - ema ft| {de:.3e} (must be > 0), config keys virtual/ema: {ck["config"].get("virtual_features")}/{ck["config"].get("ema")}')
ok &= vn > 0 and de > 0 and 'ema' in ck
from n7_fold_virtual import fold
for src, dst in (('checkpoint.pt', 'folded.pt'), ('ema-last.pt', 'folded-ema.pt')):
    st = torch.load(RUN / src, map_location='cpu', weights_only=True); torch.save(fold(st), RUN / dst); L(f'folded {src} -> {dst}')
for ckn, out in (('folded.pt', 'smoke-last.bnn'), ('folded-ema.pt', 'smoke-ema.bnn')):
    with Lease(R, 'export', units=1, owner='claude-smoke', note=f'export {out}', max_hold=3600, timeout=6 * 3600):
        rc = run([PY, '-u', str(W / 'bt-nr/tools/nnue_export.py'), '--run', str(RUN), '--pack', str(PACK), '--checkpoint', ckn, '--out', str(S / out), '--report', str(S / f'export-{out}.json'), '--engine', ENGINE, '--fast-validation'], S / 'export.log')
    L(f'export {out} rc {rc}, exists {(S / out).exists()}'); ok &= rc == 0 and (S / out).exists()
    if (S / f'export-{out}.json').exists():
        rep = json.loads((S / f'export-{out}.json').read_text()); L('  report keys: ' + ', '.join(f'{k}={rep[k]}' for k in rep if any(t in k for t in ('engine', 'exact', 'mismatch', 'parity', 'val_score_mse')))[:400])
L('SMOKE ' + ('PASS' if ok else 'FAIL'))
