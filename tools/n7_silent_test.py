#!/usr/bin/env python3
"""Owner 2026-12-22: supervised silent test (DataForge A, then B if A took <= 15 min), then continue the night run.
Limits: SM clock <= 900 MHz (checked under load before training), power limit <= 100 W, 4 logical CPUs, fan > 50 % for 10 s
or temperature >= 75 C or a failed reading -> pause (trainer suspended, then ended; resumes from the last checkpoint).
Nothing is set on the GPU here (no clock, power or fan changes)."""
import ctypes, datetime as dt, json, os, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work')
R = W / 'gen2-run'; D = R / 'n7/silent-test'; DF = R / 'n7/dataforge'
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); PYW = str(W / 'pytorch-v05-cu132/Scripts/pythonw.exe')
NOWIN = 0x08000000; SUSPENDED = 0x4; BELOW = 0x4000; DETACHED = 0x00000008 | 0x00000200
CPUS = 0x55          # four logical CPUs on four different cores, inherited by every child of the trainer
MAX_SM, MAX_TEMP, MAX_FAN, FAN_SAMPLES = 900, 75, 50, 5
k32 = ctypes.windll.kernel32; ntdll = ctypes.windll.ntdll
k32.CreateJobObjectW.restype = ctypes.c_void_p

def L(m):
    with open(D / 'run.log', 'a', encoding='utf-8') as f: f.write(time.strftime('%F %T ') + m + '\n')

def sample():
    """one GPU reading, or None if it cannot be trusted"""
    try:
        s = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,fan.speed,power.draw,power.limit,clocks.sm,utilization.gpu,memory.used',
                            '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=4, creationflags=NOWIN).stdout
        v = [float(x) for x in s.strip().split(',')]
        return dict(zip(('temp', 'fan', 'watt', 'limit', 'sm', 'util', 'vram'), v)) if len(v) == 7 else None
    except Exception:
        return None

def trigger(s, fan_run):
    if s is None: return 'monitoring failed (no valid GPU reading)'
    if s['temp'] >= MAX_TEMP: return f"temperature {s['temp']:.0f} C"
    if fan_run >= FAN_SAMPLES: return f"fan above {MAX_FAN} % for {2 * FAN_SAMPLES} s (now {s['fan']:.0f} %)"
    if s['sm'] > MAX_SM: return f"SM clock {s['sm']:.0f} MHz above {MAX_SM}"
    if s['limit'] > 100.5: return f"power limit {s['limit']:.0f} W"
    return None

class Job:
    """kill-on-close job object: if this monitor dies, the trainer dies with it (no unmonitored GPU training)"""
    def __init__(self):
        class BASIC(ctypes.Structure):
            _fields_ = [('pt', ctypes.c_int64), ('jt', ctypes.c_int64), ('flags', ctypes.c_uint32), ('mn', ctypes.c_size_t), ('mx', ctypes.c_size_t),
                        ('active', ctypes.c_uint32), ('affinity', ctypes.c_size_t), ('prio', ctypes.c_uint32), ('sched', ctypes.c_uint32)]
        class EXT(ctypes.Structure):
            _fields_ = [('basic', BASIC), ('io', ctypes.c_uint64 * 6), ('pm', ctypes.c_size_t), ('jm', ctypes.c_size_t), ('ppm', ctypes.c_size_t), ('pjm', ctypes.c_size_t)]
        self.h = ctypes.c_void_p(k32.CreateJobObjectW(None, None))
        e = EXT(); e.basic.flags = 0x2000 | 0x10; e.basic.affinity = CPUS     # KILL_ON_JOB_CLOSE | AFFINITY
        if not k32.SetInformationJobObject(self.h, 9, ctypes.byref(e), ctypes.sizeof(e)): raise OSError('job object limits not set')
    def start(self, cmd, out):
        p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, cwd=str(W), creationflags=SUSPENDED | BELOW | NOWIN)
        if not k32.AssignProcessToJobObject(self.h, ctypes.c_void_p(int(p._handle))): p.kill(); raise OSError('cannot assign the trainer to the job')
        ntdll.NtResumeProcess(ctypes.c_void_p(int(p._handle)))
        return p
    def pids(self):
        class LIST(ctypes.Structure): _fields_ = [('n', ctypes.c_uint32), ('m', ctypes.c_uint32), ('p', ctypes.c_size_t * 64)]
        x = LIST(); k32.QueryInformationJobObject(self.h, 3, ctypes.byref(x), ctypes.sizeof(x), None)
        return [int(x.p[i]) for i in range(x.m)]
    def suspend(self):
        for pid in self.pids():
            h = k32.OpenProcess(0x0800, False, pid)
            if h: ntdll.NtSuspendProcess(ctypes.c_void_p(h)); k32.CloseHandle(ctypes.c_void_p(h))
    def kill(self): k32.TerminateJobObject(self.h, 7)

def last_metric(out):
    try:
        for line in reversed((out / 'metrics.jsonl').read_text().splitlines()[-20:]):
            x = json.loads(line)
            if 'elapsed_s' in x and 'step' in x: return x
    except Exception: pass
    return {}

def watch(tag, cmd, out=None, seconds=None):
    """run cmd in a job while sampling every 2 s; returns (reason or None, return code, duration, peaks)"""
    job = Job(); peaks = dict(temp=0, fan=0, watt=0, sm=0); fan_run = 0; reason = None; t0 = time.time(); prev = None; rate = ''
    csv = D / 'samples.csv'
    if not csv.exists(): csv.write_text('time,run,temp_c,fan_pct,power_w,limit_w,sm_mhz,util_pct,vram_mib,step,epoch,steps_per_s\n')
    with open(D / f'{tag}.log', 'a') as log:
        p = job.start(cmd, log)
        nxt = time.time()
        while p.poll() is None:
            s = sample()
            if s:
                fan_run = fan_run + 1 if s['fan'] > MAX_FAN else 0
                for k in peaks: peaks[k] = max(peaks[k], s[k])
            m = last_metric(out) if out else {}
            if m and prev and m['step'] > prev['step'] and m['elapsed_s'] > prev['elapsed_s']:
                rate = f"{(m['step'] - prev['step']) / (m['elapsed_s'] - prev['elapsed_s']):.1f}"
            if m and (not prev or m['step'] != prev['step']): prev = m
            if s:
                with open(csv, 'a') as f:
                    f.write(f"{time.strftime('%T')},{tag},{s['temp']:.0f},{s['fan']:.0f},{s['watt']:.1f},{s['limit']:.0f},{s['sm']:.0f},{s['util']:.0f},{s['vram']:.0f},{m.get('step', '')},{m.get('epoch', '')},{rate}\n")
            reason = trigger(s, fan_run)
            if reason:
                job.suspend(); L(f'{tag}: PAUSED - {reason}'); time.sleep(2); job.kill(); break
            if seconds and time.time() - t0 >= seconds: job.kill(); break
            nxt += 2; time.sleep(max(0, nxt - time.time()))
        rc = p.wait(timeout=60)
    k32.CloseHandle(job.h)
    return reason, rc, time.time() - t0, peaks

def night_procs():
    q = ("Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { $_.CommandLine -match "
         "'n7_night_keeper\\.py|n7_pipeline\\.py\"? night|sprt\\.py.*gen2-run.pipeline' } | ForEach-Object { \"$($_.ProcessId)|$($_.CommandLine)\" }")
    s = subprocess.run(['powershell', '-NoProfile', '-Command', q], capture_output=True, text=True, timeout=60, creationflags=NOWIN).stdout
    return [(int(a), b) for a, b in (l.split('|', 1) for l in s.splitlines() if '|' in l)]

def stop_night():
    for key in ('n7_night_keeper', 'n7_pipeline', 'sprt.py'):   # keeper first, so it does not restart the runner
        for pid, cmd in night_procs():
            if key in cmd: subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True, creationflags=NOWIN)
    left = night_procs()
    L(f'night run stopped (finished pairs are kept in the state file); left over: {[p for p, _ in left]}')
    return not left

def start_night():
    if night_procs(): L('night run already running'); return
    for args in (['bt-nr\\tools\\n7_pipeline.py', 'night'], ['bt-nr\\tools\\n7_night_keeper.py']):
        p = subprocess.Popen([PYW] + args, cwd=str(W), creationflags=DETACHED, close_fds=True)
        L(f'night run restarted: {args[0]} pid {p.pid}')

def trainer(arm):
    out = DF / f'train-{arm}'
    return out, [PY, str(W / 'bt-nr/tools/n7_leased.py'), 'gpu_train', '2', 'claude-df-silent', '--', PY, '-u', str(W / 'bt-windowA2/tools/nnue_train_fast.py'),
                 '--pack', str(DF / f'arm-{arm}'), '--out', str(out), '--hidden', '512', '--arch', '3', '--bucket-scheme', '1', '--qat', '--epochs', '20',
                 '--batch', '16384', '--lr', '0.0002', '--lr-final-ratio', '0.1', '--wdl-lambda', '0.0', '--save-best', '--save-every-epoch',
                 '--checkpoint-every', '200', '--log-every', '50', '--threads', '3', '--seed', '6', '--device', 'cuda', '--owner-approved-gpu',
                 '--init-checkpoint', str(R / 'h512-n7a-g14m/avg3.pt')]

LOAD = ("import torch,time\nx=torch.randn(4096,4096,device='cuda')\nt=time.time()\n"
        "while time.time()-t<60:\n    y=x@x\n    torch.cuda.synchronize()\n")

def main():
    D.mkdir(parents=True, exist_ok=True)
    try:
        if not stop_night(): L('ABORT: night processes still running, no training started'); return
        reason, rc, dur, peaks = watch('clockcheck', [PY, '-c', LOAD], seconds=12)
        L(f'clock check under load ({dur:.0f} s): peaks {peaks}; ' + (reason or f'ok, SM <= {MAX_SM} MHz'))
        if reason or peaks['sm'] < 300: L('no training started: clock limit not confirmed' if not reason else 'no training started'); return
        for arm in ('A', 'B'):
            out, cmd = trainer(arm)
            L(f'start DataForge {arm}')
            reason, rc, dur, peaks = watch(f'train-{arm}', cmd, out=out)
            L(f'DataForge {arm}: rc={rc} {dur / 60:.1f} min, peaks {peaks}, {"paused: " + reason if reason else "finished" if rc == 0 else "failed"}')
            if reason or rc != 0 or dur > 15 * 60: break
    except Exception as e:
        L(f'ERROR {e!r}')
    finally:
        if dt.datetime.now().time() < dt.time(8, 30) or dt.datetime.now().time() >= dt.time(22, 20): start_night()
        L('silent test done')

if __name__ == '__main__':
    main()
