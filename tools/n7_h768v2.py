#!/usr/bin/env python3
"""H768 v2 (owner 2026-12-22). --pretest: small CPU run on a mini pack (2 threads) with the paired widening and all gates; writes
n7/h768v2/PRETEST_PASSED. Without argument: wait until 23.12. 09:00 (after the night matches), then train H768 v2 on the same data, seed and
settings as today's H512 control (reused), check after epochs 1, 5, 10, 20 (a failed gate stops the training), export, fixed 25k match and,
if the fixed result is not clearly negative (lower bound > -10), a time-control SPRT [0,+5] up to 600 pairs. No promotion."""
import datetime as dt, hashlib, json, os, shutil, subprocess, sys, threading, time
from pathlib import Path
import numpy as np, torch
sys.path.insert(0, str(Path(__file__).parent))
import n7_arch_check as ac
import n7_h768_pilot as P
import n7_pipeline as pl, n7_power
from n6_leases import Lease
W, R = P.W, P.R; O = R / 'n7/h768v2'; O.mkdir(exist_ok=True); CTRL = R / 'n7/h768/h512-control.bnn'; H = 768
PY = P.PY; FAST = P.T / 'nnue_train_fast.py'
def L(m): print(m, flush=True); open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
P.O = O; P.L = L
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def parent_state():
    return torch.load(P.PARENT, map_location='cpu', weights_only=False)
def build_init(d, pack_manifest_sha):
    s = parent_state(); st = ac.widen_paired(s['model'], H); d.mkdir(parents=True, exist_ok=True); cfg = dict(s['config'], hidden=H, pack_manifest_sha256=pack_manifest_sha)
    torch.save({'model': st, 'config': cfg, 'step': 0, 'val_loss': s.get('val_loss')}, d / 'checkpoint.pt'); (d / 'config.json').write_text(json.dumps(cfg))
    return s['model'], st
def init_checks(parent, child, tag):
    bad, n = ac.parity(parent, child, O); g = ac.gradient_check(child); r = ac.report(child, child); fails = ac.gate(r, 'init')
    if bad: fails.append(f'parity: {bad} of {n} engine evaluations differ')
    if g['ft_grad_columns_nonzero'] < 0.99 or g['w1_grad_columns_nonzero'] < 0.99: fails.append('gradient does not pass the quantisation')
    L(f'{tag}: parity {bad}/{n} differences | gradient {g} | dead {r["dead_new"]:.3f} | failed: {fails}')
    return not fails
def trained_check(ck, init, tag):
    r = ac.report(torch.load(ck, map_location='cpu', weights_only=True)['model'], init); fails = ac.gate(r, 'trained')
    L(f'{tag}: ' + ', '.join(f'{k} {v:.3f}' if isinstance(v, float) else f'{k} {v}' for k, v in r.items()) + f' | failed: {fails}')
    (O / f'check-{tag}.json').write_text(json.dumps(r, indent=1)); return not fails
def trainer_cmd(pack, out, init_dir, epochs, batch, device):
    return [PY, '-u', str(FAST), '--pack', str(pack), '--out', str(out), '--hidden', str(H), '--arch', '3', '--bucket-scheme', '1', '--qat', '--epochs', str(epochs), '--batch', str(batch), '--lr', '0.0002',
            '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--save-every-epoch', '--seed', '6', '--device', device, '--init-checkpoint', str(init_dir / 'checkpoint.pt')]
def pretest():
    torch.set_num_threads(2); D = O / 'pretest'; shutil.rmtree(D, ignore_errors=True); mini = D / 'pack'; mini.mkdir(parents=True)
    src = P.PACK; man = json.loads((src / 'manifest.json').read_text()); val = np.fromfile(sorted(src.glob('*validation*.btd'))[0], dtype=np.uint8).reshape(-1, 32)
    files = []
    for name, split, a in (('t.btd', 'train', val[:400000]), ('v.btd', 'validation', val[400000:410000])):
        a.tofile(mini / name); files.append(dict(file=name, split=split, rows=len(a), sha256=sha(mini / name)))
    (mini / 'manifest.json').write_text(json.dumps(dict(man, files=files)))
    parent, child = build_init(D / 'init', sha(mini / 'manifest.json'))
    if not init_checks(parent, child, 'pretest-init'): return 1
    env = dict(os.environ, CUDA_VISIBLE_DEVICES='-1', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2')
    cmd = trainer_cmd(mini, D / 'run', D / 'init', 3, 4096, 'cpu')
    with open(D / 'train.log', 'w') as f: rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, env=env, timeout=600, creationflags=0x4000 | 0x08000000).returncode
    if rc: L(f'pretest trainer failed rc={rc}'); return 1
    trained_check(D / 'run/epoch-01.pt', child, 'pretest-epoch01')   # information only: a mini epoch is 97 steps, about 3 % of a real epoch (3128)
    ok = trained_check(D / 'run/epoch-03.pt', child, 'pretest-epoch03')   # the decision: end of the pretest (291 steps), thresholds unchanged
    if ok: (O / 'PRETEST_PASSED').write_text(time.strftime('%F %T') + ' CPU pretest: parity, gradient flow, distinctness, activity and float/quantised gates passed\n')
    L('PRETEST ' + ('PASSED' if ok else 'FAILED')); return 0 if ok else 1
def main():
    L('waiting for 23.12. 09:00')
    while dt.datetime.now() < dt.datetime(2026, 12, 23, 9, 0): time.sleep(300)
    if not (O / 'PRETEST_PASSED').exists(): L('ABORT: no passed pretest'); return 1
    P.ENGINE = O / 'engine.exe'; P.ENGINE.write_bytes(ac.ENGINE.read_bytes())
    run = O / 'h768'
    with Lease(R, 'gpu_train', owner='claude-h768v2', note='H768 v2 training (first job of the day)', max_hold=3 * 3600, timeout=12 * 3600):
        parent, child = build_init(O / 'init', sha(P.PACK / 'manifest.json'))
        if not init_checks(parent, child, 'init'): L('ABORT: init gate'); return 1
        stop = threading.Event(); failed = []
        def watch():
            for e in (1, 5, 10, 20):
                ck = run / f'epoch-{e:02d}.pt'
                while not ck.exists():
                    if stop.wait(10): return
                time.sleep(5); torch.set_num_threads(1)
                if not trained_check(ck, child, f'epoch{e:02d}'):
                    failed.append(e)
                    q = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'h768v2' -and $_.CommandLine -match 'nnue_train_fast' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
                    subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, creationflags=0x08000000); return
        t = threading.Thread(target=watch); t.start()
        try: P.guarded('train-h768v2', trainer_cmd(P.PACK, run, O / 'init', 20, 16384, 'cuda') + ['--owner-approved-gpu', '--checkpoint-every', '1000'])
        except SystemExit as e: L(str(e))
        finally:
            time.sleep(20); stop.set(); t.join(timeout=300)
        if failed or not (run / 'epoch-20.pt').exists(): L(f'H768 v2 stopped: gate failed at epoch {failed}' if failed else 'H768 v2 did not finish'); return 1
        P.export(run, O / 'h768v2.bnn')
    spec = dict(id='h768v2-vs-h512', cand=str(P.ENGINE), base=str(P.ENGINE), net=str(O / 'h768v2.bnn'), cand_opts=[], base_opts=[f'EvalFile={CTRL}'])
    with Lease(R, 'cpu_fixed', units=pl.CONC, owner='match-h768v2', note='H768 v2 vs H512 control, fixed 25k', max_hold=2 * 3600, timeout=12 * 3600):
        op = (R / 'n7/openings-rand8-6000.txt').read_text().split('\n'); (O / 'open.txt').write_text('\n'.join(op[1000:2000]) + '\n')
        r = pl.sprt(O, 'fixed25k', spec, ['--nodes', '25000', '--min-pairs', '1000', '--no-sprt-stop'], O / 'open.txt', 1000, pl.CONC, guard=False)
    L('fixed: ' + (r['line'] if r else 'no final line'))
    import re
    m = re.search(r'\[([+-][\d.]+), ', r['line']) if r else None
    if not m or float(m[1]) <= -10: L('done: no time-control test (fixed result clearly negative or missing)'); return 0
    with Lease(R, 'cpu_tc', owner='claude-h768v2-tc', note='H768 v2 vs H512 control TC', max_hold=8 * 3600, timeout=24 * 3600):
        op = (R / 'n7/openings-final-3000.txt').read_text().split('\n'); (O / 'open-tc.txt').write_text('\n'.join(op[1400:2000]) + '\n')
        r = pl.sprt(O, 'tc10', spec, ['--tc', '10+0.1', '--elo0', '0', '--elo1', '5'], O / 'open-tc.txt', 600, 8, guard=False)
    L('tc: ' + (r['line'] if r else 'no final line')); L('done'); return 0
if __name__ == '__main__': sys.exit(pretest() if '--pretest' in sys.argv else main())
