#!/usr/bin/env python3
"""Operation 3600 supervisor: runs prepared jobs in two lanes (cpu, gpu) and enforces the owner's rules independently of Claude.
queue/<lane>/<name>.json : {"cmd": [...], "cwd": "...", "kind": "tc"|"nodes"|"cpu"|"gpu", "workers": n, "resume": true, "env": {}}
Rules (checked every 3 s, fail closed):
  deadline 2027-01-02 09:20 local        all jobs ended, supervisor exits
  22:00-09:20                            all compute ended; only night jobs with at most N workers if the owner's NIGHT_CONFIRMED file holds N (<= 4; <= 5 only in the nights 30./31.12., 31.12./01.01., 01./02.01., owner's release), never the GPU
                                         (timed matches at night: owner's release of 29.12. for the external calibration)
  CPU temperature                        no reading for 30 s or >= 85 C -> jobs ended (the separate thermal guard reduces from 82 C)
  GPU                                    limit > 100 W or no telemetry -> gpu job ended; >= 80 C suspended until < 72 C; >= 83 C ended
  Roblox running                         gpu and tc jobs ended and re-queued (resume), nodes/cpu jobs at idle priority on 8 logical CPUs
  disk < 15 GB on C: or D:               jobs ended
Ended jobs with resume=true go back to the queue. usage: supervisor.py [--selftest]"""
import ctypes, datetime as dt, json, os, shutil, subprocess, sys, time
from pathlib import Path
C = Path(__file__).resolve().parent; W = C.parents[3]; sys.path.insert(0, str(W / 'bt-nr/tools'))
import n7_thermal as T
NW = 0x08000000; LANES = ('cpu', 'gpu')
DEADLINE = dt.datetime(2027, 1, 2, 9, 20); GAME = ('robloxplayerbeta.exe', 'robloxplayer.exe', 'robloxstudiobeta.exe')


def log(m):
    print(m, flush=True); open(C / 'supervisor.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')


def gpu():
    try:
        o = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,power.limit,power.draw,utilization.gpu', '--format=csv,noheader,nounits'],
                           capture_output=True, text=True, timeout=8, creationflags=NW).stdout.strip().split(',')
        return tuple(float(x) for x in o)
    except Exception:
        return None


def is_night(now):
    return now.time() >= dt.time(22, 0) or now.time() < dt.time(9, 20)


def policy(now, temp_ok, temp, g, game, disk, night_n):
    """what each kind of job may do: 'run', 'suspend' or 'end' (pure function for the self test)"""
    p = dict(tc='run', nodes='run', cpu='run', gpu='run')
    if now >= DEADLINE or disk < 15 or not temp_ok or (temp is not None and temp >= 85):
        return dict.fromkeys(p, 'end')
    if g is None or g[1] > 100.5 or g[0] >= 83: p['gpu'] = 'end'
    elif g[0] >= 80: p['gpu'] = 'suspend'
    if game:
        p['tc'] = 'end'
        p['gpu'] = 'end'                                   # frees the video memory; training resumes from its checkpoint
    if quiet(now):
        p['gpu'] = 'end'
        if not night_n: p['tc'] = p['nodes'] = p['cpu'] = 'end'
    return p


def tree(pid):
    kids = {}
    for p, parent, _ in T.processes(): kids.setdefault(parent, []).append(p)
    out, todo = [], [pid]
    while todo:
        x = todo.pop(); out.append(x); todo += [k for k in kids.get(x, []) if k not in out]
    return out


def night_cap(now): return 5 if dt.datetime(2026, 12, 30, 22) <= now < DEADLINE else 4


def number(name, cap=4):
    try: return max(0, min(cap, int((C / name).read_text().split()[0])))
    except Exception: return 0


def test_window(now): return dt.datetime(2026, 12, 28, 21, 30) <= now < dt.datetime(2026, 12, 28, 22, 0)


def noise_test(now):
    """workers of the evening loudness test (28.12. 21:30-22:00, default 4, file NOISE_TEST changes it); 0 = no test. It never counts as the owner's release"""
    if not test_window(now): return 0
    return number('NOISE_TEST') if (C / 'NOISE_TEST').exists() else 4


def quiet(now): return is_night(now) or test_window(now)   # also with 0 test workers: day jobs must not come back


def night_workers():
    now = dt.datetime.now()
    return number('NIGHT_CONFIRMED', night_cap(now)) if is_night(now) else noise_test(now)


class Lane:
    def __init__(s, name): s.name, s.p, s.job, s.f, s.susp, s.low, s.t0, s.n = name, None, None, None, False, False, 0, 0

    def start(s, pol, now):
        for f in sorted((C / 'queue' / s.name).glob('*.json')):
            try: j = json.loads(f.read_text(encoding='utf-8'))
            except Exception as e: log(f'bad job file {f.name}: {e}'); f.rename(f.with_suffix('.bad')); continue
            if pol[j['kind']] != 'run' or bool(j.get('night')) != quiet(now): continue     # night jobs only in quiet hours, all others only by day
            s.n = night_workers()
            if quiet(now) and j.get('workers', 99) > s.n: continue     # a night job states its workers; none stated = does not start
            j['run'] = [x.replace('{N}', str(s.n)) for x in j['cmd']]
            if j.get('not_after') and now.isoformat() > j['not_after']: f.replace(C / 'done' / (f.stem + '.expired.json')); continue
            s.f, s.job, s.susp, s.low, s.t0 = C / 'jobs' / f.name, j, False, False, time.time(); f.replace(s.f)
            out = open(C / 'logs' / (f.stem + '.log'), 'ab')
            s.p = subprocess.Popen(j['run'], cwd=j.get('cwd', str(C)), stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   env=dict(os.environ, **j.get('env', {})), creationflags=NW | 0x4000)
            log(f'START {f.stem} pid {s.p.pid} kind {j["kind"]}'); return

    def end(s, why):
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(s.p.pid)], capture_output=True, creationflags=NW); s.p.wait()
        back = s.job.get('resume', True); log(f'END {s.f.stem}: {why}; ' + ('re-queued' if back else 'not re-queued'))
        s.f.replace((C / 'queue' / s.name if back else C / 'done') / s.f.name); s.p = None

    def step(s, pol, now, game, why):
        if s.p and s.p.poll() is not None:
            log(f'DONE {s.f.stem} rc {s.p.returncode} after {(time.time() - s.t0) / 60:.1f} min'); s.f.replace(C / 'done' / s.f.name); s.p = None
        if s.p:
            k = pol[s.job['kind']]
            if bool(s.job.get('night')) != quiet(now): k = 'end'; why = 'day/night change'
            elif s.job.get('night') and s.n != night_workers(): k = 'end'; why = f'workers {s.n} -> {night_workers()}'
            if (C / 'STOP' ).exists() or (C / f'STOP-{s.name}').exists(): k = 'end'; why = 'STOP file'
            if k == 'end': s.end(why)
            elif (k == 'suspend') != s.susp:
                s.susp = k == 'suspend'; T.apply(tree(s.p.pid), suspend=s.susp); log(('SUSPEND ' if s.susp else 'RESUME ') + s.f.stem + ': ' + why)
            elif game != s.low and s.job['kind'] in ('nodes', 'cpu'):
                s.low = game
                for pid in tree(s.p.pid):
                    h = T.k.OpenProcess(0x0200, False, pid)
                    if h: T.k.SetPriorityClass(h, 0x40 if game else 0x4000); T.k.CloseHandle(h)
                log(('idle' if game else 'normal') + ' priority for ' + s.f.stem)
        if not s.p and not (C / 'STOP').exists() and not (C / f'STOP-{s.name}').exists(): s.start(pol, now)


def selftest():
    d = dt.datetime; g = (50, 100, 90, 90); day = d(2026, 12, 28, 15); P = lambda n, **k: policy(n, *[{**dict(a=True, b=50, c=g, d=False, e=100, f=0), **k}[x] for x in 'abcdef'])
    assert set(P(day).values()) == {'run'}
    assert set(P(DEADLINE).values()) == {'end'} and set(P(day, a=False, b=None).values()) == {'end'} and set(P(day, b=85).values()) == {'end'} and set(P(day, e=14).values()) == {'end'}
    assert P(day, c=None)['gpu'] == 'end' and P(day, c=(50, 200, 1, 1))['gpu'] == 'end' and P(day, c=(83, 100, 1, 1))['gpu'] == 'end' and P(day, c=(80, 100, 1, 1))['gpu'] == 'suspend'
    r = P(day, d=True); assert r['tc'] == 'end' and r['gpu'] == 'end' and r['nodes'] == 'run'
    for n in (d(2026, 12, 28, 22), d(2026, 12, 29, 3), d(2026, 12, 29, 9, 19)):
        assert set(P(n).values()) == {'end'}; q = P(n, f=4); assert q['gpu'] == 'end' and q['tc'] == q['nodes'] == 'run' and P(n, f=4, d=True)['tc'] == 'end' and set(P(n, f=4, b=85).values()) == {'end'}
    assert set(P(d(2026, 12, 29, 9, 20)).values()) == {'run'}; x = d(2026, 12, 28, 21, 45); assert noise_test(day) == 0 and noise_test(d(2026, 12, 28, 22, 0)) == 0 and quiet(x) and not quiet(d(2026, 12, 28, 21, 29)) and not quiet(d(2026, 12, 29, 21, 45))
    assert set(P(x, f=0).values()) == {'end'}; q = P(x, f=4); assert q['gpu'] == 'end' and q['cpu'] == 'run'
    assert [night_cap(n) for n in (d(2026, 12, 29, 23), d(2026, 12, 30, 3), d(2026, 12, 30, 22), d(2027, 1, 1, 4), d(2027, 1, 2, 9, 19), d(2027, 1, 2, 22))] == [4, 4, 5, 5, 5, 4]
    for n in (d(2026, 12, 30, 22), d(2026, 12, 31, 23, 30), d(2027, 1, 2, 9, 19)): q = P(n, f=5); assert q['gpu'] == 'end' and q['cpu'] == 'run' and set(P(n).values()) == {'end'} and set(P(n, f=5, b=85).values()) == {'end'}
    import tempfile; t = Path(tempfile.mkdtemp()) / 'x'; t.write_text('9'); assert number(t) == 4 and number(t, 5) == 5; t.write_text('x'); assert number(t, 5) == 0; print('selftest ok')


def main():
    pidf = C / 'supervisor.pid'
    try:
        old = int(pidf.read_text())
        if any(p == old and n.lower().startswith('python') for p, _, n in T.processes()): print('already running'); return
    except Exception: pass
    pidf.write_text(str(os.getpid())); T.k.SetThreadExecutionState(0x80000001)   # keep the PC awake while the supervisor lives; no power plan change
    for f in (C / 'jobs').glob('*.json'):   # jobs of a dead supervisor: engines may be orphans, so they are only re-queued
        j = json.loads(f.read_text(encoding='utf-8')); f.replace(C / 'queue' / ('gpu' if j['kind'] == 'gpu' else 'cpu') / f.name)
    lanes = [Lane(n) for n in LANES]; last_temp = time.time(); hour = None; prev = None; log(f'supervisor started pid {os.getpid()}')
    while True:
        try:
            now = dt.datetime.now(); temp = T.cpu_temp(); g = gpu()
            if temp is not None: last_temp = time.time()
            game = any(n.lower() in GAME for _, _, n in T.processes()); disk = min(shutil.disk_usage(x).free / 2**30 for x in ('C:/', 'D:/'))
            pol = policy(now, time.time() - last_temp < 30, temp, g, game, disk, night_workers())
            why = f'temp {temp} gpu {g} game {game} night {is_night(now)} disk {disk:.0f}'
            if pol != prev: log(f'policy {pol} | {why}'); prev = pol
            for l in lanes: l.step(pol, now, game, why)
            if hour != (now.hour, now.minute // 30):
                hour = (now.hour, now.minute // 30); jobs = [l.f.stem + (' (suspended)' if l.susp else '') for l in lanes if l.p]
                log(f'STATUS remaining {str(DEADLINE - now).split(".")[0]} | {why} | jobs {jobs} | free RAM {T_ram():.1f} GB | queue {[len(list((C / "queue" / n).glob("*.json"))) for n in LANES]}')
            if now >= DEADLINE: log('DEADLINE reached: all jobs ended'); (C / 'DEADLINE_REACHED').write_text(now.isoformat()); return
        except Exception as e:
            log(f'ERROR {type(e).__name__}: {e}')
        time.sleep(3)


def T_ram():
    class M(ctypes.Structure): _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in 'abcdefg']
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.b / 2**30


if __name__ == '__main__': selftest() if '--selftest' in sys.argv else main()
