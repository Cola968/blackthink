#!/usr/bin/env python3
"""External quick calibration of a net (default Gen13 c0) under EXACTLY the conditions of the A11W night calibration (owner order 2026-12-20):
same six reference engines in the CCRL band (Stash 33, Zangdar 2.30, Drofa 4.1.0, Cadie 2.1, Black Marlin 5.0, Princhess 0.19.0), same engine binaries (hashes from the A11W run's engines.json),
same opening files (first --pairs pairs of the A11W files => paired openings), 10+0.1, concurrency 2, Hash 64, Threads 1 (references without Threads option as before), affinity mask 0x3F0,
exclusive cpu_tc lease (no other CPU load).  Blackthink binary: release 0.6.0 exe (same search code as the af5fc64c exe of the A11W run; equality verified by n7_cause_analysis selfcheck), net = argument.
Resumable (sprt state files).  Evaluation: n7_gen13_calib_eval.py (same joint-ML method as n6_calib_eval.py, paired against A11W on the same openings)."""
import argparse, json, subprocess, sys, time, hashlib, shutil, csv, threading
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr' / 'tools'))
OPEN = W / 'blackthink-n4-rapid-iteration' / 'tools' / 'openings' / 'balanced_8ply.txt'
ORDER = ['stash-33', 'zangdar-2.30', 'drofa-4.1.0', 'cadie-2.1', 'blackmarlin-5.0', 'princhess-0.19.0']; NOTHREADS = {'cadie-2.1'}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--net', default=str(R / 'champions' / 'h512-a13c0.bnn')); ap.add_argument('--exe', default=str(R / 'release-test' / 'pkg-a11w' / 'blackthink.exe'))
    ap.add_argument('--out', default=str(R / 'calib-gen13c0')); ap.add_argument('--pairs', type=int, default=50); ap.add_argument('--only', default=''); ap.add_argument('--tc', default='10+0.1'); ap.add_argument('--hash', type=int, default=64); ap.add_argument('--threads', type=int, default=1)
    a = ap.parse_args(); D = Path(a.out); D.mkdir(exist_ok=True)
    from n6_leases import Lease; import n6_night_quiet as nq
    e1 = json.loads((R / 'calib-night500' / 'engines.json').read_text()); e2 = json.loads((R / 'calib-night-b' / 'engines.json').read_text()); engines = {**e1['engines'], **e2['engines']}
    ol = [l for l in open(OPEN) if l.strip() and not l.startswith('#')]; ol = [l if l.endswith('\n') else l + '\n' for l in ol]
    for n in ORDER:   # opening files exactly as in the A11W run (stash-33: balanced_8ply.txt from index 0; others: the rotated per-engine files)
        src = R / 'calib-night-b' / f'openings-{n}.txt'; (D / f'openings-{n}.txt').write_text(src.read_text() if src.exists() else ''.join(ol))
    exe = D / 'blackthink.exe'; shutil.copyfile(a.exe, exe); net = D / 'blackthink.bnn'; shutil.copyfile(a.net, net)
    for n in ORDER:
        p = Path(engines[n]['path'])
        if sha(p) != engines[n]['sha256']: sys.exit(f'reference engine hash differs from the A11W run: {n}')
    meta = {'blackthink_exe': sha(exe), 'blackthink_net': sha(net), 'tc': a.tc, 'concurrency': 2, 'threads': a.threads, 'hash_mb': a.hash, 'pairs_per_engine': a.pairs, 'engines': {n: engines[n] for n in ORDER},
            'a11w_reference_run': {'exe': e1['blackthink_exe'], 'net': e1['blackthink_net']}, 'started': time.strftime('%F %T')}
    (D / 'engines.json').write_text(json.dumps(meta, indent=1)); cur = {'p': None}; stop = [False]; cm = nq.CpuMeter()
    def log(m): (D / 'driver.log').open('a').write(time.strftime('%F %T ') + m + '\n')
    def monitor():
        f = open(D / 'hw.csv', 'a'); wr = csv.writer(f)
        if f.tell() == 0: wr.writerow(['time', 'cpu_pct', 'gpu_temp', 'gpu_w', 'gpu_fan', 'gpu_util'])
        while not stop[0]:
            g = [x.strip() for x in subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,power.draw,fan.speed,utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True).stdout.strip().split(',')]
            wr.writerow([time.strftime('%H:%M:%S'), round(cm.pct(), 1), *g]); f.flush(); p = cur['p']
            if p and p.poll() is None:
                try:
                    for pid in nq.descendants(p.pid) + [p.pid]: nq.set_affinity(pid, 0x3F0)
                except Exception: pass
            time.sleep(10)
    threading.Thread(target=monitor, daemon=True).start()
    names = [n for n in ORDER if not a.only or n in a.only.split(',')]
    with Lease(R, 'cpu_tc', owner='gen13_calib', note=f'external calibration {Path(a.net).stem} {a.pairs} pairs x {len(names)} refs (owner order 2026-12-20)', max_hold=6 * 3600, timeout=12 * 3600):
        log('lease held; start ' + ','.join(names))
        for n in names:
            st = D / f'{n}.state.jsonl'; opts = ['--cand-opt', f'Hash={a.hash}', '--cand-opt', f'Threads={a.threads}', '--cand-opt', f'EvalFile={net}', '--base-opt', f'Hash={a.hash}'] + ([] if n in NOTHREADS else ['--base-opt', 'Threads=1'])
            cmd = [str(W / 'pytorch-v05-cu132' / 'Scripts' / 'python.exe'), '-u', str(W / 'bt-nr' / 'tools' / 'sprt.py'), '--candidate', str(exe), '--baseline', engines[n]['path'], '--tc', a.tc, '--concurrency', '2', '--max-pairs', str(a.pairs),
                   '--no-sprt-stop', '--openings', str(D / f'openings-{n}.txt'), '--pgn', str(D / f'{n}.pgn'), '--state', str(st)] + opts
            log(f'{n} start'); cur['p'] = subprocess.Popen(cmd, cwd=str(W / 'bt-nr'), stdout=open(D / f'{n}.log', 'a'), stderr=subprocess.STDOUT, creationflags=0x08000000 | 0x4000)
            cur['p'].wait(); log(f'{n} end rc {cur["p"].returncode}')
        log('finished')
    stop[0] = True; (D / 'DONE.txt').write_text(time.strftime('%F %T'))
if __name__ == '__main__': main()
