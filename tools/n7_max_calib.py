#!/usr/bin/env python3
"""External calibration of MAX-A2 (generated from n7_night_calib_mirror.py: same references, openings, TC and concurrency; no Gen16 match).
Original: Quiet night 2026-12-21/22 (owner order): external calibration of Mirror AVG3 under the A11W conditions (10+0.1, Threads 1, Hash 64,
same reference binaries and openings) plus ~15 % Mirror AVG3 vs Gen16 c0 (TC). Rotating blocks of 5 pairs per opponent; resumable through
the sprt.py state files. Concurrency 1 by default (<out>/concurrency.txt, capped at 2 for timed games). No GPU. Stops before 09:00.
No cpu_tc lease: the suspended Gen16-v2 trainer keeps its gpu_train lease; instead a block only starts if no foreign engine process runs."""
import argparse, datetime as dt, hashlib, json, math, shutil, subprocess, sys, threading, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; sys.path.insert(0, str(W / 'bt-nr/tools'))
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); BOOK = W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt'
MAX_A2 = ['PawnHist=1', 'ContHist=1', 'CaptHist=1', 'BadCaptOrder=2', 'IIR=1', 'TTEval=2', 'Razor=1', 'LmrAdapt=1', 'LmrHist=1', 'HistPrune=1', 'FutLmr=1']
REF = {'stash-33': 3273, 'zangdar-2.30': 3288, 'drofa-4.1.0': 3287, 'cadie-2.1': 3283, 'blackmarlin-5.0': 3283, 'princhess-0.19.0': 3285, 'stash-30': 3153, 'stash-37': 3419}
NOTHREADS = {'cadie-2.1'}; NOWIN = 0x08000000; BELOW = 0x4000
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pairs(st):
    seen = {}
    if st.exists():
        for line in st.read_text(errors='replace').splitlines():
            try: j = json.loads(line); seen[j.get('idx', j.get('pair', len(seen)))] = j['game_points']
            except Exception: pass
    return list(seen.values())
def tally(st):
    g = [x for p in pairs(st) for x in p]
    return len(g), sum(x == 1 for x in g), sum(x == 0.5 for x in g), sum(x == 0 for x in g), sum(g)
def joint(D):
    rows = [(REF[n], t[0], t[4]) for n in REF for t in [tally(D / f'{n}.state.jsonl')] if t[0]]
    games, pts = sum(r[1] for r in rows), sum(r[2] for r in rows)
    if not rows or pts <= 0 or pts >= games: return None
    lo, hi = 2000.0, 4500.0
    for _ in range(60):
        m = (lo + hi) / 2; e = sum(n / (1 + 10 ** ((r - m) / 400)) for r, n, _ in rows)
        lo, hi = (m, hi) if e < pts else (lo, m)
    return lo
def status(D, task, t0):
    out = [f'# Night calibration status {time.strftime("%F %T")}', f'task: {task}', f'runtime h: {(time.time() - t0) / 3600:.2f}', '', '| opponent | games | W/D/L | score |', '|---|---:|---|---:|']
    tot = 0
    for n in list(REF) + ['gen16-c0']:
        g, w, d, l, p = tally(D / f'{n}.state.jsonl'); tot += g if n in REF else 0
        out.append(f'| {n} | {g} | {w}/{d}/{l} | {100 * p / g if g else 0:.1f} % |')
    j = joint(D)
    out += ['', f'calibration games: {tot}', f'interim joint performance (point estimate, NOT a CCRL rating, no CI here): {j:.0f}' if j else 'interim performance: n/a']
    (D / 'STATUS.md').write_text('\n'.join(out) + '\n', encoding='utf-8')
def foreign():
    r = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True, creationflags=NOWIN).stdout.lower()
    return [n for n in ('bt_selfplay.exe', 'fastchess.exe', 'cutechess-cli.exe') if n in r]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=str(R / 'calib-max-a2')); ap.add_argument('--smoke', action='store_true'); a = ap.parse_args()
    D = Path(a.out); D.mkdir(exist_ok=True); tc = '2+0.02' if a.smoke else '10+0.1'
    def log(m): (D / 'driver.log').open('a').write(time.strftime('%F %T ') + m + '\n')
    stop_ = [False]
    def beat():
        while not stop_[0]: (D / 'heartbeat').write_text(str(time.time())); time.sleep(20)
    threading.Thread(target=beat, daemon=True).start()
    e = {}
    for f in ('calib-night500', 'calib-night-b'): e.update(json.loads((R / f / 'engines.json').read_text())['engines'])
    for n in REF:
        if sha(e[n]['path']) != e[n]['sha256']: log(f'reference hash mismatch {n}'); return 3
    src = {'mirror.exe': R / 'fastcheck/build-OD/blackthink.exe', 'mirror-avg3.bnn': R / 'n7/h512-n7a-g14m-avg3.bnn', 'gen16c0.bnn': R / 'champions/h512-a16c0.bnn'}
    for k, v in src.items():
        if not (D / k).exists(): shutil.copyfile(v, D / k)
    exe = str(D / 'mirror.exe')
    for n in REF:
        o = R / 'calib-night-b' / f'openings-{n}.txt'; (D / f'openings-{n}.txt').write_text((o if o.exists() else BOOK).read_text())
    shutil.copyfile(BOOK, D / 'openings-gen16-c0.txt')
    meta = D / 'identity.json'
    cur = {k: sha(D / k) for k in src}
    if meta.exists() and json.loads(meta.read_text())['files'] != cur: log('candidate files changed -> abort'); return 3
    meta.write_text(json.dumps({'files': cur, 'engine_source': 'claude/n7-overdrive 39f631be, fastcheck/build-OD, MAX-A2 options', 'uci': ['Threads=1', 'Hash=64', 'EvalFile'], 'tc': tc,
                                'refs': {n: {**e[n], 'ccrl_blitz': REF[n]} for n in REF}}, indent=1))
    now = dt.datetime.now(); end = now + dt.timedelta(hours=14)
    order = ['stash-30'] if a.smoke else ['zangdar-2.30', 'stash-37', 'drofa-4.1.0', 'princhess-0.19.0', 'cadie-2.1', 'stash-33', 'blackmarlin-5.0', 'stash-30']
    step = {n: (7 if n == 'gen16-c0' else 5) for n in order}; t0 = time.time()
    for rnd in range(1, 2 if a.smoke else 81):
        for n in order:
            if (D / 'STOP').exists() or dt.datetime.now() + dt.timedelta(minutes=10) > end:
                log('stop: deadline or STOP'); status(D, 'finished', t0); (D / 'DONE').write_text(time.strftime('%F %T')); return 0
            st = D / f'{n}.state.jsonl'; target = min(400, rnd * step[n])
            if len(pairs(st)) >= target: continue
            while foreign() and not a.smoke: log(f'waiting, foreign engine processes: {foreign()}'); time.sleep(60)
            try: conc = max(1, min(2, int((D / 'concurrency.txt').read_text())))
            except Exception: conc = 1
            opts = ['--cand-opt', 'Hash=64', '--cand-opt', 'Threads=1', '--cand-opt', f'EvalFile={D / "mirror-avg3.bnn"}', '--base-opt', 'Hash=64']
            opts += [] if n in NOTHREADS else ['--base-opt', 'Threads=1']
            for o in MAX_A2: opts += ['--cand-opt', o]
            if n == 'gen16-c0': base = exe; opts += ['--base-opt', f'EvalFile={D / "gen16c0.bnn"}']
            else: base = e[n]['path']
            cmd = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', exe, '--baseline', base, '--tc', tc, '--concurrency', str(conc), '--max-pairs', str(target), '--min-pairs', str(target),
                   '--no-sprt-stop', '--openings', str(D / f'openings-{n}.txt'), '--pgn', str(D / f'{n}.pgn'), '--state', str(st)] + opts
            status(D, f'round {rnd}: {n} up to {target} pairs, concurrency {conc}', t0)
            with open(D / f'{n}.log', 'a') as lf: p = subprocess.Popen(cmd, cwd=str(W / 'bt-nr'), stdout=lf, stderr=subprocess.STDOUT, creationflags=NOWIN | BELOW)
            while p.poll() is None:
                time.sleep(20); status(D, f'round {rnd}: {n} up to {target} pairs, concurrency {conc}', t0)
            log(f'{n} round {rnd} rc {p.returncode} pairs {len(pairs(st))}')
            if p.returncode not in (0, 1, 2) and len(pairs(st)) < target: log('block failed; exit for supervisor'); return 4
    status(D, 'finished', t0); (D / 'DONE').write_text(time.strftime('%F %T')); return 0
if __name__ == '__main__':
    sys.exit(main())
