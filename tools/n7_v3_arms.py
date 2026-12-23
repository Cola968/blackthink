#!/usr/bin/env python3
"""H768 v3, first campaign (owner day approval 2026-12-23). Four 6-epoch arms with identical data, seed and recipe:
  k512      H512 from avg3.pt (control)
  v2pair    H768 from the v2 paired init
  roletop   H768 by exact duplication of the 256 units with the largest contribution, side-to-move roles split
  rolerand  as roletop with 256 random units (selection control)
  k512lr2   H512 with twice the learning rate (audit: duplication acts like a higher rate for the split units under Adam)
Then each H768 arm against k512, fixed 25k, 600 pairs, the same so-far unused openings, MAX-A2 options (screening stage T1 only).
Starts after the DataForge run ended. Trainings go through the guarded GPU lease. Nothing is promoted."""
import ctypes, json, shutil, subprocess, sys, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
R = W / 'gen2-run'; D = R / 'n7/h768v3'; T = W / 'bt-windowA2/tools'
sys.path.insert(0, str(W / 'bt-nr/tools')); sys.path.insert(0, str(T))
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NOWIN = 0x08000000
PACK = R / 'pack-auto-16-train-p4'; AVG3 = R / 'h512-n7a-g14m/avg3.pt'; V2INIT = R / 'n7/h768v2/init/checkpoint.pt'
ENGINE = R / 'n7/h768v2/engine.exe'
LR = {'k512lr2': '0.0004'}
ARMS = {'k512': (512, AVG3), 'k512lr2': (512, AVG3), 'v2pair': (768, V2INIT), 'roletop': (768, D / 'init-roletop.pt'), 'rolerand': (768, D / 'init-rolerand.pt')}


def L(m):
    with open(D / 'chain.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + m + '\n')


def free_gb():
    class M(ctypes.Structure):
        _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'ex')]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.ap / 2**30


def build_inits():
    """run in a child process so that torch memory is released before training"""
    import torch, n7_v3_tests as t
    s = t.on_grid(t.state_of(AVG3))
    cfg = torch.load(V2INIT, map_location='cpu', weights_only=True)['config']
    var, _ = t.contribution(s, t.rows('validation', 4096, 3))
    d = t.rows('validation', 100000, 2)
    parent = t.int_eval(s, d)
    picks = {'roletop': torch.argsort(var, descending=True)[:256].tolist(),
             'rolerand': torch.randperm(512, generator=torch.Generator().manual_seed(1))[:256].tolist()}
    for name, units in picks.items():
        child = t.widen_dup(s, units, 'role')
        diff = int((t.int_eval(child, d) - parent).abs().max())
        assert child['b0'].shape[0] == 768 and diff == 0, f'{name}: not function preserving ({diff})'
        torch.save({'model': child, 'config': dict(cfg), 'units': units}, D / f'init-{name}.pt')
        print(name, 'exact on 100000 positions')


def train(arm):
    hidden, init = ARMS[arm]
    out = D / f'train-{arm}'
    if (out / 'best.pt').exists() and (out / 'done').exists():
        return
    while free_gb() < 6:
        L(f'train {arm}: waiting for memory ({free_gb():.1f} GB free)'); time.sleep(120)
    cmd = [PY, str(W / 'bt-nr/tools/n7_leased.py'), 'gpu_train', '2', f'claude-v3-{arm}', '--', PY, '-u', str(T / 'nnue_train_fast.py'),
           '--pack', str(PACK), '--out', str(out), '--hidden', str(hidden), '--arch', '3', '--bucket-scheme', '1', '--qat', '--epochs', '6',
           '--batch', '16384', '--lr', LR.get(arm, '0.0002'), '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--save-every-epoch',
           '--checkpoint-every', '1000', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu', '--init-checkpoint', str(init)]
    L(f'train {arm}: start')
    with open(D / f'train-{arm}.console.log', 'a') as f:
        rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=NOWIN).returncode
    L(f'train {arm}: rc={rc}')
    assert rc == 0, f'training {arm} failed (rc {rc}; 75 = GPU safety pause)'
    (out / 'done').write_text(time.strftime('%F %T'))


def export(arm):
    net = D / f'net-{arm}.bnn'
    if net.exists() and net.with_suffix('.json').exists():   # the report is written only after the engine cross-check
        return net
    cmd = [PY, '-u', str(T / 'nnue_export.py'), '--run', str(D / f'train-{arm}'), '--pack', str(PACK), '--out', str(net),
           '--report', str(net.with_suffix('.json')), '--engine', str(ENGINE), '--checkpoint', 'best.pt']
    with open(D / f'export-{arm}.log', 'a') as f:
        rc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=NOWIN).returncode
    L(f'export {arm}: rc={rc}')
    assert rc == 0, f'export {arm} failed'
    return net


def main():
    D.mkdir(parents=True, exist_ok=True)
    L('waiting for the DataForge run to end')
    while 'dataforge run ended' not in (R / 'n7/dataforge/run.log').read_text(encoding='utf-8'):
        time.sleep(30)
    assert shutil.disk_usage(str(R)).free >= 75 * 2**30, 'less than 75 GB free'
    r = subprocess.run([PY, '-u', __file__, '--inits'], capture_output=True, text=True, cwd=str(W), creationflags=NOWIN)
    L(f'inits rc={r.returncode} {r.stdout.strip()[-200:]} {r.stderr.strip()[-600:] if r.returncode else ""}')
    assert r.returncode == 0, 'init construction failed'
    for arm in ARMS:
        train(arm)
    nets = {arm: export(arm) for arm in ARMS}
    import n6_leases as nl
    import n7_h768_chain as c
    c.D = D
    c.NETS = {a: (nets[a], ARMS[a][0], c.sha(nets[a])[:12]) for a in ARMS}
    assert c.A2 and len(c.A2) == 11, 'MAX-A2 options missing'
    c.check_nets()
    shutil.copy(R / 'n7/h768-priority/open-tc.txt', D / 'open-screen.txt')   # 600 openings, never played
    for arm in ('v2pair', 'roletop', 'rolerand', 'k512lr2'):
        with nl.Lease(str(R), 'cpu_fixed', units=12, owner='claude-v3', note=f'{arm} vs k512 screening', max_hold=3600, timeout=12 * 3600):
            res = c.match(f'{arm}-vs-k512-fixed', arm, 'k512', 600, 'open-screen')
        L(f'{arm} vs k512: {res["line"]}')
    L('v3 campaign ended')


if __name__ == '__main__':
    if '--inits' in sys.argv:
        build_inits()
    else:
        try:
            main()
        except BaseException as e:
            L(f'ERROR {e!r}')
            raise
