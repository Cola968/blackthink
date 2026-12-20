"""Disagreement pilot, STAGE 2 (training). Starts only when n7/pilot/APPROVED_TRAIN exists (created after the label analysis was reviewed), after the Mirror-extension chain ended, never ending after 22:20 (no GPU training at night).
Arms (identical command to the Gen14 c0 recipe of n6_gen2_auto.py: arch 2, scheme 1, QAT, 20 epochs, batch 16384, lr 2e-4, ratio 0.1, lambda 0, seed 6, chunk 262144, init champions/h512-a13c0-best.pt (sha 6cfa3b28...), save-best, save-every-epoch):
  D (disagreement relabelled pool), R (random relabelled pool), C0B (unchanged pool = reproducibility control; the earlier Gen14 c0 may only be used as C0 if its config.json matches: checked by the report, but a C0B repeat measures GPU/run noise).
Exports best.pt of each arm -> n7/pilot/<arm>.bnn. Strength tests are separate (SPRT vs Gen13 c0 and D vs R)."""
import datetime, subprocess, sys, time, json, hashlib
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; P = R / 'n7/pilot'; sys.path.insert(0, str(W / 'bt-nr/tools')); from n6_leases import Lease
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); INIT = R / 'champions/h512-a13c0-best.pt'; ENGINE = str(R / 'release-public-060/Blackthink-0.6.0-Windows-x64/blackthink.exe'); LOG = P / 'train-chain.log'
def L(m): LOG.open('a').write(time.strftime('%F %T ') + m + '\n')
def run(cmd, log):
    with open(log, 'a') as f: return subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W)).returncode
def busy(pat): return subprocess.run(['powershell', '-NoProfile', '-Command', f"(Get-CimInstance Win32_Process | ?{{$_.CommandLine -match '{pat}' -and $_.Name -match 'python'}}).Count"], capture_output=True, text=True).stdout.strip() not in ('', '0')
while not (P / 'APPROVED_TRAIN').exists() or busy('n7_mirror_ext_chain') or busy('n7_avg3_confirm_chain'): time.sleep(300)
subprocess.run([PY, str(W / 'bt-nr/tools/n7_disagree_build.py')], cwd=str(W)); L('pilot packs built/verified')
cfg14 = json.loads((R / 'h512-a14c0/config.json').read_text()); L('reference Gen14 c0 config: ' + json.dumps({k: cfg14[k] for k in ('arch', 'batch', 'lr', 'lr_final_ratio', 'lambda', 'seed', 'epochs', 'qat', 'shuffle', 'stream_chunk_rows', 'init_checkpoint_sha256')}))
for arm, pack in (('D', 'pack-auto-14-train-p4-D'), ('R', 'pack-auto-14-train-p4-R'), ('C0B', 'pack-auto-14-train-p4')):
    run_dir = R / f'h512-pilot-{arm}'; out = P / f'{arm}.bnn'
    if not (run_dir / 'epoch-20.pt').exists():
        if datetime.datetime.now() + datetime.timedelta(minutes=75) > datetime.datetime.now().replace(hour=22, minute=20, second=0): L(f'{arm}: would end after 22:20 -> not started'); break
        with Lease(R, 'gpu_train', units=2, owner='n7_pilot', note=f'disagreement pilot arm {arm}', max_hold=3 * 3600, timeout=24 * 3600):
            cmd = [PY, '-u', str(W / 'bt-nr/tools/nnue_train.py'), '--pack', str(R / pack), '--out', str(run_dir), '--hidden', '512', '--arch', '2', '--bucket-scheme', '1', '--qat', '--epochs', '20', '--batch', '16384', '--lr', '0.0002',
                   '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu', '--stream-chunk-rows', '262144', '--save-every-epoch', '--init-checkpoint', str(INIT)]
            rc = run(cmd, P / f'train-{arm}.log'); L(f'{arm} train exit {rc}')
        if rc != 0: L(f'{arm} FAIL (no restart loop)'); break
    if not out.exists():
        with Lease(R, 'export', units=1, owner='n7_pilot', note=f'export {arm}', max_hold=3600, timeout=6 * 3600):
            rc = run([PY, '-u', str(W / 'bt-nr/tools/nnue_export.py'), '--run', str(run_dir), '--pack', str(R / pack), '--checkpoint', 'best.pt', '--out', str(out), '--report', str(P / f'export-{arm}.json'), '--engine', ENGINE, '--fast-validation'], P / 'export.log')
        L(f'{arm} export exit {rc} ' + (hashlib.sha256(out.read_bytes()).hexdigest()[:16] if out.exists() else 'MISSING'))
L('chain end')
