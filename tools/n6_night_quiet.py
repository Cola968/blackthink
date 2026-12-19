"""Quiet-night governor (owner order 2026-12-19, valid only until auto/night_quiet.json 'valid_until').

Replaces the all-stop quiet phase by a LOW-NOISE working mode: CPU cap via process affinity (hard limit, inherited by all children of the orchestrator),
selfplay with few workers (the scheduler writes auto/config.json), GPU training only duty-cycled (auto/train_duty.json, read by nnue_train.py), no time-control
stages (orchestrator waits while auto/NIGHT_QUIET exists), monitoring of CPU load, GPU temperature / power / fan and automatic fallback to the old quiet
phase (<=25 % CPU through a 4-thread mask, no GPU training).  It never kills anything, never touches BIOS/voltages/fan curves/power limits and never
touches processes outside the orchestrator's process tree.

Usage: n6_night_quiet.py --root <gen2-run> [--once] [--force-until 'YYYY-MM-DD HH:MM'] [--dry-run]
  --force-until: run the profile (as in the night) until that time, for the owner's listening test before 22:00."""
import argparse, collections, ctypes, ctypes.wintypes as wt, datetime as dt, json, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CFG_NAME = 'night_quiet.json'
DEFAULT_CFG = {'valid_until': '2026-12-20 09:00', 'start': '22:00', 'end': '09:00', 'workers': 4, 'conc': 4, 'cpus': [4, 5, 6, 7, 8, 9],
               'max_cpu_pct': 40, 'gpu_training': True, 'gpu_duty': 0.35,
               'gpu_limits': {'temp_c': 66, 'fan_pct': 45, 'power_w': 85}, 'fallback': False}
MIN_CPUS = 4          # the old quiet phase: 4 of 16 logical CPUs = 25 %
MIN_DUTY = 0.15
FALLBACK_CPUS = [4, 5, 6, 7]


def _hm(t): h, m = t.split(':'); return dt.time(int(h), int(m))


def load_cfg(A):
    d = dict(DEFAULT_CFG)
    try: d.update(json.loads((Path(A) / CFG_NAME).read_text(encoding='utf-8-sig')))
    except Exception: return None
    return d


def in_night(now, cfg):
    """Raw night window (22:00-09:00) inside the approved validity."""
    if now >= dt.datetime.strptime(cfg['valid_until'], '%Y-%m-%d %H:%M'): return False
    t = now.time(); return t >= _hm(cfg['start']) or t < _hm(cfg['end'])


def profile_active(now, cfg, force_until=None):
    """True = low-noise working mode applies. False in the day and after fallback; the caller then applies the old rules."""
    if cfg is None or cfg.get('fallback') or cfg.get('enabled') is False: return False
    if force_until is not None and now < force_until: return True
    return in_night(now, cfg)


def mask_of(cpus):
    m = 0
    for c in cpus: m |= 1 << int(c)
    return m


def decide(hist, cfg, st):
    """hist: deque of samples {'cpu','gpu_util','temp','power','fan'} (newest last, one per tick). st: mutable {'cpus': [...], 'duty': x}. Returns list of (action, text).
    Rules (documented, fixed): CPU average of the last 8 samples above max_cpu_pct+3 -> drop 2 CPUs from the mask (min 4), at 4 and still above -> fallback.
    GPU temperature / fan / power over a limit in 8 consecutive samples while the GPU works (util>15 %), or fan rising by >15 points within 12 samples
    -> duty x0.7 (min 0.15); still over at minimum duty for 8 more samples -> fallback."""
    acts = []
    h = list(hist)
    if len(h) >= 8:
        avg = sum(x['cpu'] for x in h[-8:]) / 8
        if avg > cfg['max_cpu_pct'] + 3:
            if len(st['cpus']) > MIN_CPUS:
                st['cpus'] = st['cpus'][:-2]; hist.clear(); acts.append(('cpu_shrink', f'CPU average {avg:.0f} % > {cfg["max_cpu_pct"] + 3} % -> mask now {st["cpus"]}'))
            else: acts.append(('fallback', f'CPU average {avg:.0f} % at the minimum mask'))
    lim = cfg['gpu_limits']
    if len(h) >= 8 and all(x['gpu_util'] > 15 for x in h[-8:]):
        over = [(x['temp'] > lim['temp_c']) or (x['fan'] > lim['fan_pct']) or (x['power'] > lim['power_w']) for x in h[-8:]]
        rising = len(h) >= 12 and h[-1]['fan'] - h[-12]['fan'] > 15
        if all(over) or rising:
            why = f'temp {h[-1]["temp"]:.0f} C fan {h[-1]["fan"]:.0f} % power {h[-1]["power"]:.0f} W' + (' (fan rising)' if rising else '')
            if st['duty'] > MIN_DUTY + 1e-9:
                st['duty'] = max(MIN_DUTY, round(st['duty'] * 0.7, 3)); hist.clear(); acts.append(('duty_down', f'{why} -> duty {st["duty"]}'))
            else: acts.append(('fallback', f'GPU limits exceeded at minimum duty: {why}'))
    return acts


# ---------- Windows helpers (ctypes; no psutil in the venv) ----------
_k32 = ctypes.WinDLL('kernel32', use_last_error=True) if os.name == 'nt' else None
PROCESS_QUERY_LIMITED, PROCESS_SET_INFORMATION, PROCESS_QUERY_INFORMATION = 0x1000, 0x0200, 0x0400


class _PE32(ctypes.Structure):
    _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ProcessID', wt.DWORD), ('th32DefaultHeapID', ctypes.c_void_p), ('th32ModuleID', wt.DWORD),
                ('cntThreads', wt.DWORD), ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wt.DWORD), ('szExeFile', ctypes.c_wchar * 260)]


def process_table():
    """{pid: (ppid, exe)} from a toolhelp snapshot."""
    k = _k32; k.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k.CreateToolhelp32Snapshot(0x2, 0); out = {}
    pe = _PE32(); pe.dwSize = ctypes.sizeof(_PE32)
    ok = k.Process32FirstW(snap, ctypes.byref(pe))
    while ok:
        out[pe.th32ProcessID] = (pe.th32ParentProcessID, pe.szExeFile); ok = k.Process32NextW(snap, ctypes.byref(pe))
    k.CloseHandle(snap); return out


def descendants(root_pid, table=None):
    t = table or process_table(); kids = collections.defaultdict(list)
    for p, (pp, _) in t.items(): kids[pp].append(p)
    res, q = [], [root_pid]
    while q:
        n = q.pop()
        for c in kids.get(n, []):
            if c not in res and c != root_pid: res.append(c); q.append(c)
    return res


def get_affinity(pid):
    k = _k32; k.OpenProcess.restype = wt.HANDLE
    h = k.OpenProcess(PROCESS_QUERY_LIMITED, False, pid)
    if not h: return None
    pm, sm = ctypes.c_size_t(), ctypes.c_size_t()
    ok = k.GetProcessAffinityMask(h, ctypes.byref(pm), ctypes.byref(sm)); k.CloseHandle(h)
    return (pm.value, sm.value) if ok else None


def set_affinity(pid, mask):
    k = _k32; k.OpenProcess.restype = wt.HANDLE
    h = k.OpenProcess(PROCESS_SET_INFORMATION | PROCESS_QUERY_INFORMATION, False, pid)
    if not h: return False
    ok = bool(k.SetProcessAffinityMask(h, ctypes.c_size_t(mask))); k.CloseHandle(h); return ok


class CpuMeter:
    def __init__(s): s.prev = s._read()

    @staticmethod
    def _read():
        i, k, u = (wt.FILETIME(), wt.FILETIME(), wt.FILETIME()); _k32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
        f = lambda x: (x.dwHighDateTime << 32) | x.dwLowDateTime
        return f(i), f(k), f(u)

    def pct(s):
        n = s._read(); di, dk, du = (n[j] - s.prev[j] for j in range(3)); s.prev = n
        tot = dk + du
        return 100.0 * (tot - di) / tot if tot > 0 else 0.0


def gpu_sample():
    try:
        o = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,power.draw,fan.speed,utilization.gpu,clocks.sm', '--format=csv,noheader,nounits'],
                           capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL).stdout.strip().split(',')
        v = [float(x) if x.strip() not in ('[N/A]', '') else 0.0 for x in o]
        return {'temp': v[0], 'power': v[1], 'fan': v[2], 'gpu_util': v[3], 'sm_mhz': v[4]}
    except Exception: return {'temp': 0.0, 'power': 0.0, 'fan': 0.0, 'gpu_util': 0.0, 'sm_mhz': 0.0}


def read_test(A, now):
    """Owner's listening test before 22:00: auto/night_quiet_test.json {"force_until": "YYYY-MM-DD HH:MM", "gpu_training": true|false}. Returns (force_until|None, gpu_override|None)."""
    try:
        d = json.loads((Path(A) / 'night_quiet_test.json').read_text(encoding='utf-8-sig')); f = dt.datetime.strptime(d['force_until'], '%Y-%m-%d %H:%M')
        return (f, d.get('gpu_training')) if now < f else (None, None)
    except Exception: return None, None


def tc_lease_held(root):
    d = Path(root) / 'leases'
    try: return any(p.name.startswith('cpu_tc.') for p in d.iterdir())
    except OSError: return False


def orch_pid(A):
    try: return int((Path(A) / 'orch.lock' / 'pid.txt').read_text())
    except Exception: return None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--once', action='store_true')
    ap.add_argument('--force-until'); ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--tick', type=float, default=15.0); a = ap.parse_args()
    R = Path(a.root); A = R / 'auto'; logf = A / 'night-quiet.log'; csvf = A / 'night-quiet.csv'
    force = None
    from n6_gen2_auto import take_lock, release_lock
    lock = A / ('night_quiet.dry.lock' if a.dry_run else 'night_quiet.lock')
    if not take_lock(lock): print('governor already running'); return
    import atexit; atexit.register(lambda: release_lock(lock))
    def L(m): logf.open('a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')
    L(f'night-quiet governor start pid {os.getpid()} dry={a.dry_run} force_until={force}')
    cpu = CpuMeter(); hist = collections.deque(maxlen=64); st = {'cpus': None, 'duty': None}; was = False; last_deferral = 0
    FULL = (1 << (os.cpu_count() or 16)) - 1
    while True:
        now = dt.datetime.now(); cfg = load_cfg(A)
        tf, tg = read_test(A, now); force = tf or (dt.datetime.strptime(a.force_until, '%Y-%m-%d %H:%M') if a.force_until else None)
        if cfg is not None and force is not None and now < force and tg is not None: cfg['gpu_training'] = bool(tg)
        active = profile_active(now, cfg, force)
        night_raw = cfg is not None and in_night(now, cfg)
        pid = orch_pid(A); tree = ([pid] + descendants(pid)) if pid else []
        if active:
            if not was or st['cpus'] is None:
                st['cpus'] = list(cfg['cpus']); st['duty'] = float(cfg['gpu_duty']); L(f'PROFILE ON: cpus {st["cpus"]} (max {len(st["cpus"])}/16 = {100 * len(st["cpus"]) // 16} %), workers {cfg["workers"]}, duty {st["duty"]}, limits {cfg["gpu_limits"]}')
                was = True
            until = (force if (force and now < force) else dt.datetime.strptime(cfg['valid_until'], '%Y-%m-%d %H:%M'))
            if not a.dry_run:
                (A / 'NIGHT_QUIET').write_text(json.dumps({'since': now.strftime('%Y-%m-%d %H:%M:%S'), 'until': until.strftime('%Y-%m-%d %H:%M'), 'gpu_training': bool(cfg['gpu_training']),
                                                           'duty': st['duty'], 'workers': cfg['workers'], 'conc': cfg['conc']}))
                (A / 'train_duty.json').write_text(json.dumps({'duty': st['duty'] if cfg['gpu_training'] else 0.0, 'valid_until': until.timestamp()}))
            if tc_lease_held(R):
                if time.time() - last_deferral > 300: L('time-control lease held: affinity limit deferred (no change to a running TC test; none starts after the cutoff)'); last_deferral = time.time()
            elif not a.dry_run:
                m = mask_of(st['cpus']); n = 0
                for p in tree:
                    g = get_affinity(p)
                    if g is not None and g[0] != m and set_affinity(p, m): n += 1
                if n: L(f'affinity mask 0x{m:X} applied to {n} process(es) of the orchestrator tree')
        if not active and was:  # profile ended (09:00 / test end) or fallback
            fb = cfg is not None and cfg.get('fallback')
            if not a.dry_run:
                for f in ('NIGHT_QUIET', 'train_duty.json'): (A / f).unlink(missing_ok=True)
                m = mask_of(FALLBACK_CPUS) if (fb and night_raw) else FULL
                for p in tree: set_affinity(p, m)
            L(f'PROFILE OFF ({"fallback to the old quiet phase: 4 CPUs, no GPU training" if fb else "end of validity / window"}); affinity -> {"0xF0" if fb else "all CPUs"}'); was = False
        if not active and not was and cfg is not None and cfg.get('fallback') and night_raw and not a.dry_run:  # keep the old quiet cap during the rest of the night
            m = mask_of(FALLBACK_CPUS)
            for p in tree:
                g = get_affinity(p)
                if g is not None and g[0] != m: set_affinity(p, m)
        s = gpu_sample(); s['cpu'] = cpu.pct(); s['t'] = now.strftime('%H:%M:%S'); s['active'] = int(active); s['mask'] = len(st['cpus'] or []); s['duty'] = st['duty'] or 0
        hist.append(s)
        if active or night_raw or force:
            new = not csvf.exists()
            with csvf.open('a', encoding='utf-8') as f:
                if new: f.write('time,active,cpu_pct,cpus_in_mask,gpu_util,gpu_temp,gpu_power_w,gpu_fan_pct,gpu_sm_mhz,duty\n')
                f.write(f"{s['t']},{s['active']},{s['cpu']:.0f},{s['mask']},{s['gpu_util']:.0f},{s['temp']:.0f},{s['power']:.0f},{s['fan']:.0f},{s['sm_mhz']:.0f},{s['duty']}\n")
        if active:
            for act, txt in decide(hist, cfg, st):
                L(f'{act.upper()}: {txt}')
                if act == 'fallback' and not a.dry_run:
                    c = json.loads((A / CFG_NAME).read_text(encoding='utf-8-sig')); c['fallback'] = True; c['fallback_reason'] = txt; c['fallback_time'] = now.strftime('%Y-%m-%d %H:%M:%S')
                    (A / CFG_NAME).write_text(json.dumps(c, indent=1)); L('FALLBACK set in night_quiet.json: scheduler returns to the old quiet phase (PAUSE, no GPU training, <=25 % CPU)')
        if a.once: print('active' if active else 'inactive', st); return
        time.sleep(a.tick)


if __name__ == '__main__': main()
