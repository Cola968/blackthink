#!/usr/bin/env python3
"""Local supervisor for unattended research (owner order 2026-12-22). Needs no Claude: it works through a pre-registered job queue,
guards the machine and writes a status file. It never changes system settings, deletes no data and publishes nothing.

gen2-run/autopilot/queue.jsonl, one job per line:
  {"id": "...", "cmd": ["exe", "arg", ...], "needs": ["id", ...], "timeout_h": 12, "gpu": false, "writes_data": false}
The command must be resumable (rerun continues) and takes its own resource lease. State: state.json; summary: STATUS.md; stop file: STOP.
Rules: at most 1 retry per job; 3 failures in a row halt the queue; GPU >= 80 C suspends the GPU lease holders until < 72 C, >= 83 C or
unreadable temperature kills them (second time: no more GPU jobs); free disk < 20 GB: no jobs that write data, < 10 GB: halt; free RAM
< 2.5 GB: no new jobs; a new WHEA hardware error: stop everything."""
import ctypes, datetime as dt, json, os, shutil, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n6_leases as nl
import n7_power
from n7_pipeline import suspend, tree, free_ram_gb
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'
NOWIN, BELOW = 0x08000000, 0x4000
WARN_C, RESUME_C, ABORT_C = 80.0, 72.0, 83.0; MAX_RUNNING, MAX_TRIES, MAX_FAILS = 4, 2, 3; DISK_DATA_GB, DISK_HALT_GB, RAM_GB = 20, 10, 2.5

def gpu_temp():
    try:
        s = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10, creationflags=NOWIN).stdout.strip()
        v = float(s) if s.replace('.', '', 1).isdigit() else None
        return v if v is not None and 1 <= v <= 120 else None
    except Exception: return None
def whea_since(start):
    q = f"@(Get-WinEvent -FilterHashtable @{{LogName='System'; ProviderName='Microsoft-Windows-WHEA-Logger'; StartTime='{start}'}} -ErrorAction SilentlyContinue).Count"
    try: return int(subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, timeout=60, creationflags=NOWIN).stdout.strip() or 0)
    except Exception: return 0
def kill(pid):
    for p in reversed(tree(pid)): subprocess.run(['taskkill', '/F', '/PID', str(p)], capture_output=True, creationflags=NOWIN)
def alive(pid, marker):
    """the pid must still carry our marker on its command line: a reused pid is not our job"""
    q = f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"
    return marker in subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, creationflags=NOWIN).stdout
def wrap(rcfile, cmd):
    """runs the job and records its exit code, so that a supervisor started later knows how it ended"""
    rc = subprocess.call(cmd, stdout=sys.stdout, stderr=sys.stderr, creationflags=BELOW | NOWIN)   # explicit: without it the output is lost on Windows
    Path(rcfile).write_text(str(rc)); return rc

def waiting_for_lease(pid):
    """is this job (or one of its children) currently queued for a resource lease?"""
    try: queued = {t['pid'] for t in nl._tickets(nl._dirs(str(R)))}
    except Exception: return False
    return bool(queued) and bool(queued & set(tree(pid)))
def tree_cpu_s(pid):
    total = 0.0; k = ctypes.windll.kernel32
    for p in tree(pid):
        h = k.OpenProcess(0x1000, False, p)
        if not h: continue
        v = [ctypes.c_ulonglong() for _ in range(4)]
        if k.GetProcessTimes(ctypes.c_void_p(h), *map(ctypes.byref, v)): total += (v[2].value + v[3].value) / 1e7
        k.CloseHandle(ctypes.c_void_p(h))
    return total
def free_commit_gb():
    """what can still be allocated (RAM + page file); physical free memory alone missed a nearly full commit limit on 2026-12-22"""
    class M(ctypes.Structure): _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'ex')]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.apf / 2**30
def dependency_problem(needs, job_ids, states):
    """why a job can never start with the queue as it is (F7), or None if waiting can still help"""
    for n in needs:
        status = states.get(n, {}).get('status')
        if status == 'done': continue
        if n not in job_ids: return f'needs unknown job {n!r}'
        if status == 'failed': return f'needs failed job {n!r}'
    return None
class Pilot:
    def __init__(s, root, env=None):
        s.Q = Path(root); s.Q.mkdir(parents=True, exist_ok=True); env = env or {}
        s.temp = env.get('temp', gpu_temp); s.disk = env.get('disk', lambda: shutil.disk_usage(str(s.Q)).free / 2**30); s.ram = env.get('ram', free_ram_gb)
        s.commit = env.get('commit', free_commit_gb); s.whea = env.get('whea', whea_since); s.holders = env.get('holders', lambda: [d for d in nl._leases(nl._dirs(str(R))) if d['kind'] == 'gpu_train'])
        s.procs = {}; s.suspended = []; s.bad_temp = 0; s.waiting = env.get('waiting', waiting_for_lease); s.cpu = env.get('cpu', tree_cpu_s); s.seen = {}; s.last_step = time.time(); s.power = env.get('power', n7_power.check); s.power_every = env.get('power_every', 30); s.last_power = 0.0; s.power_frozen = []; s.started = dt.datetime.now().strftime('%Y-%m-%dT%H:%M:%S'); s.last_whea = 0.0
        try: s.st = json.loads((s.Q / 'state.json').read_text())
        except Exception: s.st = {'jobs': {}, 'fails_in_row': 0, 'gpu_strikes': 0, 'halted': None}
    def log(s, m):
        with open(s.Q / 'autopilot.log', 'a', encoding='utf-8') as f: f.write(time.strftime('%F %T ') + m + '\n')
    def save(s):
        (s.Q / 'state.tmp').write_text(json.dumps(s.st, indent=1)); os.replace(s.Q / 'state.tmp', s.Q / 'state.json')
    def jobs(s):
        try: return [json.loads(l) for l in (s.Q / 'queue.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
        except FileNotFoundError: return []
    def job_state(s, i): return s.st['jobs'].setdefault(i, {'status': 'queued', 'tries': 0})
    def recover(s):
        """after a crash or restart: a job marked running is picked up if its process still lives, else queued again (the try counts)"""
        for j in s.jobs():
            x = s.job_state(j['id'])
            if x['status'] != 'running': continue
            if x.get('pid') and alive(x['pid'], Path(x['rcfile']).name): s.procs[j['id']] = (None, x['pid']); s.log(f"{j['id']}: still running (pid {x['pid']}), watching")
            elif Path(x.get('rcfile', 'none')).exists(): s.finish(j['id'], s.rc_of(x))
            else:
                x['status'] = 'queued' if x['tries'] < MAX_TRIES else 'failed'; s.log(f"{j['id']}: process gone after restart -> {x['status']}")
        s.save()
    def finish(s, i, rc):
        x = s.job_state(i); x.update(rc=rc, ended=time.strftime('%F %T'))
        if rc == 75 and (Path(R) / 'auto/GPU_GUARD.json').exists(): x['status'] = 'queued'; x['tries'] -= 1; s.log(f'{i}: GPU safety pause, waits for the owner'); s.save(); return
        if rc == 0: x['status'] = 'done'; s.st['fails_in_row'] = 0
        else:
            x['status'] = 'queued' if x['tries'] < MAX_TRIES else 'failed'; s.st['fails_in_row'] += 1
            if s.st['fails_in_row'] >= MAX_FAILS: s.halt(f'{MAX_FAILS} failures in a row')
        s.log(f"{i}: rc={rc} -> {x['status']}"); s.save()
    def activity(s, i, j, x):
        """newest sign of life: the job log, the files or directories listed under 'watch', or the start"""
        t = [x.get('started_epoch', time.time())]
        for p in [s.Q / 'jobs' / f'{i}.log'] + [W / q for q in j.get('watch', [])]:
            try:
                t.append(p.stat().st_mtime)
                if p.is_dir(): t += [c.stat().st_mtime for c in p.iterdir()]
            except OSError: pass
        return max(t)
    def supervise(s, i, j, x, pid, dt_step):
        """Waiting is not a stall: a job with a ticket in the lease queue, or one the guards suspended, is neither stalled nor does that
        time count towards its limit. A stall needs all of: not waiting, no output, no CPU time used by its process tree."""
        now = time.time()
        if s.suspended or s.power_frozen or s.waiting(pid):
            x['waited'] = x.get('waited', 0.0) + dt_step; x['alive_epoch'] = now
            if x['waited'] > 6 * 3600 and not x.get('warned'): x['warned'] = True; s.log(f'{i}: waiting for more than 6 h'); s.save()
            return
        if now - x.get('started_epoch', now) - x.get('waited', 0.0) > 3600 * j.get('timeout_h', 12): return s.stop_job(i, 'timeout')
        limit = 60 * j.get('stall_min', 90); quiet = now - max(s.activity(i, j, x), x.get('alive_epoch', 0.0))
        if quiet <= limit / 2: s.seen.pop(i, None); return
        used = s.cpu(pid)
        if i not in s.seen: s.seen[i] = (now, used); return
        since, before = s.seen[i]
        if used - before > max(1.0, 0.02 * (now - since)): x['alive_epoch'] = now; s.seen.pop(i); return      # working, just not printing
        if quiet > limit: s.stop_job(i, 'stalled: no output and no CPU time')
    def rc_of(s, x):
        try: return int(Path(x['rcfile']).read_text())
        except Exception: return 'gone'
    def stop_job(s, i, why):
        p, pid = s.procs.pop(i); kill(pid); s.log(f'{i}: stopped ({why})'); s.finish(i, f'killed: {why}')
    def halt(s, why):
        s.st['halted'] = why; s.log(f'HALT: {why}'); s.save()
    def start(s, j):
        x = s.job_state(j['id']); d = s.Q / 'jobs'; d.mkdir(exist_ok=True)
        rcfile = d / f"{j['id']}.{x['tries'] + 1}.{int(time.time())}.rc"
        with open(d / f"{j['id']}.log", 'a') as f: p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--wrap', str(rcfile)] + j['cmd'], stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=BELOW | NOWIN)
        x.update(rcfile=str(rcfile), status='running', tries=x['tries'] + 1, pid=p.pid, started=time.strftime('%F %T'), started_epoch=time.time()); s.procs[j['id']] = (p, p.pid); s.log(f"{j['id']}: started pid {p.pid} (try {x['tries']})"); s.save()
    def guard_gpu(s):
        if time.time() - s.last_power >= s.power_every:
            s.last_power = time.time(); ok, msg = s.power()
            if not ok and s.holders() and not s.power_frozen:
                s.power_frozen = s.holders()
                for h in s.power_frozen: suspend(h['pid'], True)
                s.log(f'GPU training suspended: {msg}')
            elif ok and s.power_frozen:
                for h in s.power_frozen: suspend(h['pid'], False)
                s.power_frozen = []; s.log(f'GPU training resumed: {msg}')
        for h in s.power_frozen: nl.heartbeat(str(R), 'gpu_train', h['pid'])
        t = s.temp()
        s.bad_temp = 0 if t is not None else s.bad_temp + 1
        hot = (t is not None and t >= ABORT_C) or s.bad_temp >= 3
        holders = s.holders()
        if hot and holders:
            for h in holders: kill(h['pid'])
            s.st['gpu_strikes'] += 1; s.suspended = []; s.log(f'GPU {t} C: killed GPU lease holders (strike {s.st["gpu_strikes"]})'); s.save()
        elif t is not None and t >= WARN_C and holders and not s.suspended:
            s.suspended = holders
            for h in holders: suspend(h['pid'], True)
            s.log(f'GPU {t:.0f} C: suspended GPU lease holders')
        elif s.suspended and t is not None and t < RESUME_C:
            for h in s.suspended: suspend(h['pid'], False)
            s.suspended = []; s.log(f'GPU {t:.0f} C: resumed')
        for h in s.suspended: nl.heartbeat(str(R), 'gpu_train', h['pid'])    # a frozen holder cannot refresh its own lease
        return t
    def step(s):
        t = s.guard_gpu()
        if time.time() - s.last_whea > 60:
            s.last_whea = time.time()
            if s.whea(s.started):
                for i in list(s.procs): s.stop_job(i, 'WHEA')
                s.halt('WHEA hardware error')
        disk, ram = s.disk(), s.ram()
        if disk < DISK_HALT_GB and not s.st['halted']:
            for i in list(s.procs): s.stop_job(i, 'disk')
            s.halt(f'free disk {disk:.1f} GB < {DISK_HALT_GB} GB')
        jobs = {j['id']: j for j in s.jobs()}
        dt_step = max(0.0, time.time() - s.last_step); s.last_step = time.time()
        for i, (p, pid) in list(s.procs.items()):
            j = jobs.get(i, {}); x = s.job_state(i)
            rc = p.poll() if p else (None if alive(pid, Path(x['rcfile']).name) else s.rc_of(x))
            if rc is not None: s.procs.pop(i); s.finish(i, rc)
            else: s.supervise(i, j, x, pid, dt_step)
        if not s.st['halted'] and not (s.Q / 'STOP').exists():
            for i, j in jobs.items():
                x = s.job_state(i)
                if len(s.procs) >= MAX_RUNNING: break
                if x['status'] != 'queued' or i in s.procs: continue
                why = dependency_problem(j.get('needs', []), jobs, s.st['jobs'])
                if why != x.get('dependency'):
                    x['dependency'] = why; s.log(f'{i}: {why or "dependencies can be met again"}'); s.save()
                if any(s.job_state(n)['status'] != 'done' for n in j.get('needs', [])): continue
                if ram < RAM_GB or s.commit() < j.get('commit_gb', 4) or (j.get('writes_data') and disk < DISK_DATA_GB) or (j.get('gpu') and (s.st['gpu_strikes'] >= 2 or s.suspended or (Path(R) / 'auto/GPU_SAFETY_PAUSE.json').exists())): continue
                if j.get('gpu'):
                    ok, msg = n7_power.check()
                    if not ok:
                        if x.get('blocked') != msg: x['blocked'] = msg; s.log(f'{i}: not started, {msg}'); s.save()
                        continue
                s.start(j)
        return t, disk, ram
    def status(s, t, disk, ram):
        rows = [f"| {j['id']} | {s.job_state(j['id'])['status']} | {s.job_state(j['id'])['tries']} | {s.job_state(j['id']).get('started', '')} | {s.job_state(j['id']).get('rc', '')} |" for j in s.jobs()]
        rows += [f"BLOCKED {j['id']}: {s.job_state(j['id'])['dependency']}" for j in s.jobs() if s.job_state(j['id']).get('dependency') and s.job_state(j['id'])['status'] == 'queued']
        (s.Q / 'STATUS.md').write_text('\n'.join([f"# Autopilot {time.strftime('%F %T')}", '', f"halted: {s.st['halted'] or 'no'} | GPU {t} C, strikes {s.st['gpu_strikes']}, suspended {bool(s.suspended)} | disk {disk:.0f} GB | RAM {ram:.1f} GB", '',
                                                 '| job | status | tries | started | rc |', '|---|---|---:|---|---|'] + rows), encoding='utf-8')

def main():
    ctypes.windll.kernel32.SetErrorMode(0x8003)   # no error dialogs (nobody there to click them); inherited by all child processes
    Q = Path(sys.argv[2]) if sys.argv[1:2] == ['--root'] else R / 'autopilot'
    lock = Q / 'autopilot.pid'; Q.mkdir(exist_ok=True)
    try:
        old = int(lock.read_text())
        if old != os.getpid() and alive(old, Path(__file__).name): print('already running'); return 0
    except Exception: pass
    lock.write_text(str(os.getpid()))
    subprocess.Popen([sys.executable, str(Path(__file__).with_name('n7_resources.py'))], creationflags=NOWIN)   # single instance by its own lock
    p = Pilot(Q); p.log(f'start pid {os.getpid()}'); p.recover(); last = 0.0
    while True:
        try:
            v = p.step()
            if time.time() - last > 60: p.status(*v); last = time.time()
        except Exception as e: p.log(f'ERROR {e!r}'); time.sleep(30)
        if (Q / 'EXIT').exists(): p.log('exit requested'); return 0
        time.sleep(5)
if __name__ == '__main__': sys.exit(wrap(sys.argv[2], sys.argv[3:]) if sys.argv[1:2] == ['--wrap'] else main())
