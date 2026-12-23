#!/usr/bin/env python3
"""Practical test of both safety guards with real engine processes, then a 30 minute soak at full load, then the campaign
(owner 2026-12-23). Each stage starts only if the one before passed. Thresholds are lowered only inside this test process."""
import ctypes, json, subprocess, sys, tempfile, time
from pathlib import Path

W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; T = W / 'bt-nr/tools'; O = R / 'n7/load-test'
sys.path.insert(0, str(T))
import n7_thermal as th
import n7_load_test as lt

PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NOWIN = 0x08000000
results = {}


def L(m):
    print(time.strftime('%T'), m, flush=True)


def check(name, ok, detail=''):
    results[name] = bool(ok); L(f"{'PASS' if ok else 'FAIL'} {name} {detail}")


def cpu_seconds(p):
    t = [ctypes.c_ulonglong() for _ in range(4)]
    ctypes.windll.kernel32.GetProcessTimes(ctypes.c_void_p(int(p._handle)), *map(ctypes.byref, t))
    return (t[2].value + t[3].value) / 1e7


def busy(p, seconds=3):
    a = cpu_seconds(p); time.sleep(seconds); return (cpu_seconds(p) - a) / seconds


def affinity_of(p):
    a, b = ctypes.c_size_t(), ctypes.c_size_t()
    ctypes.windll.kernel32.GetProcessAffinityMask(ctypes.c_void_p(int(p._handle)), ctypes.byref(a), ctypes.byref(b))
    return a.value


class Stop(Exception):
    pass


def guard_run(p, iterations, patch, probe):
    """run the real guard loop on the dummy engine only, for n readings; probe() is evaluated while the guard is still active"""
    saved = {k: getattr(th, k) for k in ('HOT', 'COOL', 'PAUSE', 'RESUME', 'cpu_temp', 'own_processes', 'R', 'time')}
    real_time = time; seen = {}
    class Clock:
        time = staticmethod(real_time.time); strftime = staticmethod(real_time.strftime); n = 0
        def sleep(self, s):
            self.n += 1
            if self.n >= iterations:
                seen['value'] = probe(); raise Stop
            real_time.sleep(s)
    try:
        for k, v in patch.items():
            setattr(th, k, v)
        th.own_processes = lambda: [p.pid]
        th.R = Path(tempfile.mkdtemp(prefix='guardtest-')); th.time = Clock()
        try:
            th.main()
        except Stop:
            pass
    finally:
        for k, v in saved.items():
            setattr(th, k, v)
    return seen.get('value')


def guard_tests():
    exe = str(R / 'fastcheck/build-OD/blackthink.exe'); net = R / 'n7/h512-n7a-g14m-avg3.bnn'
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, creationflags=NOWIN)
    p.stdin.write(f'setoption name EvalFile value {net}\nposition startpos\ngo infinite\n'); p.stdin.flush()
    try:
        time.sleep(2)
        check('load process is running', busy(p) > 0.8)
        check('sensor: LibreHardwareMonitor readable', th.lhm_temp() is not None, f'{th.lhm_temp()} C')
        real_lhm = th.lhm_temp
        th.lhm_temp = lambda: None
        v = th.cpu_temp(); th.lhm_temp = real_lhm
        check('sensor: Afterburner takes over if LHM fails', v is not None, f'{v} C')
        r = guard_run(p, 2, {}, lambda: busy(p))
        check('normal temperature: load keeps running', r and r > 0.8, f'{r:.2f} cores')
        r = guard_run(p, 2, dict(PAUSE=20.0, RESUME=10.0), lambda: busy(p))
        check('at the pause limit: computation stops', r is not None and r < 0.05, f'{r:.3f} cores')
        check('after leaving the guard: computation resumes', busy(p) > 0.8)
        r = guard_run(p, 2, dict(cpu_temp=lambda: None), lambda: busy(p))
        check('sensor lost: computation stops', r is not None and r < 0.05, f'{r:.3f} cores')
        ctypes.windll.kernel32.SetProcessAffinityMask(ctypes.c_void_p(int(p._handle)), ctypes.c_size_t(0xFFFF))
        r = guard_run(p, 5, dict(HOT=20.0, COOL=10.0, PAUSE=200.0), lambda: affinity_of(p))
        check('above the reduce limit: fewer logical CPUs', r is not None and bin(r).count('1') < 8, f'mask {hex(r or 0)}')
    finally:
        p.kill()
    # second guard: stops the campaign's jobs when the thermal guard writes nothing
    root = Path(tempfile.mkdtemp(prefix='watch2-')); (root / 'n7').mkdir()
    d = subprocess.Popen([PY, '-c', 'import time; time.sleep(600)', 'practice_dummy_job'], creationflags=NOWIN)
    w = subprocess.Popen([PY, str(T / 'n7_dayclose.py'), '--root', str(root), '--pattern', 'practice_dummy_job', '--gpu-pattern', 'practice_none'], creationflags=NOWIN)
    t0 = time.time()
    while d.poll() is None and time.time() - t0 < 360:
        time.sleep(5)
    log = (root / 'n7/dayclose.log').read_text() if (root / 'n7/dayclose.log').exists() else ''
    check('second guard stops jobs when temperature monitoring is silent', d.poll() is not None and 'THERMAL GUARD SILENT' in log, f'after {time.time() - t0:.0f} s')
    for q in (d, w):
        if q.poll() is None:
            q.kill()


def main():
    O.mkdir(parents=True, exist_ok=True)
    while 'load test ended' not in (O / 'run.log').read_text(encoding='utf-8'):
        time.sleep(10)
    guard_tests()
    (O / 'guard-tests.json').write_text(json.dumps(results, indent=1))
    if not all(results.values()):
        L('GUARD TESTS FAILED: no soak, no campaign'); return
    (O / 'cap.json').write_text(json.dumps(dict(threads=16, reason='load test 2026-12-23')))
    subprocess.Popen([str(W / 'pytorch-v05-cu132/Scripts/pythonw.exe'), str(T / 'n7_thermal.py')], cwd=str(W))
    opts = json.loads((R / 'pipeline/night.jsonl').read_text(encoding='utf-8').splitlines()[0])['cand_opts']
    import chess, n6_leases as nl
    fens = []
    for line in (R / 'n7/openings-rand8-6000.txt').read_text().splitlines()[:64]:
        b = chess.Board()
        for m in line.split():
            b.push_uci(m)
        fens.append(b.fen())
    with nl.Lease(str(R), 'cpu_tc', owner='claude-soak', note='30 minute soak at 16 threads (exclusive)', max_hold=2400, timeout=1800):
        r = lt.step(16, 1800, 120, fens, opts, 'soak30')
    (O / 'soak30.json').write_text(json.dumps(r, indent=1))
    if r['aborted'] or r['peak_temp'] >= 82:
        L(f'soak not stable ({r}): campaign not started'); return
    import n7_resume
    n7_resume.go(thermal=False)
    L('campaign started')


if __name__ == '__main__':
    main()
