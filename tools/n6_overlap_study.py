#!/usr/bin/env python3
"""Economic overlap study (owner order 2026-12-19): maximal scientifically usable development throughput per 24 h, not minimal NPS loss.
Measures REAL selfplay throughput (the production native supervisor + bt_selfplay, same nodes/teacher) in games/h and positions/h, GPU training throughput (optimizer steps/s),
and the combined throughput of overlapped execution against serial time-sharing, for 6/7/8 selfplay workers (+ 12/16 workers alone as the fair serial baseline), optional CPU affinity
(training pinned to its own cores) and fewer torch threads, reproducibility of fixed-node games under parallel load, and GPU clock/temperature/throttle drift in a long run.
It takes the EXCLUSIVE cpu_tc lease (no other work, no TC test can be disturbed) and never changes any policy; evaluation against thresholds is separate (n6_interference_thresholds / report).
Phases: A = core (~25 min), B = affinity/threads/long thermal run (~20 min).  Usage: python n6_overlap_study.py --root <gen2-run> --out-dir <dir> --phase A --wait-lease 21600 --i-have-owner-approval-for-gpu"""
import argparse, ctypes, json, os, re, shutil, statistics, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n6_leases as nl
from n6_interference_bench import GpuLoad, preconditions, BELOW, NEWGRP, NOWIN

K32 = ctypes.windll.kernel32 if os.name == 'nt' else None
BLOCK = re.compile(r'block-(\d+)$')


def set_affinity(mask):
    """Affinity of THIS process (inherited by children started afterwards); mask 0 = all logical processors."""
    if K32 is None: return
    if mask == 0:
        sm = ctypes.c_size_t(); sy = ctypes.c_size_t(); K32.GetProcessAffinityMask(K32.GetCurrentProcess(), ctypes.byref(sm), ctypes.byref(sy)); mask = sy.value
    K32.SetProcessAffinityMask(K32.GetCurrentProcess(), ctypes.c_size_t(mask))


def count_selfplay(out):
    """Committed games and positions of a supervisor out dir (finished block dirs only: games.tsv rows, (train+validation).btd bytes / 32)."""
    g = pos = 0
    for w in Path(out).glob('worker-*'):
        for b in w.iterdir():
            if BLOCK.fullmatch(b.name) and b.is_dir():
                try:
                    g += sum(1 for _ in (b / 'games.tsv').open()); pos += ((b / 'train.btd').stat().st_size + (b / 'validation.btd').stat().st_size) // 32
                except OSError: pass
    return g, pos


class Sampler(threading.Thread):
    """5 s samples: CPU %, GPU util, power, temperature, SM clock, throttle reason bitmask."""
    def __init__(s): super().__init__(daemon=True); s.rows = []; s.stop = threading.Event()
    def run(s):
        while not s.stop.is_set():
            r = {'t': time.time()}
            try:
                o = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,power.draw,temperature.gpu,clocks.sm,clocks_throttle_reasons.active', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=15).stdout.strip().split(',')
                r.update(gpu=float(o[0]), power=float(o[1]), temp=float(o[2]), sm=float(o[3]), thr=o[4].strip())
            except Exception: pass
            s.rows.append(r); s.stop.wait(5.0)
    def window(s, t0, t1):
        r = [x for x in s.rows if t0 <= x['t'] <= t1 and 'gpu' in x]
        m = lambda k: round(statistics.mean(x[k] for x in r), 1) if r else None
        return {'gpu': m('gpu'), 'power': m('power'), 'temp_max': max((x['temp'] for x in r), default=None), 'sm_clock': m('sm'), 'sm_clock_min': min((x['sm'] for x in r), default=None),
                'throttle_nonzero': sum(1 for x in r if x['thr'] not in ('0x0000000000000000', '0', '')), 'n': len(r)}


class Study:
    def __init__(s, a):
        s.a = a; s.R = Path(a.root); s.out = Path(a.out_dir); s.out.mkdir(parents=True, exist_ok=True); s.W = Path(a.w); s.py = a.python
        s.sp_engine = str(s.W / 'gen2-native/build/bt_selfplay.exe'); s.sup = str(s.W / 'bt-nr/tools/n6_native_supervisor.py'); s.net = a.net; s.smp = Sampler(); s.res = {'scenarios': [], 'repro': None}
    def log(s, m): print(time.strftime('%H:%M:%S ') + m, flush=True)
    def start_sp(s, n, tag, mask):
        d = s.out / f'sp-{tag}'; shutil.rmtree(d, ignore_errors=True)
        cmd = [s.py, '-u', s.sup, '--engine', s.sp_engine, '--eval-file', s.net, '--out', str(d), '--workers', str(n), '--games', '20000', '--nodes', '2500', '--fast-nodes', '2500',
               '--sample-every', '1', '--block-games', '20', '--seed', '12']
        set_affinity(mask); p = subprocess.Popen(cmd, stdout=open(s.out / f'sp-{tag}.log', 'wb'), stderr=subprocess.STDOUT, creationflags=BELOW | NEWGRP | NOWIN); set_affinity(0); return p, d
    def kill(s, p):
        if p is not None and p.poll() is None: subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True); p.wait(30)
    def start_train(s, tag, mask, threads=None):
        gl = GpuLoad(s.py, s.a.train_script, s.a.pack, s.out / f'train-{tag}', 1000000, None)
        if threads: gl.cmd += ['--threads', str(threads)]
        set_affinity(mask); gl.start(); set_affinity(0); return gl
    def wait_steps(s, gl, timeout=150):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if gl.steps_per_s(t0 - 3600) is not None and (Path(str(gl.out)) / 'metrics.jsonl').exists(): return True
            time.sleep(3)
        return False
    def scenario(s, name, n_sp, train, dur, sp_mask=0, tr_mask=0, threads=None, buckets=0):
        s.log(f'scenario {name}: selfplay workers {n_sp}, train {train} (dur {dur}s)'); gl = p = None; d = None; row = {'name': name, 'workers': n_sp, 'train': train, 'sp_mask': sp_mask, 'tr_mask': tr_mask, 'threads': threads}
        try:
            if train: gl = s.start_train(name, tr_mask, threads); ok = s.wait_steps(gl); row['train_started'] = ok
            if n_sp:
                p, d = s.start_sp(n_sp, name, sp_mask); ts = time.time(); first = None   # START-UP and STEADY STATE are measured separately (owner order 2026-12-19)
                while time.time() - ts < 240:
                    if count_selfplay(d)[0] > 0: first = time.time() - ts; break
                    time.sleep(1)
                row['startup_s_to_first_block'] = None if first is None else round(first, 1)
                time.sleep(20)   # steady-state warm-up after the first committed block (all workers past their start-up)
            t0 = time.time(); g0, p0 = count_selfplay(d) if d else (0, 0); marks = []
            while time.time() - t0 < dur:
                time.sleep(min(30, dur - (time.time() - t0)) if dur - (time.time() - t0) > 0 else 0)
                if d: marks.append((time.time(), *count_selfplay(d)))
            t1 = time.time()
            if d:
                g1, p1 = count_selfplay(d); h = (t1 - t0) / 3600.0
                row.update(games_per_h=round((g1 - g0) / h), positions_per_h=round((p1 - p0) / h), games=g1 - g0, positions=p1 - p0)
                if len(marks) >= 3: row['steady_games_per_h_slope'] = round((marks[-1][1] - marks[0][1]) / ((marks[-1][0] - marks[0][0]) / 3600.0))   # slope between the 30 s marks inside the window (cross-check)
                if buckets:  # rate drift inside the run
                    edges = [t0 + (t1 - t0) * i / buckets for i in range(buckets + 1)]; vals = []
                    for i in range(buckets):
                        a = [m for m in marks if m[0] <= edges[i]]; b = [m for m in marks if m[0] <= edges[i + 1]]
                        if a and b and b[-1][0] > a[-1][0]: vals.append(round((b[-1][1] - a[-1][1]) / ((b[-1][0] - a[-1][0]) / 3600.0)))
                    row['games_per_h_buckets'] = vals
            if gl is not None:
                row['alive'] = gl.alive(); row['train_steps_per_s'] = gl.steps_per_s(t0 - (gl.t_start or t0)) if False else gl.steps_per_s(t0)
                if buckets:
                    edges = [t0 + (t1 - t0) * i / buckets for i in range(buckets + 1)]; row['train_steps_per_s_buckets'] = [gl.steps_per_s(edges[i]) for i in range(buckets)]
            row['hw'] = s.smp.window(t0, t1)
        finally:
            s.kill(p); 
            if gl is not None: gl.stop()
            time.sleep(3)
            if d: shutil.rmtree(d, ignore_errors=True)
        s.res['scenarios'].append(row); s.log('  -> ' + json.dumps({k: v for k, v in row.items() if k in ('games_per_h', 'positions_per_h', 'train_steps_per_s', 'hw')})); return row
    def repro(s, kind):
        """Fixed-node mini-matches (25k nodes, 12 pairs): identical PGN move lists expected idle vs under load."""
        res = {}
        for cond, load in (('idle1', False), ('idle2', False), ('load1', True), ('load2', True)):
            gl = p = d = None
            try:
                if load:
                    gl = s.start_train('repro-' + cond, 0); s.wait_steps(gl); p, d = s.start_sp(6, 'repro-' + cond, 0); time.sleep(15)
                pgn = s.out / f'repro-{cond}.pgn'; pgn.unlink(missing_ok=True)
                cmd = [s.py, '-u', str(s.W / 'bt-nr/tools/sprt.py'), '--candidate', s.a.engine, '--baseline', s.a.engine, '--nodes', '25000', '--concurrency', '6', '--max-pairs', '12', '--no-sprt-stop',
                       '--openings', str(s.W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt'), '--pgn', str(pgn), '--cand-opt', 'Hash=64', '--cand-opt', 'Threads=1', '--base-opt', 'Hash=64', '--base-opt', 'Threads=1',
                       '--cand-opt', f'EvalFile={s.a.eval_net}', '--base-opt', f'EvalFile={s.a.eval_net}', '--state', str(s.out / f'repro-{cond}.state')]
                Path(s.out / f'repro-{cond}.state').unlink(missing_ok=True)
                subprocess.run(cmd, cwd=str(s.W / 'bt-nr'), stdout=open(s.out / f'repro-{cond}.log', 'wb'), stderr=subprocess.STDOUT, timeout=600)
                txt = pgn.read_text(errors='ignore') if pgn.exists() else ''
                moves = sorted(re.sub(r'\{[^}]*\}', '', ' '.join(l for l in b.splitlines() if not l.startswith('['))).strip() for b in re.split(r'\n\n(?=\[Event)', txt) if b.strip())
                res[cond] = moves
            finally:
                s.kill(p)
                if gl is not None: gl.stop()
                if d: shutil.rmtree(d, ignore_errors=True)
        base = res['idle1']; s.res['repro'] = {'games': len(base), 'idle1_eq_idle2': res['idle1'] == res['idle2'], 'idle_eq_load1': res['idle1'] == res['load1'], 'idle_eq_load2': res['idle1'] == res['load2'],
                                               'note': 'identical sorted move lists of all games = fixed-node results are reproducible under parallel load' if base else 'no games'}
        s.log('repro ' + json.dumps(s.res['repro']))
    def run(s):
        a = s.a; D = a.duration
        s.smp.start(); t_start = time.time()
        try:
            if 'A' in a.phase or a.phase == 'all':
                s.scenario('train-alone', 0, True, D)
                for n in (8, 12, 16): s.scenario(f'sp{n}-alone', n, False, D)
                for n in (6, 7, 8): s.scenario(f'sp{n}+train', n, True, D)
                s.repro('A')
            if 'B' in a.phase or a.phase == 'all':
                s.scenario('sp8+train-affinity', 8, True, D, sp_mask=0x0FFF, tr_mask=0xF000)       # selfplay on LPs 0-11, training on cores 6-7 (LPs 12-15)
                s.scenario('sp8+train-threads2', 8, True, D, threads=2)
                s.scenario('long-sp8+train', 8, True, a.long_seconds, buckets=5)
        finally:
            s.smp.stop.set(); s.res['seconds'] = round(time.time() - t_start); s.res['args'] = {k: str(v) for k, v in vars(a).items()}
            (s.out / 'overlap-study.json').write_text(json.dumps(s.res, indent=1)); (s.out / 'overlap-study.md').write_text(report(s.res), encoding='utf-8')


def report(res):
    sc = {r['name']: r for r in res['scenarios']}; t = ['# Overlap study (real selfplay + GPU training)', '', '| scenario | workers | start-up s | games/h (steady) | positions/h | train steps/s | GPU % / W / C max | SM clock mean/min | throttle samples |', '|---|---|---|---|---|---|---|---|---|']
    f = lambda x: 'n/a' if x is None else (f'{x:,.0f}' if isinstance(x, (int, float)) and x > 100 else str(x))
    for r in res['scenarios']:
        h = r.get('hw') or {}; t.append(f"| {r['name']} | {r['workers']} | {f(r.get('startup_s_to_first_block'))} | {f(r.get('games_per_h'))} | {f(r.get('positions_per_h'))} | {f(r.get('train_steps_per_s'))} | {h.get('gpu')} / {h.get('power')} / {h.get('temp_max')} | {h.get('sm_clock')} / {h.get('sm_clock_min')} | {h.get('throttle_nonzero')} |")
    tr = (sc.get('train-alone') or {}).get('train_steps_per_s'); best = max([sc[k]['positions_per_h'] for k in ('sp8-alone', 'sp12-alone', 'sp16-alone') if k in sc and sc[k].get('positions_per_h')] or [None]) if sc else None
    t += ['', '## Combined throughput vs serial time-sharing (index 1.00 = serial; positions/h relative to the best selfplay-alone setting, steps/s relative to training alone)', '', '| scenario | selfplay rel. | training rel. | combined index | gain vs serial |', '|---|---|---|---|---|']
    for r in res['scenarios']:
        if r['train'] and r['workers'] and tr and best and r.get('positions_per_h') and r.get('train_steps_per_s'):
            a, b = r['positions_per_h'] / best, r['train_steps_per_s'] / tr; t.append(f"| {r['name']} | {a:.2f} | {b:.2f} | {a + b:.2f} | {100 * (a + b - 1):+.0f} % |")
    t += ['', 'Index = selfplay_rel + training_rel: serial execution gives exactly 1.00 (each job gets half the time at full rate, best serial selfplay setting = highest positions/h of 8/12/16 workers alone). Valid only while both jobs always have work.']
    if res.get('repro'): t += ['', '## Reproducibility of fixed-node games under parallel load', '', '```', json.dumps(res['repro'], indent=1), '```']
    lg = sc.get('long-sp8+train')
    if lg: t += ['', '## Long run drift', '', f"games/h per fifth: {lg.get('games_per_h_buckets')}; train steps/s per fifth: {lg.get('train_steps_per_s_buckets')}; SM clock {lg['hw'].get('sm_clock')} (min {lg['hw'].get('sm_clock_min')}), temp max {lg['hw'].get('temp_max')} C, throttle samples {lg['hw'].get('throttle_nonzero')}"]
    return '\n'.join(t) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True); ap.add_argument('--out-dir', required=True); ap.add_argument('--python', default=sys.executable)
    ap.add_argument('--engine', required=True, help='engine exe for the reproducibility check'); ap.add_argument('--eval-net', required=True); ap.add_argument('--net', required=True, help='teacher net for selfplay'); ap.add_argument('--pack', required=True)
    ap.add_argument('--train-script', required=True); ap.add_argument('--phase', default='A', choices=('A', 'B', 'all')); ap.add_argument('--duration', type=int, default=120); ap.add_argument('--long-seconds', type=int, default=600)
    ap.add_argument('--wait-lease', type=int, default=0); ap.add_argument('--i-have-owner-approval-for-gpu', action='store_true'); ap.add_argument('--selftest', action='store_true'); a = ap.parse_args(argv)
    if a.selftest: print(report({'scenarios': [{'name': 'train-alone', 'workers': 0, 'train': True, 'train_steps_per_s': 26.0, 'hw': {}}, {'name': 'sp8-alone', 'workers': 8, 'train': False, 'positions_per_h': 1e6, 'games_per_h': 1e4, 'hw': {}},
                  {'name': 'sp8+train', 'workers': 8, 'train': True, 'positions_per_h': 9e5, 'games_per_h': 9e3, 'train_steps_per_s': 24.0, 'hw': {}}]})); return 0
    if not a.i_have_owner_approval_for_gpu: print('REFUSING: needs --i-have-owner-approval-for-gpu', file=sys.stderr); return 4
    why = preconditions(a.root)
    if why and a.wait_lease <= 0: print('REFUSING: machine not free:', why, file=sys.stderr); return 3
    with nl.Lease(a.root, 'cpu_tc', owner='n6_overlap_study', note='overlap study', max_hold=3 * 3600, timeout=(a.wait_lease or 30), legacy_ctl=True):
        late = [w for w in preconditions(a.root) if f'pid {os.getpid()}' not in w]
        if late: print('REFUSING after grant:', late, file=sys.stderr); return 3
        print('lease granted', time.strftime('%H:%M:%S'), flush=True); Study(a).run()
    return 0


if __name__ == '__main__': sys.exit(main())
