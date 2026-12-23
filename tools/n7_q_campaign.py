#!/usr/bin/env python3
"""Central experiment Q1-Q4 (owner 2026-12-23): width x label quality on IDENTICAL 1,000,000 positions.
  q1 H512 stored labels   q2 H768 stored labels   q3 H512 10k-node labels   q4 H768 10k-node labels
Same seed, recipe and step count (40 epochs, 2,440 steps), warm start from the common parent (H768: v2 paired widening of it).
The FINAL checkpoint is used for every arm: the validation shard carries stored labels and must not pick epochs for only one side.
Screening, fixed 25k, 600 pairs on new openings: q3-q1 (labels at H512), q4-q2 (labels at H768), q4-q3 (width with new labels).
Starts when the relabelled packs exist. Screening only; nothing is promoted."""
import json, subprocess, sys, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; D = R / 'n7/q-campaign'; T = W / 'bt-windowA2/tools'
sys.path.insert(0, str(W / 'bt-nr/tools'))
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NOWIN = 0x08000000
PACKS = R / 'n7/dfqs/relabel-10k-1m'; ENGINE = R / 'n7/h768v2/engine.exe'
AVG3 = R / 'h512-n7a-g14m/avg3.pt'; V2INIT = R / 'n7/h768v2/init/checkpoint.pt'
ARMS = {'q1': (512, AVG3, 'old1m'), 'q2': (768, V2INIT, 'old1m'), 'q3': (512, AVG3, '10k1m'), 'q4': (768, V2INIT, '10k1m')}
MATCHES = (('q3', 'q1', 'open-h768'), ('q4', 'q2', 'open-h512'), ('q4', 'q3', 'open-tc'))


def L(m):
    with open(D / 'chain.log', 'a', encoding='utf-8') as f:
        f.write(time.strftime('%F %T ') + m + '\n')


def sh(name, cmd):
    with open(D / f'{name}.log', 'a') as f:
        rc = subprocess.run([str(x) for x in cmd], stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=NOWIN).returncode
    L(f'{name}: rc={rc}')
    assert rc == 0, f'{name} failed (rc {rc})'


def main():
    D.mkdir(parents=True, exist_ok=True)
    L('waiting for the relabelled packs')
    log = PACKS / 'relabel.log'
    while not (log.exists() and 'packs written' in log.read_text(encoding='utf-8')):
        time.sleep(30)
    for arm, (hidden, init, labels) in ARMS.items():
        out, pack = D / f'train-{arm}', PACKS / f'pack-qs-{labels}'
        if not (out / 'done').exists():
            sh(f'train-{arm}', [PY, W / 'bt-nr/tools/n7_leased.py', 'gpu_train', '2', f'claude-{arm}', '--', PY, '-u', T / 'nnue_train_fast.py',
                                '--pack', pack, '--out', out, '--hidden', hidden, '--arch', 3, '--bucket-scheme', 1, '--qat', '--epochs', 40,
                                '--batch', 16384, '--lr', 0.0002, '--lr-final-ratio', 0.1, '--wdl-lambda', 0.0, '--save-best',
                                '--checkpoint-every', 500, '--seed', 6, '--device', 'cuda', '--owner-approved-gpu', '--init-checkpoint', init])
            (out / 'done').write_text(time.strftime('%F %T'))
    nets = {}
    for arm, (hidden, init, labels) in ARMS.items():
        nets[arm] = D / f'net-{arm}.bnn'
        if not nets[arm].with_suffix('.json').exists():
            sh(f'export-{arm}', [PY, '-u', T / 'nnue_export.py', '--run', D / f'train-{arm}', '--pack', PACKS / f'pack-qs-{labels}', '--out', nets[arm],
                                 '--report', nets[arm].with_suffix('.json'), '--engine', ENGINE, '--checkpoint', 'checkpoint.pt'])
    import n6_leases as nl
    import n7_h768_chain as c
    c.D = D
    c.NETS = {a: (nets[a], ARMS[a][0], c.sha(nets[a])[:12]) for a in ARMS}
    assert c.A2 and len(c.A2) == 11, 'MAX-A2 options missing'
    c.check_nets()
    c.openings()                       # new openings, none seen in any earlier opening file
    for cand, base, fn in MATCHES:
        with nl.Lease(str(R), 'cpu_fixed', units=12, owner='claude-q', note=f'{cand} vs {base}', max_hold=4 * 3600, timeout=24 * 3600):
            res = c.match(f'{cand}-vs-{base}-fixed', cand, base, 600, fn)
        L(f'{cand} vs {base}: {res["line"]}')
    L('q campaign ended')


if __name__ == '__main__':
    try:
        main()
    except BaseException as e:
        L(f'ERROR {e!r}')
        raise
