#!/usr/bin/env python3
"""Reproducible native-selfplay datagen benchmark (N6 data generation, Ryzen 7 5700X).

Runs n6_scale100.py `run` for each configuration (engine build x workers x hash) in a FRESH root with identical
seed/profile/teacher params, in alternating order for several repeats, and reports per configuration:
  raw train rows/s (wall clock of the run), unique train rows/s (unique identity keys inside the sample),
  duplicate share, score-|cp| percentiles and WDL shares (quality-neutrality screen), engine/net sha256.
It refuses to start unless the CPU is idle (no sprt/fastchess/engine/selfplay/train process) and
--exclusive-cpu-confirmed is given. Nothing is deployed; teacher, nodes, profile and params are never changed.

Example:
  python tools/n6_datagen_bench.py --net C_R2.bnn --out bench --engine base=bt_selfplay.exe --engine pgo=bt_selfplay_pgo.exe \
     --workers 12 16 --hash 16 32 --raw-rows 150000 --repeats 2 --exclusive-cpu-confirmed \
     --teacher-param TM07=1 --teacher-param ThreatOrdering=1 --teacher-param ThreatLMR=1
"""
import argparse, hashlib, itertools, json, re, subprocess, sys, time
from pathlib import Path
import numpy as np

BUSY = re.compile(r'(?i)sprt(_replay)?\.py|fastchess|stockfish\.exe|candidate\.exe|bt_selfplay|nnue_train|nnue_export|\|(n5|n6)\.exe\|')

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()

def busy():
    o = subprocess.run(['powershell', '-NoProfile', '-Command',
                        'Get-CimInstance Win32_Process|%{$_.Name+"|"+$_.CommandLine}'], capture_output=True, text=True)
    if o.returncode or not o.stdout.strip(): return True      # fail closed
    return any(BUSY.search(l) and 'Get-CimInstance' not in l for l in o.stdout.splitlines())

def stats(root):
    rows = []
    for d in sorted(Path(root).glob('chunk-*')):
        f = d / 'block-0' / 'train.btd'
        if f.is_file(): rows.append(np.fromfile(f, dtype='u1').reshape(-1, 32))
    a = np.concatenate(rows)
    key = np.concatenate([a[:, :24], a[:, 27:28]], axis=1)
    uniq = len(np.unique(key.view([('k', 'V25')]).ravel()))
    sc = np.abs(a[:, 24:26].copy().view('<i2').ravel().astype(int))
    w = np.bincount(a[:, 26], minlength=3)[:3] / len(a)
    return dict(rows=len(a), unique=uniq, dup_share=1 - uniq / len(a), abs_cp_p50_90_99=np.percentile(sc, [50, 90, 99]).tolist(), wdl=w.tolist())

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--net', type=Path, required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--engine', action='append', required=True, help='label=path (first is the baseline)')
    p.add_argument('--workers', type=int, nargs='+', default=[16]); p.add_argument('--hash', type=int, nargs='+', default=[16])
    p.add_argument('--raw-rows', type=int, default=150000); p.add_argument('--repeats', type=int, default=2)
    p.add_argument('--seed', type=int, default=7); p.add_argument('--profile', default='spike-narrow'); p.add_argument('--deep-percent', type=int, default=5)
    p.add_argument('--teacher-param', action='append', default=[]); p.add_argument('--exclusive-cpu-confirmed', action='store_true')
    a = p.parse_args()
    if not a.exclusive_cpu_confirmed: p.error('--exclusive-cpu-confirmed required')
    if a.raw_rows < 20000 or a.raw_rows > 400000: p.error('--raw-rows 20000..400000 (short benchmark only)')
    engines = [(e.split('=', 1)[0], Path(e.split('=', 1)[1]).resolve()) for e in a.engine]
    if not a.net.is_file() or any(not e.is_file() for _, e in engines): p.error('missing engine/net')
    a.out.mkdir(parents=True, exist_ok=True)
    tool = Path(__file__).resolve().parent / 'n6_scale100.py'
    configs = [(l, e, w, h) for (l, e), w, h in itertools.product(engines, a.workers, a.hash)]
    res = {}
    for rep in range(a.repeats):
        order = configs[::-1] if rep % 2 else configs        # alternate order against drift/thermal
        for l, e, w, h in order:
            name = f'{l}-w{w}-h{h}'; root = a.out / f'{name}-r{rep}'
            if (root / 'result.json').exists():                # resume: finished measurement is kept
                res.setdefault(name, []).append(json.loads((root / 'result.json').read_text())); continue
            if busy(): sys.exit('CPU not idle; benchmark refused (start nothing, retry later)')
            cmd = [sys.executable, str(tool), 'run', '--engine', str(e), '--net', str(a.net), '--root', str(root),
                   '--workers', str(w), '--hash', str(h), '--seed', str(a.seed), '--profile', a.profile,
                   '--deep-percent', str(a.deep_percent), '--raw-train-target', str(a.raw_rows), '--execute',
                   '--exclusive-cpu-confirmed', '--owner-approved-datagen', '--experimental-profile-confirmed']
            for t in a.teacher_param: cmd += ['--teacher-param', t]
            t0 = time.perf_counter(); r = subprocess.run(cmd, capture_output=True, text=True); dt = time.perf_counter() - t0
            if r.returncode: sys.exit(f'{name} failed: {r.stderr[-400:]}')
            s = stats(root)
            out = dict(name=name, rep=rep, seconds=dt, raw_rows_s=s['rows'] / dt, unique_rows_s=s['unique'] / dt, engine_sha256=sha(e), **s)
            (root / 'result.json').write_text(json.dumps(out)); res.setdefault(name, []).append(out)
            print(json.dumps({k: out[k] for k in ('name', 'rep', 'raw_rows_s', 'unique_rows_s', 'dup_share')}), flush=True)
    summary = {n: dict(raw_rows_s_median=float(np.median([x['raw_rows_s'] for x in v])), unique_rows_s_median=float(np.median([x['unique_rows_s'] for x in v])),
                       dup_share=float(np.mean([x['dup_share'] for x in v])), abs_cp_p50_90_99=v[0]['abs_cp_p50_90_99'], wdl=v[0]['wdl'],
                       engine_sha256=v[0]['engine_sha256'], repeats=len(v)) for n, v in res.items()}
    (a.out / 'summary.json').write_text(json.dumps(dict(net_sha256=sha(a.net), raw_rows=a.raw_rows, seed=a.seed, results=summary), indent=1))
    print(json.dumps(summary, indent=1))

if __name__ == '__main__': main()
