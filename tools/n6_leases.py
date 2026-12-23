"""Resource leases for the Gen-2 campaign (replaces the single ctl9/RUNNING advisory lock; stdlib only).

Layout under <R>/leases/ :  <kind>.<pid>.json (active lease) | queue/<seq>.<kind>.<pid>.json (FIFO ticket) | state.json | .mx/ (short mutex dir)
Kinds (units = CPU budget out of CAP):
  cpu_tc     units=CAP  -> exclusive with every unit-holding lease (10+0.1 SPRT); singleton
  cpu_fixed  units=n    fixed-node SPRT workers (load independent)
  gpu_train  units=2    GPU training + dataloader cores; singleton (one GPU)
  export     units=1    export/QC;   selfplay units=n;   light units=0 (never blocks, never queued)
Stage->kind map used by the orchestrator: selfplay-*->selfplay, qc/mkpack/trainpack/export-*->export, train-*->gpu_train, sprt-fixed-*->cpu_fixed, sprt-stc-*/long-confirm/external/spsa-validate->cpu_tc.
Rules: no overwrite of foreign leases (O_EXCL/os.replace on a per-pid name), stale reaping (dead pid or heartbeat older than ttl),
strict FIFO among conflicting tickets, fairness window after a cpu_tc release when other work is waiting, lock ordering gpu_train -> cpu_*
(acquire_many sorts by ORDER), max wait (timeout) and advisory max hold (overdue shown in status; never killed here).
CLI: acquire | release | status | reap | run.  Library: Lease(...) context manager, acquire(), release(), ctl_running(R) shim."""
import argparse, json, os, subprocess, sys, threading, time, ctypes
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
    t = Path(str(p) + f'.{os.getpid()}.{threading.get_ident()}.tmp'); t.write_text(json.dumps(obj))
    for i in range(200):   # Windows refuses the replace while a reader has the target open
        try: os.replace(t, p); return
        except PermissionError:
            if i == 199: raise
            time.sleep(0.01)


def _read(p):
    for i in range(100):   # a read that collides with a replace fails on Windows: retry, a missing file is final
        try: return json.loads(Path(p).read_text())
        except FileNotFoundError: return None
        except Exception: time.sleep(0.01)
    return None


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
        if d is None and p.exists():   # unreadable lease: count it as held, never as free
            k, pid = p.name.split('.')[:2]
            if k in ORDER and pid.isdigit(): d = dict(kind=k, pid=int(pid), units=DEFAULT_UNITS.get(k, 1), owner='unreadable', start=time.time(), hb=time.time(), hb_ttl=0)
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


# GPU training next to CPU-heavy fixed-node work is allowed only when the interference benchmark justified it (leases/policy.json, written from the measured verdict):
#   {"gpu_with_selfplay": bool, "gpu_with_fixed": bool, "max_cpu_units_with_gpu": n}; default = no overlap (conservative). cpu_tc is always exclusive (units = cap).
OVERLAP_KEY = {'selfplay': 'gpu_with_selfplay', 'cpu_fixed': 'gpu_with_fixed'}
def _policy(L):
    """Effective overlap policy. policy.json may carry a 'pilot' block {valid_until 'YYYY-MM-DD HH:MM', day_start 'HH:MM', day_end 'HH:MM', no_three_way: true}: outside the validity or the
    day window (owner order 2026-12-19: pilot is day-only, never transferred to the night profile) every overlap switch is forced to False = the previous deny policy."""
    pol = _read(Path(L) / 'policy.json') or {}
    pi = pol.get('pilot')
    if pi:
        import datetime as _dt
        try:
            now = _dt.datetime.now(); ok = now < _dt.datetime.strptime(pi['valid_until'], '%Y-%m-%d %H:%M')
            hm = lambda t: _dt.time(*[int(x) for x in t.split(':')]); ok = ok and hm(pi.get('day_start', '09:00')) <= now.time() < hm(pi.get('day_end', '21:40'))
        except Exception: ok = False
        if not ok: pol = dict(pol, gpu_with_selfplay=False, gpu_with_fixed=False, max_cpu_units_with_gpu=0, pilot_inactive=True)
    import n7_gpu_guard
    if (Path(L).parent / 'auto/GPU_GUARD.json').exists() and n7_gpu_guard.profile(Path(L).parent)['name'] == 'night': pol = dict(pol, gpu_exclusive=True)   # owner 2026-12-22: four CPU threads and silence
    return pol
def _match_overlap(o, pol):
    """Owner approval 2026-12-22: fixed-node MATCHES (owner 'match-...') may run next to GPU training, after the reproducibility check enabled it.
    policy.json 'match_overlap': {enabled, max_units, day_start, day_end}. Nothing else (builds, selfplay, timed tests, benchmarks) is covered."""
    m = (pol or {}).get('match_overlap') or {}
    if not (m.get('enabled') and o['kind'] == 'cpu_fixed' and str(o.get('owner', '')).startswith('match-') and o['units'] <= m.get('max_units', 0)): return False
    import datetime as _dt
    hm = lambda s: _dt.time(*[int(x) for x in s.split(':')])
    import n7_away   # owner 2026-12-22: no day window while auto/AWAY_24H is valid
    return n7_away.active() or hm(m.get('day_start', '09:00')) <= _dt.datetime.now().time() < hm(m.get('day_end', '22:00'))
def _conflict(a, b, cap, pol=None):
    if (a['kind'] == b['kind'] and a['kind'] in SINGLETON) or a['units'] + b['units'] > cap: return True
    if 'gpu_train' in (a['kind'], b['kind']):
        o = b if a['kind'] == 'gpu_train' else a
        if (pol or {}).get('gpu_exclusive'): return True
        if _match_overlap(o, pol): return False
        if o['kind'] in OVERLAP_KEY:
            pol = pol or {}
            if not pol.get(OVERLAP_KEY[o['kind']], False) or o['units'] > pol.get('max_cpu_units_with_gpu', 0): return True
    return False


def _can_grant(L, me, now, cap, fair_s):
    return not _blockers(L, me, now, cap, fair_s)


def _blockers(L, me, now, cap, fair_s):
    """Why `me` cannot be granted now: list of dicts {what: lease|budget|ticket|fairness, kind, pid, owner, note, ...}. Empty list = grantable."""
    out = []; pol = _policy(L)
    held = [d for d in _leases(L) if not (d['pid'] == me['pid'] and d['kind'] == me['kind'])]
    for d in held:
        if _conflict(d, me, cap, pol): out.append(dict(what='lease', kind=d['kind'], pid=d['pid'], owner=d.get('owner'), note=d.get('note', '')))
    if not out and (pol.get('pilot') or {}).get('no_three_way') and me['kind'] in ('gpu_train', 'selfplay', 'cpu_fixed') and {'gpu_train', 'selfplay', 'cpu_fixed'} <= ({d['kind'] for d in held} | {me['kind']}):
        out.append(dict(what='lease', kind='three-way', pid=0, owner=None, note='pilot rule: no simultaneous selfplay + fixed-node/Codex tests + GPU training'))
    if not out and sum(d['units'] for d in held) + me['units'] > cap:  # CPU budget: name the largest holders
        for d in sorted(held, key=lambda d: -d['units'])[:3]: out.append(dict(what='budget', kind=d['kind'], pid=d['pid'], owner=d.get('owner'), note=d.get('note', '')))
    fair_blocked = False
    if me['kind'] != 'cpu_tc':  # a cpu_tc ticket that is itself waiting out the fairness window must not block other work behind it (would idle the machine for the whole window)
        st0 = _state(L); fair_blocked = now < st0.get('last_tc_release', 0) + fair_s and st0.get('other_demand_ts', 0) > st0.get('last_tc_grant', 0)
    for t in _tickets(L):
        if t['seq'] >= me['seq']: break
        if fair_blocked and t['kind'] == 'cpu_tc': continue
        if me.get('jump') and t['kind'] in ('cpu_tc', 'gpu_train'): continue
        if _conflict(t, me, cap, pol): out.append(dict(what='ticket', kind=t['kind'], pid=t['pid'], owner=t.get('owner'), note=t.get('note', '')))  # strict FIFO among conflicting tickets
    if me['kind'] == 'cpu_tc':  # fairness: other work that queued during/after the last TC lease gets a window of fair_s - ONLY while such a ticket is still waiting (2026-12-21: a withdrawn Lichess request had blocked the idle machine for 20 min)
        st = _state(L); rel = st.get('last_tc_release', 0)
        if now < rel + fair_s and st.get('other_demand_ts', 0) > st.get('last_tc_grant', 0) and any(t['kind'] != 'cpu_tc' for t in _tickets(L)): out.append(dict(what='fairness', kind='cpu_tc', pid=0, owner=None, note='fairness window ends in %ds' % int(rel + fair_s - now)))
    return out


def note_demand(R):
    """Register that non-TC work wants the machine (used by a poller that does not hold a ticket, e.g. gate() waiting for a TC holder)."""
    L = _dirs(R)
    with _Mutex(L): st = _state(L); st['other_demand_ts'] = time.time(); _write(L / 'state.json', st)


def proc_cmdline(pid, timeout=30):
    """Command line of a live pid (Windows CIM via PowerShell; None if unknown). Slow (~1 s): only for logs / identity checks."""
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command', f'(Get-CimInstance Win32_Process -Filter "ProcessId={int(pid)}").CommandLine'],
                           capture_output=True, text=True, errors='replace', timeout=timeout, stdin=subprocess.DEVNULL)
        t = (r.stdout or '').strip()
        return t or None
    except Exception: return None


def describe_blockers(blk, cmd_lookup=True):
    """One human line for a wait log: 'waiting for lease cpu_tc held by pid 123 (owner queue5, cmd ...)'."""
    if not blk: return 'waiting for lease (grant pending)'
    b = blk[0]
    if b['what'] in ('lease', 'budget'):
        cl = (proc_cmdline(b['pid']) if cmd_lookup else None) or b.get('note') or ''
        return f"waiting for lease {b['kind']} held by pid {b['pid']} (owner {b.get('owner')}, note {b.get('note')!r}, cmd {cl[:160]!r})"
    if b['what'] == 'ticket': return f"waiting for lease: queued behind ticket {b['kind']} of pid {b['pid']} (owner {b.get('owner')}, note {b.get('note')!r})"
    return f"waiting for lease cpu_tc: {b.get('note')}"


class WaitReporter:
    """on_wait callback for acquire(): logs 'waiting for lease X held by pid P (cmd)' at once and then every `every` s (default 5 min); after `max_wait` s it
    logs 'LEASE WAIT EXCEEDED' and sets .exceeded (+ optional flag file); it NEVER cancels the wait and never touches foreign holders. clear() removes the flag."""
    def __init__(s, log, every=300.0, max_wait=21600.0, flag_file=None, who=''):
        s.log, s.every, s.max_wait, s.flag_file, s.who = log, every, max_wait, flag_file, who; s.last = None; s.exceeded = False; s.info = None
    def __call__(s, me, blk, waited):
        s.info = dict(requested=me['kind'], units=me['units'], waited_s=int(waited), blockers=blk[:3], exceeded=s.exceeded)
        t = time.time()
        if s.last is None or t - s.last >= s.every:
            s.last = t
            s.log(f"{describe_blockers(blk)} [requested {me['kind']} units {me['units']}, waited {int(waited)}s{', ' + s.who if s.who else ''}]")
        if waited > s.max_wait and not s.exceeded:
            s.exceeded = True; s.info['exceeded'] = True
            s.log(f'LEASE WAIT EXCEEDED: {me["kind"]} waited {int(waited)}s > max {int(s.max_wait)}s; still waiting, foreign holders are never killed; human review needed')
            if s.flag_file:
                try: Path(s.flag_file).write_text(json.dumps(dict(s.info, time=time.time(), pid=os.getpid())))
                except OSError: pass
        return False
    def clear(s):
        if s.flag_file:
            try: Path(s.flag_file).unlink()
            except OSError: pass
        s.exceeded = False; s.last = None


def acquire(R, kind, units=None, timeout=None, pid=None, owner='other', note='', max_hold=None, cap=None, poll=0.5, fair_s=FAIR_S, hb_ttl=None, on_wait=None, wait_every=10.0, jump=False):
    """jump=True (Lichess controller only): ignore WAITING cpu_tc tickets in the FIFO check (leases still conflict). Returns lease dict or None on timeout/cancel. pid defaults to own pid (heartbeat required, see heartbeat()); a foreign pid gives hb_ttl=0.
    on_wait(me, blockers, waited_s) is called (outside the mutex) at the first failed grant and then every wait_every s while waiting; a truthy return
    cancels the request (ticket removed, returns None) - used by the orchestrator to honour PAUSE/STOP and to keep its heartbeat while it waits."""
    L = _dirs(R); cap = cap or cap_default(); pid = pid or os.getpid(); now = time.time()
    me = dict(kind=kind, pid=pid, owner=owner, units=min(units_of(kind, units, cap), cap), start=now, hb=now, note=note, max_hold=max_hold,
              hb_ttl=(HB_TTL if pid == os.getpid() else 0) if hb_ttl is None else hb_ttl, cap=cap, jump=bool(jump))
    lp = L / f'{kind}.{pid}.json'
    if me['units'] and not jump:   # owner 2026-12-23: no new compute work while less than 6 GB RAM are available
        import n7_ram
        waited = time.time(); told = None
        while n7_ram.free_gb() < n7_ram.RESERVE_GB:
            if timeout is not None and time.time() - waited >= timeout: return None
            if on_wait is not None and (told is None or time.time() - told >= wait_every):
                told = time.time()
                if on_wait(me, [dict(kind='memory', pid=0, owner=None, note=f'{n7_ram.free_gb():.1f} GB RAM available')], told - waited): return None
            time.sleep(min(10.0, max(poll, 0.5)))
    if me['units'] and not jump and kind != 'gpu_train':   # owner 2026-12-23: no new CPU load while the CPU temperature cannot be read
        import n7_thermal
        waited = time.time(); told = None
        while n7_thermal.cpu_temp() is None:
            if timeout is not None and time.time() - waited >= timeout: return None
            if on_wait is not None and (told is None or time.time() - told >= wait_every):
                told = time.time()
                if on_wait(me, [dict(kind='thermal', pid=0, owner=None, note='no CPU temperature reading')], told - waited): return None
            time.sleep(min(10.0, max(poll, 0.5)))
    if kind == 'gpu_train':   # owner 2026-12-22: no GPU training unless the actual power limit is the required one (a reboot restores 200 W)
        import n7_power, n7_gpu_guard
        waited = time.time(); told = None
        while True:
            ok, msg = n7_power.check()
            if ok: ok, msg = n7_gpu_guard.gate(R)
            if ok: break
            if timeout is not None and time.time() - waited >= timeout: return None
            if on_wait is not None and (told is None or time.time() - told >= wait_every):
                told = time.time()
                if on_wait(me, [dict(kind='power', pid=0, owner=msg, note=msg)], told - waited): return None
            time.sleep(min(10.0, max(poll, 0.5)))   # no queue ticket yet: other work is not blocked meanwhile
    if me['units'] == 0:  # light: never blocks
        _write(lp, me); return me
    with _Mutex(L):
        _reap_locked(L, now)
        me['seq'] = time.time_ns(); tp = L / 'queue' / f"{me['seq']:020d}.{kind}.{pid}.json"; _write(tp, me)
        if kind != 'cpu_tc': st = _state(L); st['other_demand_ts'] = now; _write(L / 'state.json', st)
    end = None if timeout is None else now + timeout
    last_cb = None
    try:
        while True:
            blk = None
            with _Mutex(L):
                t = time.time(); _reap_locked(L, t)
                if _can_grant(L, me, t, cap, fair_s):
                    me['start'] = me['hb'] = t; _write(lp, me); tp.unlink()
                    if kind == 'cpu_tc': st = _state(L); st['last_tc_grant'] = t; _write(L / 'state.json', st)
                    return me
                if on_wait is not None and (last_cb is None or t - last_cb >= wait_every): blk = _blockers(L, me, t, cap, fair_s)
            if blk is not None:
                last_cb = time.time()
                if on_wait(me, blk, last_cb - now): break  # cancelled by the caller
            if end is not None and time.time() >= end: raise TimeoutError
            time.sleep(poll)
    except TimeoutError: pass
    finally:
        if tp.exists(): tp.unlink()
        if on_wait is not None and hasattr(on_wait, 'clear'):
            try: on_wait.clear()
            except Exception: pass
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
    """with Lease(R,'cpu_tc',owner='queue5'): ...   (heartbeat thread keeps the lease fresh; releases on exit/exception)
    legacy_ctl=True (cpu_tc only): while held, also writes <R>/ctl9/RUNNING = own pid so scripts that still use the old ctl9 lock (n6_test_queue,
    n6_confirm_then_gen10, an old orchestrator) see the TC test; removed on exit only if it still holds our pid."""
    def __init__(s, R, kind, legacy_ctl=False, **kw): s.R, s.kind, s.kw, s.lease, s.legacy = R, kind, kw, None, legacy_ctl; s._stop = threading.Event()
    def __enter__(s):
        s.lease = acquire(s.R, s.kind, **s.kw)
        if s.lease is None: raise TimeoutError(f'lease {s.kind} not granted')
        def hb():
            while not s._stop.wait(20): heartbeat(s.R, s.kind)
        s._t = threading.Thread(target=hb, daemon=True); s._t.start()
        if s.legacy and s.kind == 'cpu_tc':
            try: (Path(s.R) / 'ctl9').mkdir(exist_ok=True); (Path(s.R) / 'ctl9' / 'RUNNING').write_text(str(os.getpid()))
            except OSError: pass
        return s.lease
    def __exit__(s, *a):
        s._stop.set()
        if s.legacy and s.kind == 'cpu_tc':
            f = Path(s.R) / 'ctl9' / 'RUNNING'
            try:
                if int(f.read_text().split()[0]) == os.getpid(): f.unlink()
            except Exception: pass
        release(s.R, s.kind)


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


def _pilot_active(R):
    try:
        import json, time
        pol = json.loads((Path(R) / 'leases' / 'policy.json').read_text(encoding='utf-8')); pi = pol.get('pilot') or {}
        return bool(pol.get('gpu_with_selfplay')) and time.strftime('%Y-%m-%d %H:%M') <= pi.get('valid_until', '')
    except Exception: return False


def ctl_holder(R):
    """Who keeps orchestrator heavy stages from starting: dict(pid, kind, owner, note) of a live cpu_tc holder, a non-orchestrator gpu_train holder, or
    the legacy ctl9/RUNNING pid (kind 'ctl9'). Orchestrator-owned leases (owner 'orch') never block the orchestrator. None if free."""
    try:
        for d in _leases(Path(R) / 'leases'):
            if not pid_alive(d['pid']): continue
            if d.get('owner') == 'orch': continue
            if d['kind'] == 'gpu_train' and str(d.get('owner', '')).startswith('n7') and _pilot_active(R): continue   # owner 2026-12-20: Gen14 selfplay runs in parallel with experimental GPU pilots (overlap pilot valid until 22:20)
            if d['kind'] == 'cpu_tc' or d['kind'] == 'gpu_train': return dict(pid=d['pid'], kind=d['kind'], owner=d.get('owner'), note=d.get('note', ''))
    except Exception: pass
    try:
        pid = int((Path(R) / 'ctl9' / 'RUNNING').read_text().split()[0])
        return dict(pid=pid, kind='ctl9', owner='legacy', note='ctl9/RUNNING') if pid_alive(pid) else None
    except Exception: return None


def ctl_running(R):
    """Backward-compatible shim for n6_ctl_guard.ctl_running: pid of the holder returned by ctl_holder(R), else None."""
    h = ctl_holder(R); return h['pid'] if h else None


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


