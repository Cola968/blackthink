#!/usr/bin/env python3
"""Simulated faults for n7_night_monitor (fake process table and clock, temporary root; nothing is started or killed)."""
import datetime as dt, json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_night_monitor as nm
bad = 0
def check(name, ok):
    global bad; bad += not ok; print(('PASS ' if ok else 'FAIL ') + name)
class Fake:
    def __init__(s): s.t = dt.datetime(2026, 12, 23, 1, 0); s.P = {}; s.killed = []; s.pinned = []; s.spawned = 0; s.disk = 160
    def now(s): return s.t
    def procs(s): return dict(s.P)
    def kill(s, p): s.killed.append(p); s.P.pop(p, None)
    def pin(s, p): s.pinned.append(p)
    def spawn_runner(s): s.spawned += 1; return 1000 + s.spawned
    def disk_gb(s): return s.disk
    def suspend(s, p): s.held = p
def setup(jobs=('a', 'b')):
    R = Path(tempfile.mkdtemp(prefix='mon-'))
    for d in ('pipeline', 'leases', 'auto'): (R / d).mkdir()
    (R / 'auto/GPU_SAFETY_PAUSE.json').write_text('{}')
    (R / 'pipeline/night.jsonl').write_text(''.join(json.dumps(dict(id=i)) + '\n' for i in jobs))
    (R / 'pipeline/night.pid').write_text('10'); f = Fake()
    f.P = {10: (1, 'pythonw.exe', 1.0, 0x55), 11: (10, 'python.exe', 1.0, 0x55), 12: (11, 'blackthink.exe', 5.0, 0x55), 13: (11, 'blackthink.exe', 5.0, 0x55)}
    return R, f, nm.Monitor(R, f)
def job(R, i, **files):
    (R / 'pipeline' / i).mkdir(exist_ok=True)
    for k, v in files.items(): (R / 'pipeline' / i / k.replace('_', '.')).write_text(v)
def run(m, f, n, cpu=0.0):
    for _ in range(n):
        for p, v in list(f.P.items()):
            if v[1] == 'blackthink.exe': f.P[p] = (v[0], v[1], v[2] + cpu, v[3])
        f.t += dt.timedelta(seconds=60); r = m.full_check()
    return r

R, f, m = setup(); r = run(m, f, 6, cpu=30)
check('progressing match is left alone', r[0] == 'productive' and not f.killed and not f.spawned)
R, f, m = setup(); run(m, f, 5, cpu=0)
check('hung match (no CPU for 3 min) is ended, the runner survives', {11, 12, 13} <= set(f.killed) and 10 not in f.killed and m.st['stalls'] == 1)
R, f, m = setup(); job(R, 'a', tc_log='', tc_state_jsonl='{"idx":0}\n'); run(m, f, 32, cpu=30)
check('no finished pair for 30 min is treated as stall', m.st['stalls'] >= 1)
R, f, m = setup(); job(R, 'a', tc_log='chess.engine.EngineTerminatedError: engine process died unexpectedly\n'); m.check_jobs()
check('engine fault blocks the job, no retry', json.loads((R / 'pipeline/a/status.json').read_text())['verdict'] == 'blocked' and m.st['faults'] == 1)
(R / 'pipeline/a/status.json').write_text('{"verdict":"failed"}'); m.check_jobs()
check('a blocked job stays blocked', m.verdict('a') == 'blocked')
R, f, m = setup()
job(R, 'a', attempts='1'); m.check_jobs(); job(R, 'a', attempts='2', status_json='{"verdict":"failed"}'); m.check_jobs()
check('failed job is reopened (retry 2 of 2)', m.verdict('a') is None and not (R / 'pipeline/a/attempts').exists())
job(R, 'a', attempts='1'); m.check_jobs()
check('third failure blocks', m.verdict('a') == 'blocked')
check('retry counter survives a monitor restart', nm.Monitor(R, f).st['failures']['a'] == 3)
R, f, m = setup(); job(R, 'a', tc_state_jsonl='{"idx":0}\n{"idx":0}\n'); m.check_jobs()
check('duplicate pairs block the experiment', m.verdict('a') == 'blocked')
R, f, m = setup(); job(R, 'a', tc_state_jsonl='{"idx":0}\n{"id'); m.check_jobs()
check('a truncated last line is tolerated', m.verdict('a') is None)
R, f, m = setup(); run(m, f, 1, cpu=30); f.P.pop(10); run(m, f, 1)
check('dead runner: orphans ended, one restart', {11, 12, 13} <= set(f.killed) and f.spawned == 1)
for _ in range(6): run(m, f, 1)
check('at most three runner restarts per night', f.spawned == 3)
R, f, m = setup(); f.P = {}; f.t = dt.datetime(2026, 12, 23, 8, 35); run(m, f, 2)
check('no restart after 08:30', f.spawned == 0)
R, f, m = setup(); f.P[12] = (11, 'blackthink.exe', 5.0, 0xFFFF); run(m, f, 1, cpu=30)
check('process outside the four CPUs is limited and counted', 12 in f.pinned and m.st['violations'] == 1)
R, f, m = setup(); f.P = {10: (1, 'pythonw.exe', 1.0, 0x55)}; r = run(m, f, 4)
check('idle over 3 min is recorded with a cause', r[0] == 'idle' and 'IDLE over 3 min' in (m.D / 'events.log').read_text() and not f.killed)
run(m, f, 14)
check('runner idle for 15 min without reason is replaced', 10 in f.killed and f.spawned >= 1)
R, f, m = setup(); f.disk = 50; f.P = {10: (1, 'pythonw.exe', 1.0, 0x55)}; r = run(m, f, 20)
check('low disk is a known wait, no kill', 'GB' in r[1] and not f.killed)
check('the GPU ban file is never touched', (R / 'auto/GPU_SAFETY_PAUSE.json').exists())
R, f, m = setup(); n = [0]
for _ in range(6): nm.watchdog(R, spawn=lambda: n.__setitem__(0, n[0] + 1), pid_is_alive=lambda p: False, once=True)
check('watchdog restarts a dead monitor at most three times', n[0] == 3)
def ext():
    R, f, m = setup(); (R / 'pipeline/night_end.json').write_text('{"until":"2026-12-23T09:15:00"}'); return R, f, m
R, f, m = ext(); f.t = dt.datetime(2026, 12, 23, 8, 36); run(m, f, 2, cpu=30)
check('08:35: runner suspended, match not touched', getattr(f, 'held', None) == 10 and not f.killed and not f.spawned)
f.P = {10: f.P[10]}; f.spawn_runner = lambda: (setattr(f, 'spawned', f.spawned + 1), f.P.__setitem__(1001, (1, 'pythonw.exe', 0.0, 0x55)), 1001)[2]; run(m, f, 1)
check('match ended: old runner replaced by a new one', 10 in f.killed and f.spawned == 1)
R, f, m = ext(); f.t = dt.datetime(2026, 12, 23, 8, 36); run(m, f, 1, cpu=30); f.t = dt.datetime(2026, 12, 23, 9, 15); run(m, f, 2)
check('09:15: night run ended, no restart', {10, 11, 12, 13} <= set(f.killed) and f.spawned == 0)
R, f, m = setup(); f.t = dt.datetime(2026, 12, 23, 8, 36); run(m, f, 2, cpu=30)
check('without extension nothing is suspended', not hasattr(f, 'held'))
print('FAILED' if bad else 'ALL PASSED')
