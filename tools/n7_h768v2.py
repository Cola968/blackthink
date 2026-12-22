#!/usr/bin/env python3
"""H768 v2 (owner 2026-12-22). --pretest: small CPU run on a mini pack (2 threads) with the paired widening and all gates; writes
n7/h768v2/PRETEST_PASSED. Without argument: wait until 23.12. 09:00 (after the night matches), then train H768 v2 on the same data, seed and
settings as today's H512 control (reused), check after epochs 1, 5, 10, 20 (a failed gate stops the training), export, fixed 25k match and,
if the fixed result is not clearly negative (lower bound > -10), a time-control SPRT [0,+5] up to 600 pairs. No promotion."""
import ctypes, datetime as dt, hashlib, json, os, shutil, subprocess, sys, threading, time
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
    st = torch.load(ck, map_location='cpu', weights_only=True)['model']; r = ac.report(st, init); fails = ac.gate(r, 'trained')
    g = ac.gradient_check(st); A = ac.activations(ac.make_net(st), ac.sample())[:, ac.OLD:]
    q = torch.quantile(A.mean(0), torch.tensor([0.05, 0.5, 0.95])).tolist()
    r.update(gradient=g, activation_mean_p05_p50_p95=[round(x, 4) for x in q], activation_saturated_share=float((A >= 1).float().mean()))
    if g['ft_grad_columns_nonzero'] < 0.9: fails.append('gradient reaches less than 90 % of the new input columns')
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
def preflight():
    """power, memory, VRAM, disk, no engine processes"""
    ok, msg = n7_power.check()
    g = subprocess.run(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True, creationflags=0x08000000).stdout.strip()
    ram, disk = pl.free_ram_gb(), shutil.disk_usage(str(O)).free / 2**30
    engines = subprocess.run(['powershell', '-NoProfile', '-Command', '@(Get-Process blackthink,engine,stash* -ErrorAction SilentlyContinue).Count'], capture_output=True, text=True, creationflags=0x08000000).stdout.strip()
    L(f'preflight: {msg} | VRAM used {g} MiB | free RAM {ram:.1f} GB | free disk {disk:.0f} GB | engine processes {engines}')
    return ok and float(g) < 3000 and ram >= 6 and disk >= 20 and engines == '0'
def queue_night():
    q = R / 'pipeline/night.jsonl'; rows = [json.loads(l) for l in q.read_text(encoding='utf-8').splitlines() if l.strip() and 'h768v2' not in l]
    base = dict(cand=str(P.ENGINE), base=str(P.ENGINE), net=str(O / 'h768v2.bnn'), cand_opts=[], base_opts=[f'EvalFile={CTRL}'], elo0=0, elo1=5)
    jobs = [dict(base, id='h768v2-vs-h512-fixed', nodes=25000, max_pairs=1000, why='owner 2026-12-22: fixed 25k, no early stop'),
            dict(base, id='h768v2-vs-h512-tc', tc='10+0.1', max_pairs=600, requires={'job': 'h768v2-vs-h512-fixed', 'lower_bound_above': -10}, why='owner 2026-12-22: time control if the fixed lower bound is above -10')]
    q.write_text(''.join(json.dumps(r) + '\n' for r in rows[:1] + jobs + rows[1:]), encoding='utf-8')
    L('night queue: ' + ', '.join(r['id'] for r in rows[:1] + jobs + rows[1:]))
def finish(run):
    P.export(run, O / 'h768v2.bnn'); P.export(run, O / 'h768v2-best.bnn', 'best.pt')
    bad = [P.ev(O / 'h768v2.bnn', f) is None for f in P.FENS[:5]]
    best = torch.load(run / 'best.pt', map_location='cpu', weights_only=True)
    L(f'exported final and best-validation net (best val {best["val_loss"]:.6f} at step {best["step"]}); engine loads the net: {not any(bad)}')
    (O / 'TRAINED').write_text(time.strftime('%F %T')); queue_night()
def same_control(cfg):
    """the H512 control of this evening may only be reused if everything but the width and its initialisation is identical"""
    c = json.loads((R / 'n7/h768/h512-control/config.json').read_text()); ignore = {'hidden', 'init_checkpoint_sha256', 'init_checkpoint', 'widen_init', 'init_sha256'}
    diff = sorted(k for k in (set(c) | set(cfg)) - ignore if c.get(k) != cfg.get(k)); L(f'H512 control comparison, differing settings: {diff}'); return not diff
def main():
    tonight = '--now' in sys.argv; lock = O / 'h768v2.pid'
    try:
        old = int(lock.read_text()); h = ctypes.windll.kernel32.OpenProcess(0x1000, False, old)
        if h and old != os.getpid(): ctypes.windll.kernel32.CloseHandle(h); L(f'another H768 v2 runner is alive (pid {old}); exit'); return 0
    except (OSError, ValueError): pass
    lock.write_text(str(os.getpid()))
    if (O / 'TRAINED').exists(): L('already trained: nothing to do'); return 0
    if not tonight:
        L('waiting for 23.12. 09:00')
        while dt.datetime.now() < dt.datetime(2026, 12, 23, 9, 0): time.sleep(120)
        if (O / 'TRAINED').exists(): return 0
    if not (O / 'PRETEST_PASSED').exists(): L('ABORT: no passed pretest'); return 1
    P.STOP_AT = dt.time(22, 5) if tonight else dt.time(21, 50)   # owner 2026-12-22 ~21:10: one more hour of active training tonight
    P.ENGINE = O / 'engine.exe'
    if not P.ENGINE.exists(): P.ENGINE.write_bytes(ac.ENGINE.read_bytes())
    run = O / 'h768'
    with Lease(R, 'gpu_train', owner='claude-h768v2', note='H768 v2 training', max_hold=3 * 3600, timeout=600 if tonight else 12 * 3600):
        if not preflight(): L('ABORT: preflight'); return 1
        if not (O / 'init/checkpoint.pt').exists() or not (run / 'checkpoint.pt').exists():
            parent, child = build_init(O / 'init', sha(P.PACK / 'manifest.json'))
            if not init_checks(parent, child, 'init'): L('ABORT: init gate'); return 1
        else: child = torch.load(O / 'init/checkpoint.pt', map_location='cpu', weights_only=False)['model']; L('resuming from the saved checkpoint')
        stop = threading.Event(); failed = []
        def watch():
            for e in (1, 5, 10, 20):
                ck = run / f'epoch-{e:02d}.pt'
                if (O / f'check-epoch{e:02d}.json').exists(): continue
                while not ck.exists():
                    if stop.wait(10): return
                time.sleep(5); torch.set_num_threads(1)
                if not trained_check(ck, child, f'epoch{e:02d}'):
                    failed.append(e); (O / 'GATE_FAILED').write_text(str(e))
                    q = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'h768v2' -and $_.CommandLine -match 'nnue_train_fast' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
                    subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, creationflags=0x08000000); return
        if (O / 'GATE_FAILED').exists(): L('ABORT: an earlier gate failed; needs investigation'); return 1
        t = threading.Thread(target=watch); t.start(); L('training starts')
        try: P.guarded('train-h768v2', trainer_cmd(P.PACK, run, O / 'init', 20, 16384, 'cuda') + ['--owner-approved-gpu', '--checkpoint-every', '1000'])
        except SystemExit as e: L(str(e))
        finally:
            time.sleep(8)
            done = (run / 'epoch-20.pt').exists()
            if done:
                for _ in range(60):
                    if (O / 'check-epoch20.json').exists() or failed: break
                    time.sleep(3)
            stop.set(); t.join(timeout=120)
    if (run / 'config.json').exists(): same_control(json.loads((run / 'config.json').read_text()))
    if failed: L(f'stopped: gate failed at epoch {failed}'); return 1
    if done: finish(run); return 0
    L('not finished: checkpoint saved, the 09:00 runner continues')
    if tonight:
        lock.unlink(missing_ok=True)
        subprocess.Popen([str(W / 'pytorch-v05-cu132/Scripts/pythonw.exe'), str(Path(__file__))], cwd=str(W), creationflags=0x08000000)
    return 0
if __name__ == '__main__': sys.exit(pretest() if '--pretest' in sys.argv else main())
