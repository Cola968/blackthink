#!/usr/bin/env python3
"""Owner's quiet-night listening test + data-identity check (one exclusive cpu_tc lease, nothing else runs).
Part 1 (~3 min): selfplay data identity - 400 games, seed 12, 4 workers, nodes 2500: idle x2 vs under full load (8 more selfplay workers + GPU training) -> sha256 of all
        games.tsv / train.btd / validation.btd per file; identical = parallel load changes neither results nor training positions.
Part 2 (listening, phases announced in <root>/auto/night-test-phases.log with wall-clock times):
        P1 selfplay with 4 workers under the night CPU mask (6 logical CPUs), P2 GPU training with duty 0.35, both ~8 min each, then everything is stopped.
The governor (n6_night_quiet.py) logs CPU/GPU/fan to auto/night-quiet.csv while auto/night_quiet_test.json is valid.
Usage: python n6_night_test.py --root <gen2-run> --w <work> --net <teacher .bnn> --pack <trainpack> --phase-seconds 480 --wait-lease 3600 --i-have-owner-approval-for-gpu"""
import argparse, ctypes, datetime as dt, hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n6_leases as nl
from n6_interference_bench import GpuLoad, preconditions, BELOW, NEWGRP, NOWIN
from n6_overlap_study import count_selfplay, set_affinity

NIGHT_MASK = 0x3F0   # logical CPUs 4-9 = 6 of 16 = 37.5 %


def sha_tree(d):
    h = {}
    for p in sorted(Path(d).rglob('*')):
        if p.is_file() and p.suffix in ('.tsv', '.btd'): h[str(p.relative_to(d))] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    return h


class T:
    def __init__(s, a):
        s.a = a; s.R = Path(a.root); s.W = Path(a.w); s.out = s.R / 'night-test-20261219'; s.out.mkdir(exist_ok=True); s.A = s.R / 'auto'
        s.py = a.python; s.sup = str(s.W / 'bt-nr/tools/n6_native_supervisor.py'); s.eng = str(s.W / 'gen2-native/build/bt_selfplay.exe'); s.res = {}
    def log(s, m, phase=False):
        line = time.strftime('%H:%M:%S ') + m; print(line, flush=True)
        if phase: (s.A / 'night-test-phases.log').open('a', encoding='utf-8').write(line + '\n')
    def sp(s, tag, workers, games, mask=0, block=20):
        d = s.out / f'sp-{tag}'; shutil.rmtree(d, ignore_errors=True)
        cmd = [s.py, '-u', s.sup, '--engine', s.eng, '--eval-file', s.a.net, '--out', str(d), '--workers', str(workers), '--games', str(games), '--nodes', '2500', '--fast-nodes', '2500',
               '--sample-every', '1', '--block-games', str(block), '--seed', '12']
        if mask: set_affinity(mask)
        p = subprocess.Popen(cmd, stdout=open(s.out / f'sp-{tag}.log', 'wb'), stderr=subprocess.STDOUT, creationflags=BELOW | NEWGRP | NOWIN); set_affinity(0); return p, d
    def kill(s, p):
        if p is not None and p.poll() is None: subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True); p.wait(30)
    def train(s, tag, mask=0):
        gl = GpuLoad(s.py, s.a.train_script, s.a.pack, s.out / f'train-{tag}', 10 ** 7, None)
        if mask: set_affinity(mask)
        gl.start(); set_affinity(0); return gl
    def identity(s):
        r = {}
        for tag, load in (('idle1', False), ('idle2', False), ('load', True)):
            gl = busy = None
            try:
                if load:
                    gl = s.train('ident'); time.sleep(45); busy, bd = s.sp('busy', 8, 20000)  # full production-like load beside the measured run
                    time.sleep(10)
                p, d = s.sp(tag, 4, 400); t0 = time.time()
                while p.poll() is None and time.time() - t0 < 600: time.sleep(2)
                r[tag] = {'seconds': round(time.time() - t0), 'exit': p.poll(), 'games_positions': count_selfplay(d), 'hash': sha_tree(d)}
            finally:
                s.kill(busy)
                if gl: gl.stop()
        r['idle1_eq_idle2'] = r['idle1']['hash'] == r['idle2']['hash'] and bool(r['idle1']['hash'])
        r['idle_eq_load'] = r['idle1']['hash'] == r['load']['hash'] and bool(r['load']['hash'])
        r['files_compared'] = len(r['idle1']['hash']); s.res['identity'] = {k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != 'hash'}) for k, v in r.items()}
        s.log('identity ' + json.dumps({k: s.res['identity'][k] for k in ('idle1_eq_idle2', 'idle_eq_load', 'files_compared')}))
    def listen(s):
        secs = s.a.phase_seconds; now = dt.datetime.now(); until = now + dt.timedelta(seconds=2 * secs + 180)
        (s.A / 'night_quiet_test.json').write_text(json.dumps({'force_until': until.strftime('%Y-%m-%d %H:%M'), 'gpu_training': True}))
        time.sleep(35)   # governor tick: profile on, train_duty.json written
        p = gl = None
        try:
            s.log(f'LISTENING TEST P1: selfplay 4 workers, CPU mask 6/16 logical CPUs (max 37.5 %), GPU idle - for {secs // 60} min', True); p, d = s.sp('night', 4, 20000, NIGHT_MASK, 20); t0 = time.time()
            time.sleep(secs); g, pos = count_selfplay(d); h = (time.time() - t0) / 3600.0; s.res['p1'] = {'games_per_h_incl_warmup': round(g / h), 'positions_per_h_incl_warmup': round(pos / h)}
            s.kill(p); p = None; shutil.rmtree(d, ignore_errors=True)
            s.log(f'LISTENING TEST P2: GPU training duty-cycled (35 %), CPU mask 6/16, no selfplay - for {secs // 60} min', True)
            gl = s.train('night', NIGHT_MASK); t1 = time.time(); time.sleep(secs); s.res['p2'] = {'steps_per_s': gl.steps_per_s(t1 + 30), 'alive': gl.alive()}
        finally:
            s.kill(p)
            if gl: gl.stop()
            (s.A / 'night_quiet_test.json').unlink(missing_ok=True)
            s.log('LISTENING TEST OVER: everything stopped', True)
    def run(s):
        try:
            if not s.a.skip_identity: s.identity()
            s.listen()
        finally: (s.out / 'night-test.json').write_text(json.dumps(s.res, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True); ap.add_argument('--python', default=sys.executable)
    ap.add_argument('--net', required=True); ap.add_argument('--pack', required=True); ap.add_argument('--train-script', required=True); ap.add_argument('--phase-seconds', type=int, default=480)
    ap.add_argument('--wait-lease', type=int, default=0); ap.add_argument('--skip-identity', action='store_true'); ap.add_argument('--i-have-owner-approval-for-gpu', action='store_true'); a = ap.parse_args(argv)
    if not a.i_have_owner_approval_for_gpu: print('REFUSING: needs --i-have-owner-approval-for-gpu', file=sys.stderr); return 4
    with nl.Lease(a.root, 'cpu_tc', owner='n6_night_test', note='quiet-night listening test', max_hold=3600, timeout=(a.wait_lease or 30), legacy_ctl=True):
        print('lease granted', time.strftime('%H:%M:%S'), flush=True); T(a).run()
    return 0


if __name__ == '__main__': sys.exit(main())
