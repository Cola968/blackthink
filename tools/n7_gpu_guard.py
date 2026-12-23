#!/usr/bin/env python3
"""Local GPU safety guard (owner 2026-12-22), independent of any chat session. Active while <root>/auto/GPU_GUARD.json exists.
Before every training: no safety latch, valid readings, power limit <= 100 W, temperature < 70 C, fan <= 38 %, SM clock <= 900 MHz
checked under load. During training, every 2 s: fan > 38 % for 10 s, temperature >= 70 C, clock or limit violation, or a failed
reading -> pause: trainer suspended and ended (resumes from its checkpoint), latch written, NO restart until the owner removes it.
Fan above 35 % or 66 C: the trainer is held for 1 s out of 2 (load reduction only; no clock, power or fan settings are touched).
usage: --status | --selftest | --attach PID (watch an already running training process)"""
import ctypes, json, os, subprocess, sys, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); ROOT = W / 'gen2-run'
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe')
NOWIN = 0x08000000; SUSPENDED = 0x4; BELOW = 0x4000
CPUS = 0x55                                  # four logical CPUs on four cores, inherited by all children of the trainer
MAX_SM, MAX_W, MAX_TEMP, MAX_FAN, FAN_SAMPLES, SOFT_FAN, SOFT_TEMP, PERIOD = 900, 100, 70, 38, 5, 35, 66, 2.0
PAUSED_RC = 75
# Owner 2026-12-23: GPU day operation. Valid only while <root>/auto/GPU_PROFILE.json says day and has not expired;
# otherwise the night values above apply unchanged. No fan rule by day: the owner's own fan curve does the cooling.
DAY = dict(max_sm=100000, max_w=100, max_temp=82, max_fan=101, soft_fan=101, soft_temp=78, warn_temp=75, cpus=0xFFFF)


def profile(root=ROOT):
    night = dict(name='night', max_sm=MAX_SM, max_w=MAX_W, max_temp=MAX_TEMP, max_fan=MAX_FAN, soft_fan=SOFT_FAN, soft_temp=SOFT_TEMP,
                 warn_temp=SOFT_TEMP, cpus=CPUS)
    try:
        p = json.loads((Path(root) / 'auto/GPU_PROFILE.json').read_text())
        if p.get('profile') == 'day' and time.strftime('%Y-%m-%dT%H:%M') < p['until']:
            return dict(DAY, name='day')
    except (OSError, ValueError, KeyError):
        pass
    return night

k32 = ctypes.windll.kernel32; ntdll = ctypes.windll.ntdll
k32.CreateJobObjectW.restype = ctypes.c_void_p; k32.OpenProcess.restype = ctypes.c_void_p
LOAD = "import torch,time\nx=torch.randn(4096,4096,device='cuda')\nt=time.time()\nwhile time.time()-t<60:\n    y=x@x\n    torch.cuda.synchronize()\n"

def cfg(root): return Path(root) / 'auto/GPU_GUARD.json'
def latch_file(root): return Path(root) / 'auto/GPU_SAFETY_PAUSE.json'
def marker(root): return Path(root) / 'auto/GPU_GUARD_RUNNING.json'
def required(root=ROOT): return cfg(root).exists()

def log(root, m):
    d = Path(root) / 'n7/gpu-guard'; d.mkdir(parents=True, exist_ok=True)
    with open(d / 'guard.log', 'a', encoding='utf-8') as f: f.write(time.strftime('%F %T ') + m + '\n')

def latch(root, reason):
    if not latch_file(root).exists(): latch_file(root).write_text(json.dumps(dict(time=time.strftime('%F %T'), reason=reason, release='only the owner: delete this file')), encoding='utf-8')
    log(root, f'SAFETY PAUSE: {reason} (no restart until {latch_file(root).name} is removed by the owner)')

def stale_marker(root):
    """a guard that died without cleaning up (crash, kill, reboot) counts as a safety pause"""
    from n6_leases import pid_alive
    try: pid = json.loads(marker(root).read_text())['pid']
    except FileNotFoundError: return False
    except Exception: return True
    return pid != os.getpid() and not pid_alive(pid)

def gate(root=ROOT, env=None):
    """(ok, message) asked by the lease manager before it grants gpu_train"""
    if not required(root): return True, 'no gpu guard requirement'
    if stale_marker(root): latch(root, 'the previous monitor ended unexpectedly'); marker(root).unlink(missing_ok=True)
    if latch_file(root).exists(): return False, 'GPU safety pause is set, waiting for the owner'
    if (os.environ if env is None else env).get('BT_GPU_GUARD') != '1': return False, 'gpu training only through the guard (n7_leased.py)'
    return True, 'guard ok'

def sample():
    """one GPU reading, or None if it cannot be trusted"""
    try:
        s = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,fan.speed,power.draw,power.limit,clocks.sm', '--format=csv,noheader,nounits'],
                           capture_output=True, text=True, timeout=4, creationflags=NOWIN).stdout
        v = [float(x) for x in s.strip().split(',')]
        return dict(zip(('temp', 'fan', 'watt', 'limit', 'sm'), v)) if len(v) == 5 else None
    except Exception:
        return None

def trigger(s, fan_run, max_temp=None, prof=None):
    prof = prof or profile()
    max_temp = prof['max_temp'] if max_temp is None else max_temp
    if s is None: return 'monitoring failed (no valid GPU reading)'
    if s['temp'] >= max_temp: return f"temperature {s['temp']:.0f} C"
    if fan_run >= FAN_SAMPLES: return f"fan above {prof['max_fan']} % for 10 s (now {s['fan']:.0f} %)"
    if s['sm'] > prof['max_sm']: return f"SM clock {s['sm']:.0f} MHz above {prof['max_sm']}"
    if s['limit'] > prof['max_w'] + 0.5: return f"power limit {s['limit']:.0f} W above {prof['max_w']}"
    return None

class Job:
    """kill-on-close job object with a four-CPU affinity: if the guard dies, the trainer dies with it"""
    def __init__(self, cpus=CPUS):
        class BASIC(ctypes.Structure):
            _fields_ = [('pt', ctypes.c_int64), ('jt', ctypes.c_int64), ('flags', ctypes.c_uint32), ('mn', ctypes.c_size_t), ('mx', ctypes.c_size_t),
                        ('active', ctypes.c_uint32), ('affinity', ctypes.c_size_t), ('prio', ctypes.c_uint32), ('sched', ctypes.c_uint32)]
        class EXT(ctypes.Structure):
            _fields_ = [('basic', BASIC), ('io', ctypes.c_uint64 * 6), ('pm', ctypes.c_size_t), ('jm', ctypes.c_size_t), ('ppm', ctypes.c_size_t), ('pjm', ctypes.c_size_t)]
        self.h = ctypes.c_void_p(k32.CreateJobObjectW(None, None))
        e = EXT(); e.basic.flags = 0x2000 | 0x10; e.basic.affinity = cpus & ((1 << os.cpu_count()) - 1)
        if not k32.SetInformationJobObject(self.h, 9, ctypes.byref(e), ctypes.sizeof(e)): raise OSError('job object limits not set')
    def start(self, cmd, out):
        p = subprocess.Popen(cmd, stdout=out, stderr=out, creationflags=SUSPENDED | BELOW | NOWIN)
        if not k32.AssignProcessToJobObject(self.h, ctypes.c_void_p(int(p._handle))): p.kill(); raise OSError('cannot assign the trainer to the job')
        ntdll.NtResumeProcess(ctypes.c_void_p(int(p._handle)))
        return p
    def pids(self):
        class LIST(ctypes.Structure): _fields_ = [('n', ctypes.c_uint32), ('m', ctypes.c_uint32), ('p', ctypes.c_size_t * 64)]
        x = LIST(); k32.QueryInformationJobObject(self.h, 3, ctypes.byref(x), ctypes.sizeof(x), None)
        return [int(x.p[i]) for i in range(x.m)]
    def each(self, fn):
        for pid in self.pids():
            h = k32.OpenProcess(0x0800, False, pid)
            if h: fn(ctypes.c_void_p(h)); k32.CloseHandle(ctypes.c_void_p(h))
    def kill(self): k32.TerminateJobObject(self.h, PAUSED_RC)
    def close(self): k32.CloseHandle(self.h)

def watch(cmd, root, out=None, seconds=None, max_temp=None, sampler=sample, period=PERIOD):
    """run cmd under supervision; returns (pause reason or None, return code, peaks)"""
    prof = profile(root); job = Job(prof['cpus']); peaks = dict(temp=0, fan=0, watt=0, sm=0); fan_run = 0; reason = None; t0 = time.time(); held = 0; warned = False
    tick = [time.time()]; done = threading.Event()
    def deadman():   # the loop itself hangs: stop the GPU work
        while not done.wait(1):
            if time.time() - tick[0] > 10: latch(root, 'monitor loop hung'); job.kill(); return
    threading.Thread(target=deadman, daemon=True).start()
    p = job.start(cmd, out if out is not None else sys.stdout)
    try:
        nxt = time.time()
        while p.poll() is None:
            tick[0] = time.time(); s = sampler()
            if s:
                fan_run = fan_run + 1 if s['fan'] > prof['max_fan'] else 0
                for k in peaks: peaks[k] = max(peaks[k], s[k])
                if s['temp'] >= prof['warn_temp'] and not warned: warned = True; log(root, f"WARNING: temperature {s['temp']:.0f} C (target below {prof['warn_temp']} C)")
            reason = trigger(s, fan_run, max_temp, prof)
            if reason:
                job.each(ntdll.NtSuspendProcess); latch(root, reason); job.kill(); break
            if seconds and time.time() - t0 >= seconds: job.kill(); break
            if not seconds and (s['fan'] > prof['soft_fan'] or s['temp'] >= prof['soft_temp']):
                held += 1; job.each(ntdll.NtSuspendProcess); time.sleep(period / 2); job.each(ntdll.NtResumeProcess)
            nxt = max(nxt + period, time.time()); time.sleep(max(0, nxt - time.time()))
        rc = p.wait(timeout=60)
    finally:
        done.set(); job.close()
    if held: log(root, f"load reduced {held} times ({prof['name']} profile: >= {prof['soft_temp']} C or fan > {prof['soft_fan']} %)")
    return reason, rc, peaks

def precheck(root):
    """(ok, message): every limit, verified before the training starts"""
    s = sample()
    if s is None: return False, 'no valid GPU reading'
    import n7_power
    ok, msg = n7_power.check()
    if not ok: return False, msg
    prof = profile(root)
    bad = trigger(s, 0, prof=prof) or (f"fan already at {s['fan']:.0f} %" if s['fan'] > prof['max_fan'] else None)
    if bad: return False, bad
    reason, _, peaks = watch([PY, '-c', LOAD], root, out=subprocess.DEVNULL, seconds=12)
    if reason: return False, reason
    if peaks['sm'] < 300: return False, f'clock check gave no load (peak {peaks["sm"]:.0f} MHz)'
    return True, f"{prof['name']} profile; limit {s['limit']:.0f} W; under load SM max {peaks['sm']:.0f} MHz, {peaks['temp']:.0f} C, fan {peaks['fan']:.0f} %"

def supervise(cmd, root=ROOT, max_temp=None):
    """precheck + supervised training; returns the trainer's code or 75 (safety pause)"""
    marker(root).write_text(json.dumps(dict(pid=os.getpid(), time=time.strftime('%F %T'))))
    try:
        ok, msg = precheck(root); log(root, f'precheck: {"ok" if ok else "FAILED"} - {msg}'); print(f'gpu guard precheck: {msg}', flush=True)
        if not ok: latch(root, f'precheck failed: {msg}'); return PAUSED_RC
        reason, rc, peaks = watch(cmd, root, max_temp=max_temp)
        log(root, f'training ended rc={rc} peaks {peaks}' + (f' paused: {reason}' if reason else ''))
        return PAUSED_RC if reason else rc
    finally:
        marker(root).unlink(missing_ok=True)

def attach(pid, root=ROOT):
    """watch a training that was started before the guard existed; same limits, the process tree is ended on a violation"""
    from n6_leases import pid_alive
    fan_run = 0; peaks = dict(temp=0, fan=0); log(root, f'attached to pid {pid}')
    while pid_alive(pid):
        s = sample()
        if s:
            fan_run = fan_run + 1 if s['fan'] > MAX_FAN else 0
            for k in peaks: peaks[k] = max(peaks[k], s[k])
        reason = trigger(s, fan_run)
        if reason: subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True, creationflags=NOWIN); latch(root, reason); return
        time.sleep(PERIOD)
    log(root, f'attached pid {pid} ended without violation, peaks {peaks}')

def selftest(lease=True):
    """real GPU test on a separate test root (the real latch is not touched): precheck with real limits, then an induced pause"""
    from n6_leases import Lease, pid_alive
    d = ROOT / 'n7/gpu-guard/selftest'; (d / 'auto').mkdir(parents=True, exist_ok=True); latch_file(d).unlink(missing_ok=True); cfg(d).write_text('{}')
    os.environ['BT_GPU_GUARD'] = '1'
    import contextlib
    with (Lease(str(ROOT), 'gpu_train', units=2, owner='claude-guard-selftest', note='guard acceptance test', max_hold=600, timeout=3600) if lease else contextlib.nullcontext()):
        res = {}
        ok, msg = precheck(d); res['real precheck'] = (ok, msg)
        threshold = 30   # below any real reading: the pause must fire on the first sample of a running load
        probe = d / 'affinity.txt'; probe.unlink(missing_ok=True)
        child = ("import ctypes,sys\nk=ctypes.windll.kernel32\nk.GetCurrentProcess.restype=ctypes.c_void_p\na=ctypes.c_size_t();b=ctypes.c_size_t()\n"
                 "k.GetProcessAffinityMask(ctypes.c_void_p(k.GetCurrentProcess()),ctypes.byref(a),ctypes.byref(b))\nopen(sys.argv[1],'w').write(str(bin(a.value).count('1')))\n")
        watch([PY, '-c', child, str(probe)], d, out=subprocess.DEVNULL); res['cpu limit'] = (probe.read_text() == '4', f'child sees {probe.read_text()} logical CPUs')
        t0 = time.time(); reason, rc, _ = watch([PY, '-c', LOAD], d, out=subprocess.DEVNULL, max_temp=threshold)
        res['induced pause'] = (bool(reason) and rc == PAUSED_RC and latch_file(d).exists(), f'{reason} after {time.time() - t0:.0f} s, rc {rc}, test latch written')
        res['no restart while latched'] = (not gate(d)[0], gate(d)[1])
    for k, (ok, m) in res.items(): log(ROOT, f'selftest {"PASS" if ok else "FAIL"} {k}: {m}')
    log(ROOT, 'selftest ' + ('PASSED' if all(ok for ok, _ in res.values()) else 'FAILED'))
    latch_file(d).unlink(missing_ok=True)
    return all(ok for ok, _ in res.values())

if __name__ == '__main__':
    if '--attach' in sys.argv: attach(int(sys.argv[sys.argv.index('--attach') + 1]))
    elif '--selftest' in sys.argv: selftest()
    else: print(dict(required=required(), latch=latch_file(ROOT).exists(), sample=sample()))
