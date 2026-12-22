#!/usr/bin/env python3
"""Owner 2026-12-22: external night monitor (idle/stall detection, bounded recovery, accounting). It never touches the GPU and never changes
test parameters; the night runner (n7_pipeline.py night) stays the only process that starts matches. usage: n7_night_monitor.py monitor|watchdog
Cheap on purpose: process data via ctypes, no PowerShell, a log check every 15 s and a full check every 60 s."""
import ctypes, ctypes.wintypes as wt, datetime as dt, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); ROOT = W / 'gen2-run'
PYW = str(W / 'pytorch-v05-cu132/Scripts/pythonw.exe'); NOWIN = 0x08000000; CPUS = 0x55
ENGINES = ('blackthink.exe', 'engine.exe', 'bt_selfplay.exe')
FAULT = re.compile(r'EngineTerminatedError|EngineError|played illegal/missing move|engine process died')
MAX_RETRIES, MAX_RUNNER_RESTARTS, MAX_MONITOR_RESTARTS = 2, 3, 3
k32 = ctypes.windll.kernel32; k32.OpenProcess.restype = ctypes.c_void_p; k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p

class Win:
    """the real system; the tests replace it"""
    def now(s): return dt.datetime.now()
    def procs(s):
        """{pid: (ppid, name, cpu seconds, affinity mask)}"""
        class E(ctypes.Structure):
            _fields_ = [('size', wt.DWORD), ('usage', wt.DWORD), ('pid', wt.DWORD), ('heap', ctypes.c_size_t), ('mod', wt.DWORD), ('threads', wt.DWORD),
                        ('ppid', wt.DWORD), ('pri', ctypes.c_long), ('flags', wt.DWORD), ('name', ctypes.c_char * 260)]
        snap = ctypes.c_void_p(k32.CreateToolhelp32Snapshot(2, 0)); e = E(); e.size = ctypes.sizeof(e); out = {}
        ok = k32.Process32First(snap, ctypes.byref(e))
        while ok:
            name = e.name.decode('mbcs', 'replace').lower(); cpu = 0.0; aff = 0
            if name.startswith('python') or name in ENGINES:
                h = k32.OpenProcess(0x1000, False, e.pid)
                if h:
                    t = [wt.FILETIME() for _ in range(4)]
                    if k32.GetProcessTimes(ctypes.c_void_p(h), *[ctypes.byref(x) for x in t]): cpu = sum((x.dwHighDateTime << 32 | x.dwLowDateTime) for x in t[2:]) / 1e7
                    a, b = ctypes.c_size_t(), ctypes.c_size_t()
                    if k32.GetProcessAffinityMask(ctypes.c_void_p(h), ctypes.byref(a), ctypes.byref(b)): aff = a.value
                    k32.CloseHandle(ctypes.c_void_p(h))
            out[e.pid] = (e.ppid, name, cpu, aff); ok = k32.Process32Next(snap, ctypes.byref(e))
        k32.CloseHandle(snap); return out
    def kill(s, pid):
        h = k32.OpenProcess(1, False, pid)
        if h: k32.TerminateProcess(ctypes.c_void_p(h), 1); k32.CloseHandle(ctypes.c_void_p(h))
    def pin(s, pid):
        h = k32.OpenProcess(0x0200, False, pid)
        if h: k32.SetProcessAffinityMask(ctypes.c_void_p(h), ctypes.c_size_t(CPUS)); k32.CloseHandle(ctypes.c_void_p(h))
    def spawn_runner(s):
        env = dict(os.environ, CUDA_VISIBLE_DEVICES='-1', OMP_NUM_THREADS='4')
        return subprocess.Popen([PYW, 'bt-nr\\tools\\n7_pipeline.py', 'night'], cwd=str(W), env=env, creationflags=0x00000208, close_fds=True).pid
    def suspend(s, pid):
        h = k32.OpenProcess(0x0800, False, pid)
        if h: ctypes.windll.ntdll.NtSuspendProcess(ctypes.c_void_p(h)); k32.CloseHandle(ctypes.c_void_p(h))
    def disk_gb(s): return shutil.disk_usage(str(ROOT)).free / 2**30

def jr(p, d=None):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except (OSError, ValueError): return d
def text(p):
    try: return Path(p).read_text(encoding='utf-8', errors='replace')
    except OSError: return ''

def descendants(procs, root):
    out = []; todo = [root]
    while todo:
        p = todo.pop()
        kids = [k for k, v in procs.items() if v[0] == p and k not in out and k != p]; out += kids; todo += kids
    return out

class Monitor:
    def __init__(s, root=ROOT, sys_=None):
        s.R = Path(root); s.Q = s.R / 'pipeline'; s.D = s.R / 'n7/night-monitor'; s.D.mkdir(parents=True, exist_ok=True); s.sys = sys_ or Win()
        s.st = jr(s.D / 'state.json') or dict(failures={}, seen={}, blocked={}, offsets={}, runner_restarts=0, monitor_restarts=0, stalls=0, faults=0, violations=0, tree=[])
        s.cpu = None; s.flat = 0; s.idle_s = 0; s.pairs = None; s.pair_t = None

    def event(s, m):
        with open(s.D / 'events.log', 'a', encoding='utf-8') as f: f.write(s.sys.now().strftime('%F %T ') + m + '\n')
    def save(s):
        t = s.D / 'state.tmp'; t.write_text(json.dumps(s.st)); os.replace(t, s.D / 'state.json')
    def jobs(s): return [json.loads(l)['id'] for l in text(s.Q / 'night.jsonl').splitlines() if l.strip()]
    def verdict(s, i): return (jr(s.Q / i / 'status.json') or {}).get('verdict')
    def active_job(s):
        for p in (s.R / 'leases').glob('cpu_tc.*.json'):
            d = jr(p) or {}
            if d.get('owner') == 'night-tc': return d.get('note')
        logs = [(s.Q / i / 'tc.log') for i in s.jobs() if not s.verdict(i)]
        logs = [p for p in logs if p.exists()]
        return max(logs, key=lambda p: p.stat().st_mtime).parent.name if logs else None
    def until(s):
        """end of a one-night extension (pipeline/night_end.json), if it belongs to this night"""
        v = (jr(s.Q / 'night_end.json') or {}).get('until')
        if not v: return None
        v = dt.datetime.fromisoformat(v)
        return v if dt.timedelta(hours=-3) < v - s.sys.now() < dt.timedelta(hours=14) else None
    def night(s):
        now = s.sys.now(); t = now.time(); u = s.until()
        if u and now >= u - dt.timedelta(minutes=5) and t < dt.time(12, 0): return False
        return t >= dt.time(22, 20) or t < dt.time(8, 30) or bool(u and now < u)

    def handover(s):
        """The running night runner kills its match at 08:40. From 08:35 it is only SUSPENDED (the match keeps running); when the match
        has ended, a new runner that knows the extension takes over. At the end of the extension everything of the night run is ended."""
        u = s.until()
        if not u: return
        now = s.sys.now(); P = s.sys.procs()
        try: runner = int(text(s.Q / 'night.pid'))
        except ValueError: runner = 0
        held = s.st.get('held')
        if now >= u:
            if not s.st.get('ended'):
                for p in reversed(descendants(P, held or runner)): s.sys.kill(p)
                if (held or runner) in P: s.sys.kill(held or runner)
                s.st['ended'] = True; s.st['held'] = None; s.st['tree'] = []; s.event('extension over: night run ended (finished pairs are kept)'); s.save()
            return
        if s.st.get('handed') or now.time() < dt.time(8, 35) or now.time() >= dt.time(12, 0): return
        if not held:
            if runner in P and P[runner][1].startswith('python'):
                s.sys.suspend(runner); s.st['held'] = runner; s.event(f'08:35 handover: night runner {runner} suspended, its match keeps running'); s.save()
            return
        work = [p for p in descendants(P, held) if P[p][1] != 'conhost.exe']
        if work: s.beat(held); return
        if held in P: s.sys.kill(held)
        pid = s.sys.spawn_runner(); (s.Q / 'night.pid').write_text(str(pid)); s.st.update(held=None, handed=True, tree=[]); s.event(f'handover done: new night runner {pid}, runs until {u:%H:%M}'); s.save()

    def beat(s, pid):
        p = s.R / f'leases/cpu_tc.{pid}.json'; d = jr(p)
        if d:
            d['hb'] = time.time(); t = p.with_suffix('.mon'); t.write_text(json.dumps(d)); os.replace(t, p)

    def block(s, i, why):
        s.st['blocked'][i] = why; (s.Q / i).mkdir(parents=True, exist_ok=True)
        (s.Q / i / 'status.json').write_text(json.dumps(dict(verdict='blocked', line=f'BLOCKED: {why}')))
        s.event(f'BLOCKED {i}: {why}')

    def extend_close(s):
        """owner: with spare capacity, more games against Stockfish versions scoring 35-65 % (same job, new openings, once)"""
        if s.st.get('extended') or s.verdict('h768v2-vs-h512-fixed') is None: return
        jobs = [json.loads(l) for l in text(s.Q / 'night.jsonl').splitlines() if l.strip()]
        sf = [j for j in jobs if j['id'].startswith('bench-stockfish')]
        if not sf or any(s.verdict(j['id']) is None for j in sf): return
        chosen = []
        for j in sf:
            g = [p for x in text(s.Q / j['id'] / 'tc.state.jsonl').splitlines() if x.startswith('{') for p in json.loads(x)['game_points']]
            if g and 0.35 <= sum(g) / len(g) <= 0.65: j['max_pairs'] += 20; chosen.append(j['id'])
        t = s.Q / 'night.tmp'; t.write_text(''.join(json.dumps(j) + '\n' for j in jobs), encoding='utf-8'); os.replace(t, s.Q / 'night.jsonl')
        for i in chosen: (s.Q / i / 'status.json').unlink()
        s.st['extended'] = True; s.event(f'extended by 40 games: {chosen or "none in the 35-65 % range"}'); s.save()

    def check_jobs(s):
        """engine faults and broken state files block at once; infrastructure failures get at most two retries"""
        s.extend_close()
        for i in s.jobs():
            d = s.Q / i
            if i in s.st['blocked']:
                if s.verdict(i) != 'blocked': s.block(i, s.st['blocked'][i])
                continue
            log = text(d / 'tc.log'); new = log[s.st['offsets'].get(i, 0):]; s.st['offsets'][i] = len(log)
            if FAULT.search(new):
                s.st['faults'] += 1; s.block(i, 'engine fault in the match log: ' + FAULT.search(new)[0]); continue
            lines = [x for x in text(d / 'tc.state.jsonl').split('\n') if x.strip()]; idx = []
            for n, x in enumerate(lines):
                try: idx.append(json.loads(x)['idx'])
                except Exception:
                    if n != len(lines) - 1: s.block(i, 'unreadable line inside the state file'); break
            if len(idx) != len(set(idx)): s.block(i, 'duplicate pairs in the state file')
            if i in s.st['blocked']: continue
            a = int(text(d / 'attempts').strip() or 0); seen = s.st['seen'].get(i, 0)
            if a > seen:
                s.st['failures'][i] = s.st['failures'].get(i, 0) + a - seen; s.event(f"{i}: attempt failed ({s.st['failures'][i]} so far)")
            s.st['seen'][i] = a; f = s.st['failures'].get(i, 0); v = s.verdict(i)
            if f > MAX_RETRIES and v in (None, 'failed'): s.block(i, f'{f} failed attempts')
            elif v == 'failed':
                (d / 'status.json').unlink(); (d / 'attempts').unlink(missing_ok=True); s.st['seen'][i] = 0; s.event(f'{i}: retry {f} of {MAX_RETRIES}')
        s.save()

    def full_check(s, step=60):
        s.handover()
        P = s.sys.procs()
        try: runner = int(text(s.Q / 'night.pid'))
        except ValueError: runner = 0
        alive = runner in P and P[runner][1].startswith('python')
        tree = descendants(P, runner) if alive else []
        engines = [p for p in tree if P[p][1] in ENGINES]
        cpu = sum(P[p][2] for p in tree); delta = None if s.cpu is None else cpu - s.cpu; s.cpu = cpu
        for p in ([runner] + tree if alive else []):
            if P[p][3] and P[p][3] & ~CPUS: s.sys.pin(p); s.st['violations'] += 1; s.event(f'process {p} {P[p][1]} was outside the four CPUs, limited now')
        if len(engines) > 4 and any(P[p][1] != 'bt_selfplay.exe' for p in engines): s.st['violations'] += 1; s.event(f'{len(engines)} engine processes (more than two games)')
        job = s.active_job(); pending = [i for i in s.jobs() if not s.verdict(i)]
        n = len([x for x in text(s.Q / job / 'tc.state.jsonl').split('\n') if x.strip()]) if job else 0
        now = s.sys.now()
        if (job, n) != s.pairs: s.pairs = (job, n); s.pair_t = now
        state, cause = 'productive', ''
        if engines:
            s.idle_s = 0; s.flat = s.flat + 1 if delta is not None and delta < 1 else 0
            no_pair = (now - s.pair_t).total_seconds() > 1800 and pending and job in pending and P[engines[0]][1] != 'bt_selfplay.exe'
            if s.flat >= 3 or no_pair:
                why = 'no CPU activity for 3 min' if s.flat >= 3 else 'no finished pair for 30 min'
                s.st['stalls'] += 1; s.event(f'STALL {job}: {why}; ending the match processes (finished pairs are kept)')
                for p in reversed(tree): s.sys.kill(p)
                s.flat = 0; s.pair_t = now; state, cause = 'idle', 'stall'
        else:
            s.flat = 0; state = 'idle'; s.idle_s += step
            held = [f"{d.get('kind')}:{d.get('owner')}" for d in (jr(p) or {} for p in (s.R / 'leases').glob('*.*.json') if not p.name.startswith('policy')) if d.get('kind')]
            cause = ('night runner not running' if not alive else 'less than 75 GB free' if s.sys.disk_gb() < 75 else 'queue done' if not pending else
                     'lease held ' + ','.join(held) if any('night-tc' not in h for h in held) else 'between matches or runner waiting')
            if delta is not None and delta > 5: state, cause = 'productive', 'non-engine job'
            if state == 'idle' and pending and alive and s.idle_s >= 180 and (s.idle_s - step) < 180:
                tail = text(s.Q / 'pipeline.log').strip().splitlines()[-1:] or ['']
                s.event(f'IDLE over 3 min: {cause}; last pipeline line: {tail[0][-150:]}')
            if alive and pending and s.night() and s.idle_s >= 900 and cause == 'between matches or runner waiting':
                s.event('runner idle for 15 min without a known reason: ending it'); s.sys.kill(runner); alive = False; s.idle_s = 0
        if not alive and pending and s.night():
            for p, name in s.st['tree']:
                if p in P and P[p][1] == name: s.sys.kill(p); s.event(f'orphan {name} {p} ended')
            if any(v[1] in ENGINES for v in P.values()) and not s.st['tree']: s.event('engine processes of unknown origin: no restart')
            elif s.st['runner_restarts'] < MAX_RUNNER_RESTARTS:
                s.st['runner_restarts'] += 1; s.save()
                pid = s.sys.spawn_runner(); (s.Q / 'night.pid').write_text(str(pid)); s.event(f"night runner restarted ({s.st['runner_restarts']} of {MAX_RUNNER_RESTARTS}), pid {pid}")
            elif s.st['runner_restarts'] == MAX_RUNNER_RESTARTS: s.st['runner_restarts'] += 1; s.event('night runner restart limit reached: no further restarts')
        s.st['tree'] = [[p, P[p][1]] for p in tree]
        if not (s.R / 'auto/GPU_SAFETY_PAUSE.json').exists(): s.event('WARNING: the GPU ban file is gone (not removed by this monitor)')
        with open(s.D / 'activity.csv', 'a', encoding='utf-8') as f:
            f.write(f"{now:%F %T},{state},{cause.replace(',', ';')},{job or ''},{n},{len(engines)},{'' if delta is None else round(delta, 1)}\n")
        s.save(); return state, cause

def mutex(name):
    h = k32.CreateMutexW(None, False, name)
    if k32.GetLastError() == 183: sys.exit(0)
    return h

def monitor():
    mutex('Local\\BlackthinkNightMonitor')
    m = Monitor(); m.sys.pin(os.getpid()); (m.D / 'monitor.pid').write_text(str(os.getpid())); m.event('monitor started')
    sys.path.insert(0, str(W / 'bt-nr/tools')); last_full = 0; done = set(); extra = False
    import n7_pipeline as pl
    cpu0 = pl.cpu_times()
    while not (m.D / 'STOP').exists():
        try:
            now = m.sys.now(); t = now.time(); (m.D / 'heartbeat').write_text(str(time.time()))
            m.check_jobs(); m.handover()
            if time.time() - last_full >= 60:
                last_full = time.time(); m.full_check()
                c = pl.cpu_times(); load = 100 * (1 - (c[0] - cpu0[0]) / max(c[1] - cpu0[1], 1)); cpu0 = c
                with open(m.R / 'n7/night-prep/cpu.csv', 'a') as f: f.write(f'{now:%F %T},{load:.0f}\n')
            if m.night() and not extra and (m.R / 'n7/testset/games-done').exists() and all(m.verdict(i) for i in m.jobs()) and t < dt.time(8, 0):
                extra = True; m.event('queue and test-set games done: NPS re-measurement, then test-set selection')
                import n7_night_prep
                n7_night_prep.nps(); (m.D / 'nps-clean').write_text(now.strftime('%F %T'))
                with open(m.D / 'testset-select.log', 'a') as f: m.event(f"test-set selection rc={subprocess.run([str(W / 'pytorch-v05-cu132/Scripts/python.exe'), 'bt-nr/tools/n7_testset_job.py', 'select'], cwd=str(W), stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN, timeout=1800).returncode}")
            if not m.until() and dt.time(8, 41) <= t < dt.time(9, 0) and 'end' not in done:
                done.add('end'); P = m.sys.procs()
                for p, name in m.st['tree']:
                    if p in P and P[p][1] == name: m.sys.kill(p); m.event(f'08:41: ended leftover {name} {p}')
            rep = (m.until() + dt.timedelta(minutes=5)).time() if m.until() else dt.time(8, 45)
            for key, at, name in (('report', rep, 'MORGENBERICHT-lokal.md'), ('status', dt.time(9, 0), 'STATUS-0900.md')):
                if at <= t < dt.time(10, 0) and key not in done:
                    done.add(key)
                    import n7_night_keeper
                    n7_night_keeper.report(name); m.event(f'{name} written')
            if dt.time(9, 25) <= t < dt.time(12, 0) and {'status', 'report'} <= done: m.event('monitor finished'); (m.D / 'STOP').write_text('finished'); break
        except Exception as e: m.event(f'monitor error: {e!r}')
        time.sleep(15)

def watchdog(root=ROOT, spawn=None, sleep=time.sleep, pid_is_alive=None, kill=None, once=False):
    sys.path.insert(0, str(W / 'bt-nr/tools'))
    from n6_leases import pid_alive
    alive = pid_is_alive or pid_alive
    m = Monitor(root)
    spawn = spawn or (lambda: subprocess.Popen([PYW, 'bt-nr\\tools\\n7_night_monitor.py', 'monitor'], cwd=str(W), creationflags=0x00000208, close_fds=True).pid)
    while not (m.D / 'STOP').exists():
        try: pid = int(text(m.D / 'monitor.pid'))
        except ValueError: pid = 0
        try: age = time.time() - float(text(m.D / 'heartbeat'))
        except ValueError: age = 1e9
        # the report and the clean NPS run may take a few minutes without a heartbeat
        if not (pid and alive(pid)) or age > 2000:
            n = int(text(m.D / 'watchdog.count') or 0)
            if n >= MAX_MONITOR_RESTARTS: m.event('watchdog: restart limit reached, giving up'); return
            (m.D / 'watchdog.count').write_text(str(n + 1))
            if pid and alive(pid): (kill or Win().kill)(pid)
            m.event(f'watchdog: monitor gone, restart {n + 1} of {MAX_MONITOR_RESTARTS}'); spawn(); (m.D / 'heartbeat').write_text(str(time.time()))
        if once: return
        sleep(60)

if __name__ == '__main__':
    if sys.argv[1] == 'monitor': monitor()
    else:
        mutex('Local\\BlackthinkNightWatchdog'); Win().pin(os.getpid()); (Monitor().D / 'watchdog.pid').write_text(str(os.getpid())); watchdog()
