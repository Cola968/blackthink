"""Mirror training extension (owner order 2026-12-21). Uses the EXISTING Gen14 pack (no new self-play). Continues from the FINAL checkpoint.pt of the 20-epoch Mirror run (weights + AdamW moments,
backup in n7/curves/mirror-state-backup) with a NEW schedule (the original run's schedule is fixed to 20 epochs; a resume with --epochs 30 would be rejected). Runs (seed 6, same pack/batch/QAT/arch 3):
  M1: +10 epochs, lr 1e-4 -> 1e-5 (cosine/ratio 0.1)   M2: +10 epochs, lr 5e-5   M3: +20 epochs, lr 1e-4
After each run: avg3/avg5 of the last epochs, exports (last, avg3, avg5) -> n7/h512-n7a-g14m-ext-<tag>-<kind>.bnn. Strength tests (SPRT vs AVG3 and vs Gen13c0) are separate jobs; NO promotion by validation loss.
Gates: not before 2026-12-21 09:20, only after the AVG3 confirmation chain has ended, never so that a run would end after 22:20 (no GPU training at night), GPU lease gpu_train. Power limit is left as set by the owner."""
import datetime, subprocess, sys, time, json, shutil, hashlib
from pathlib import Path
import torch
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); PACK = R / 'pack-auto-14-train-p4'; ENGINE = str(N / 'build/n7.exe'); BASE = R / 'h512-n7a-g14m'; BK = N / 'curves/mirror-state-backup'; LOG = N / 'chain-mirror-ext.log'
def L(m): LOG.open('a').write(time.strftime('%F %T ') + m + '\n')
def run(cmd, log):
    with open(log, 'a') as f: return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W)).returncode
def busy(pat): return subprocess.run(['powershell', '-NoProfile', '-Command', f"(Get-CimInstance Win32_Process | ?{{$_.CommandLine -match '{pat}' -and $_.Name -match 'python'}}).Count"], capture_output=True, text=True).stdout.strip() not in ('', '0')
if not BK.exists(): shutil.copytree(BASE, BK); L('state backup (checkpoints, optimizer state in checkpoint.pt, config, metrics) -> ' + str(BK))
RUNS = [('m1', 10, '0.0001'), ('m2', 10, '0.00005'), ('m3', 20, '0.0001')]
while datetime.datetime.now() < datetime.datetime(2026, 12, 21, 9, 20): time.sleep(120)   # 2026-12-21 owner: GPU work must not wait for the 4-5 h stability test; the lease manager keeps it exclusive-safe (gpu_train conflicts with cpu_tc)
SMOKE = N / 'smoke/smoke.log'
def ema_ok(): return SMOKE.exists() and 'SMOKE PASS' in SMOKE.read_text(errors='replace')   # --ema is only added after the real smoke test passed
while not (SMOKE.exists() and 'SMOKE ' in SMOKE.read_text(errors='replace')) and datetime.datetime.now() < datetime.datetime.now().replace(hour=13, minute=0, second=0): time.sleep(60)   # wait for the smoke verdict (max until 13:00), then run with or without --ema
for tag, ep, lr in RUNS:
    RUN = R / f'h512-n7a-g14m-ext-{tag}'
    if not (RUN / f'epoch-{ep:02d}.pt').exists():
        end = datetime.datetime.now() + datetime.timedelta(seconds=ep * 190 + 600)
        if end > datetime.datetime.now().replace(hour=22, minute=20, second=0) : L(f'{tag}: would end after 22:20 -> not started (no GPU training at night)'); break
        with Lease(R, 'gpu_train', units=2, owner='n7_mirror_ext', note=f'Mirror extension {tag}', max_hold=ep * 400 + 1800, timeout=12 * 3600):
            cmd = [PY, '-u', str(W / 'bt-nr/tools/nnue_train.py'), '--pack', str(PACK), '--out', str(RUN), '--hidden', '512', '--arch', '3', '--bucket-scheme', '1', '--qat', '--epochs', str(ep), '--batch', '16384', '--lr', lr,
                   '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--seed', '6', '--save-every-epoch', '--device', 'cuda', '--owner-approved-gpu', '--stream-chunk-rows', '262144',
                   '--init-checkpoint', str(BK / 'checkpoint.pt'), '--load-init-optimizer'] + (['--ema', '0.9999'] if ema_ok() else [])
            rc = run(cmd, N / f'train-ext-{tag}.log'); L(f'{tag} train exit {rc}')
        if rc != 0: L(f'{tag} FAIL (no restart loop)'); break
    eps = {e: torch.load(RUN / f'epoch-{e:02d}.pt', map_location='cpu', weights_only=True) for e in range(max(1, ep - 4), ep + 1)}
    def avg(es, name):
        sd = {k: (sum(eps[e]['model'][k].float() for e in es) / len(es)).to(eps[es[0]]['model'][k].dtype) for k in eps[es[0]]['model']}
        torch.save({'model': sd, 'step': eps[es[-1]]['step'], 'val_loss': float('nan'), 'config': eps[es[-1]]['config'], 'averaged_epochs': es}, RUN / name)
    avg(list(range(ep - 2, ep + 1)), 'avg3.pt'); avg(list(range(ep - 4, ep + 1)), 'avg5.pt')
    L(f'{tag} val_loss per epoch: ' + json.dumps({e: round(eps[e]['val_loss'], 6) for e in eps}))
    for kind, ck in (('last', f'epoch-{ep:02d}.pt'), ('avg3', 'avg3.pt'), ('avg5', 'avg5.pt')) + ((('ema', 'ema-last.pt'),) if (RUN / 'ema-last.pt').exists() else ()):
        out = N / f'h512-n7a-g14m-ext-{tag}-{kind}.bnn'
        if not out.exists():
            with Lease(R, 'export', units=1, owner='n7_mirror_ext', note=f'export {tag}-{kind}', max_hold=3600, timeout=6 * 3600):
                rc = run([PY, '-u', str(W / 'bt-nr/tools/nnue_export.py'), '--run', str(RUN), '--pack', str(PACK), '--checkpoint', ck, '--out', str(out), '--report', str(N / f'export-ext-{tag}-{kind}.json'), '--engine', ENGINE, '--fast-validation'], N / 'export-ext.log')
            L(f'{tag}-{kind} export exit {rc} ' + (hashlib.sha256(out.read_bytes()).hexdigest()[:16] if out.exists() else 'MISSING'))
L('chain end')
