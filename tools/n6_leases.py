"""Resource leases for the Gen-2 campaign (replaces the single ctl9/RUNNING advisory lock; stdlib only).

Layout under <R>/leases/ :  <kind>.<pid>.json (active lease) | queue/<seq>.<kind>.<pid>.json (FIFO ticket) | state.json | .mx/ (short mutex dir)
Kinds (units = CPU budget out of CAP):
  cpu_tc     units=CAP  -> exclusive with every unit-holding lease (10+0.1 SPRT); singleton
  cpu_fixed  units=n    fixed-node SPRT workers (load independent)
  gpu_train  units=2    GPU training + dataloader cores; singleton (one GPU)
  export     units=1    export/QC;   selfplay units=n;   light units=0 (never blocks, never queued)
Rules: no overwrite of foreign leases (O_EXCL/os.replace on a per-pid name), stale reaping (dead pid or heartbeat older than ttl),
strict FIFO among conflicting tickets, fairness window after a cpu_tc release when other work is waiting, lock ordering gpu_train -> cpu_*
(acquire_many sorts by ORDER), max wait (timeout) and advisory max hold (overdue shown in status; never killed here).
CLI: acquire | release | status | reap | run.  Library: Lease(...) context manager, acquire(), release(), ctl_running(R) shim."""
import argparse, json, os, sys, threading, time, ctypes
from pathlib import Path

ORDER = ['gpu_train', 'export', 'selfplay', 'cpu_fixed', 'cpu_tc', 'light']  # global acquisition order
SINGLETON = {'cpu_tc', 'gpu_train'}
DEFAULT_UNITS = {'gpu_train': 2, 'export': 1, 'cpu_fixed': 1, 'selfplay': 1, 'light': 0}
FAIR_S = 20 * 60
HB_TTL = 120.0


def pid_alive(pid):
    try:
        k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, int(pid))
        if not h: return False
        c = ctypes.c_ulong(); k.GetExitCodeProcess(h, ctypes.byref(c)); k.CloseHandle(h)
        return c.value == 259
    except Exception:
        try: os.kill(int(pid), 0); return True
        except Exception: return False


def cap_default(): return int(os.environ.get('N6_LEASE_CAP') or max(2, os.cpu_count() or 4))
def units_of(kind, units, cap): return cap if kind == 'cpu_tc' else (DEFAULT_UNITS.get(kind, 1) if units is None else int(units))
def _dirs(R): L = Path(R) / 'leases'; (L / 'queue').mkdir(parents=True, exist_ok=True); return L


def _write(p, obj):  # atomic: unique tmp + os.replace
    t = Path(str(p) + f'.{os.getpid()}.{threading.get_ident()}.tmp'); t.write_text(json.dumps(obj)); os.replace(t, p)


def _read(p):
    try: return json.loads(Path(p).read_text())
    except Exception: return None


class _Mutex:  # os.mkdir is atomic; a crashed holder is overridden after 10 s
    def __init__(s, L): s.p = L / '.mx'
    def __enter__(s):
        while True:
            try: os.mkdir(s.p); return s
            except FileExistsError:
                try:
                    if time.time() - s.p.stat().st_mtime > 10: os.rmdir(s.p)
                except OSError: pass
                time.sleep(0.005)
            except OSError: time.sleep(0.01)
    def __exit__(s, *a):
        try: os.rmdir(s.p)
        except OSError: pass


def _state(L): return _read(L / 'state.json') or {}


def _leases(L):
    out = []
    for p in L.glob('*.*.json'):
        if p.name == 'state.json': continue
        d = _read(p)
        if d and 'kind' in d: d['_p'] = p; out.append(d)
    return out


def _tickets(L):
    out = []
    for p in sorted((L / 'queue').glob('*.json')):
        d = _read(p)
        if d and 'kind' in d: d['_p'] = p; out.append(d)
    return sorted(out, key=lambda d: d['seq'])


def _stale(d, now): return (not pid_alive(d['pid'])) or (d.get('hb_ttl', 0) and now - d.get('hb', d['start']) > d['hb_ttl'])


def _reap_locked(L, now):
    gone = []
    for d in _leases(L):
        if _stale(d, now):
            try: d['_p'].unlink()
            except OSError: pass
            gone.append(f"lease {d['kind']}.{d['pid']}")
            if d['kind'] == 'cpu_tc': st = _state(L); st['last_tc_release'] = now; _write(L / 'state.json', st)
    for t in _tickets(L):
        if not pid_alive(t['pid']):
            try: t['_p'].unlink()
            except OSError: pass
            gone.append(f"ticket {t['kind']}.{t['pid']}")
    return gone


def reap(R):
    L = _dirs(R)
    with _Mutex(L): return _reap_locked(L, time.time())


def _conflict(a, b, cap): return (a['kind'] == b['kind'] and a['kind'] in SINGLETON) or a['units'] + b['units'] > cap


def _can_grant(L, me, now, cap, fair_s):
    held = [d for d in _leases(L) if not (d['pid'] == me['pid'] and d['kind'] == me['kind'])]
    if any(_conflict(d, me, cap) for d in held) or sum(d['units'] for d in held) + me['units'] > cap: return False  # singleton clash or CPU budget
    for t in _tickets(L):
        if t['seq'] >= me['seq']: break
        if _conflict(t, me, cap): return False  # strict FIFO among conflicting tickets
    if me['kind'] == 'cpu_tc':  # fairness: other work that queued during/after the last TC lease gets a window of fair_s
        st = _state(L); rel = st.get('last_tc_release', 0)
        if now < rel + fair_s and st.get('other_demand_ts', 0) > st.get('last_tc_grant', 0): return False
    return True


def acquire(R, kind, units=None, timeout=None, pid=None, owner='other', note='', max_hold=None, cap=None, poll=0.5, fair_s=FAIR_S, hb_ttl=None):
    """Returns lease dict or None on timeout. pid defaults to own pid (heartbeat required, see heartbeat()); a foreign pid gives hb_ttl=0."""
    L = _dirs(R); cap = cap or cap_default(); pid = pid or os.getpid(); now = time.time()
    me = dict(kind=kind, pid=pid, owner=owner, units=min(units_of(kind, units, cap), cap), start=now, hb=now, note=note, max_hold=max_hold,
              hb_ttl=(HB_TTL if pid == os.getpid() else 0) if hb_ttl is None else hb_ttl, cap=cap)
    lp = L / f'{kind}.{pid}.json'
    if me['units'] == 0:  # light: never blocks
        _write(lp, me); return me
    with _Mutex(L):
        _reap_locked(L, now)
        me['seq'] = time.time_ns(); tp = L / 'queue' / f"{me['seq']:020d}.{kind}.{pid}.json"; _write(tp, me)
        if kind != 'cpu_tc': st = _state(L); st['other_demand_ts'] = now; _write(L / 'state.json', st)
    end = None if timeout is None else now + timeout
    try:
        while True:
            with _Mutex(L):
                t = time.time(); _reap_locked(L, t)
                if _can_grant(L, me, t, cap, fair_s):
                    me['start'] = me['hb'] = t; _write(lp, me); tp.unlink()
                    if kind == 'cpu_tc': st = _state(L); st['last_tc_grant'] = t; _write(L / 'state.json', st)
                    return me
            if end is not None and time.time() >= end: raise TimeoutError
            time.sleep(poll)
    except TimeoutError: pass
    finally:
        if tp.exists(): tp.unlink()
    return None


def release(R, kind, pid=None):
    L = _dirs(R); pid = pid or os.getpid(); p = L / f'{kind}.{pid}.json'
    with _Mutex(L):
        if not p.exists(): return False
        p.unlink()
        if kind == 'cpu_tc': st = _state(L); st['last_tc_release'] = time.time(); _write(L / 'state.json', st)
    return True


def heartbeat(R, kind, pid=None):
    p = _dirs(R) / f'{kind}.{pid or os.getpid()}.json'; d = _read(p)
    if d: d['hb'] = time.time(); _write(p, d)


class Lease:
    """with Lease(R,'cpu_tc',owner='queue5'): ...   (heartbeat thread keeps the lease fresh; releases on exit/exception)"""
    def __init__(s, R, kind, **kw): s.R, s.kind, s.kw, s.lease = R, kind, kw, None; s._stop = threading.Event()
    def __enter__(s):
        s.lease = acquire(s.R, s.kind, **s.kw)
        if s.lease is None: raise TimeoutError(f'lease {s.kind} not granted')
        def hb():
            while not s._stop.wait(20): heartbeat(s.R, s.kind)
        s._t = threading.Thread(target=hb, daemon=True); s._t.start(); return s.lease
    def __exit__(s, *a): s._stop.set(); release(s.R, s.kind)


def acquire_many(R, specs, **kw):  # specs: [(kind, units)] ; deadlock-free by global order. Returns list of leases (all or releases partial and returns None)
    got = []
    for kind, units in sorted(specs, key=lambda s: ORDER.index(s[0])):
        l = acquire(R, kind, units=units, **kw)
        if l is None:
            for g in got: release(R, g['kind'])
            return None
        got.append(l)
    return got


def status(R):
    L = _dirs(R); now = time.time(); st = _state(L)
    return dict(leases=[{k: v for k, v in d.items() if k != '_p'} | {'age_s': round(now - d['start']), 'overdue': bool(d.get('max_hold') and now - d['start'] > d['max_hold']), 'alive': pid_alive(d['pid'])} for d in _leases(L)],
                queue=[{k: v for k, v in t.items() if k != '_p'} for t in _tickets(L)], state=st)


def ctl_running(R):
    """Backward-compatible shim for n6_ctl_guard.ctl_running: pid of a live cpu_tc holder (or non-orchestrator gpu_train holder, or the legacy
    ctl9/RUNNING pid) that must keep orchestrator heavy stages from starting. Orchestrator's own leases never block itself. None if free."""
    try:
        for d in _leases(Path(R) / 'leases'):
            if not pid_alive(d['pid']): continue
            if d['kind'] == 'cpu_tc' or (d['kind'] == 'gpu_train' and d.get('owner') != 'orch'): return d['pid']
    except Exception: pass
    try:
        pid = int((Path(R) / 'ctl9' / 'RUNNING').read_text().split()[0])
        return pid if pid_alive(pid) else None
    except Exception: return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0]); ap.add_argument('--root', required=True, help='gen2-run directory (or a temp dir)')
    sp = ap.add_subparsers(dest='cmd', required=True)
    a = sp.add_parser('acquire'); a.add_argument('kind', choices=ORDER); a.add_argument('--units', type=int); a.add_argument('--timeout', type=float)
    a.add_argument('--pid', type=int, help='holder pid (liveness-checked; default: this CLI process, which exits immediately -> use --pid)'); a.add_argument('--owner', default='other'); a.add_argument('--note', default=''); a.add_argument('--max-hold', type=float)
    r = sp.add_parser('release'); r.add_argument('kind'); r.add_argument('--pid', type=int)
    sp.add_parser('status'); sp.add_parser('reap')
    x = sp.add_parser('run'); x.add_argument('kind', choices=ORDER); x.add_argument('--units', type=int); x.add_argument('--owner', default='other'); x.add_argument('--timeout', type=float); x.add_argument('cmd_', nargs=argparse.REMAINDER)
    n = ap.parse_args(argv)
    if n.cmd == 'acquire':
        if not n.pid: print('--pid of the long-lived holder is required (this CLI exits at once)', file=sys.stderr); return 2
        l = acquire(n.root, n.kind, n.units, n.timeout, n.pid, n.owner, n.note, n.max_hold); print(json.dumps(l and {k: v for k, v in l.items()})); return 0 if l else 1
    if n.cmd == 'release': print(release(n.root, n.kind, n.pid)); return 0
    if n.cmd == 'reap': print(json.dumps(reap(n.root))); return 0
    if n.cmd == 'status': print(json.dumps(status(n.root), indent=1)); return 0
    import subprocess
    cmd = [c for c in n.cmd_ if c != '--']
    with Lease(n.root, n.kind, units=n.units, owner=n.owner, timeout=n.timeout): return subprocess.call(cmd)


if __name__ == '__main__': sys.exit(main())


