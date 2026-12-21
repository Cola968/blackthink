"""Gen-2 fully automatic campaign: selfplay -> QC -> pack -> train -> export -> SPRT (fixed-node, STC)
-> champion selection -> next generation.  Resumable state machine (state.json), quarantine only:
never touches main / Lichess / release.  Watchdog: tools/n6_gen2_watchdog.py.
Usage: python n6_gen2_auto.py --root <gen2-run> [--w <work dir>]   (detached, below-normal priority)
Control files in <root>/auto: PAUSE (no new stage starts, running child continues), STOP (halt after current stage).

Resource leases (tools/n6_leases.py, <root>/leases/): every child stage runs under a lease acquired BEFORE Popen (FIFO, so a queued 10+0.1/3+0.03 test waits for the
stage boundary and the orchestrator gets its turn afterwards); the stage's limit/stall timers start after the grant; the lease is released in a finally clause and
heart-beaten by a thread while the stage runs. Stage -> kind: see stage_lease(). Legacy ctl9/RUNNING is still honoured (n6_leases.ctl_holder shim in gate()).
Duplicate protection: take_lock() = OS file lock (orch.lock.mutex) + orch.lock/pid.txt; on restart the child recorded in state.json is killed only if its command
line still matches the signature stored with it.
Generation k >= NEW_RECIPES_FROM (12): four champion-init warm recipes c0/v1/v2/v3 with pure lambda-0 targets (see recipes_gen12); older generations unchanged.
"""
FIXED_LIMIT = 3000   # s wall limit fixed-node SPRT (typ. ~1100 s)
STC_LIMIT = 3600     # s wall limit STC SPRT (typ. ~700-1500 s)
EXT_PAIRS = 50; EXT_LIMIT = 4800; SPSA_ITERS = 400; SPSA_LIMIT = 7200
NEW_RECIPES_FROM = 12          # first generation with the four warm champion-init recipes (older generations keep their recipes byte-identically)
TRAIN_BATCH = 16384            # --batch of nnue_train (used to equalise optimizer steps between data pools)
LEASE_LOG_EVERY = 300.0        # s between 'waiting for lease' log lines
LEASE_MAX_WAIT = 6 * 3600.0    # s after which a wait is flagged (log + state['lease_wait_exceeded']); foreign holders are NEVER killed
import argparse, contextlib, ctypes, hashlib, json, math, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path

BELOW = 0x00004000; NEWGRP = 0x00000200; NOWIN = 0x08000000


def now(): return time.strftime('%Y-%m-%d %H:%M:%S')


class Blocked(Exception): pass


def deterministic_resume_error(tail):
    """True if the last traceback of a selfplay supervisor log is a resume identity mismatch (run.json != request): retrying can never fix it."""
    return 'resume configuration/teacher mismatch' in tail.rsplit('Traceback', 1)[-1]


def stage_lease(name, cmd=None, workers=8, conc=8):
    """Stage name -> (lease kind, units or None). units None = the kind's default (cpu_tc = whole machine). Unknown names are classified by their command
    ('--tc' -> cpu_tc, '--nodes' -> cpu_fixed) and otherwise treated as exclusive timing-sensitive (cpu_tc): the safe default."""
    n = str(name)
    if n == 'trainpack': return 'light', 0  # must precede the 'train' prefix test
    if n.startswith('selfplay'): return 'selfplay', workers
    if n.startswith('train'): return 'gpu_train', 2
    if n.startswith(('export', 'qc', 'mkpack')): return 'export', 1
    if n.startswith('sprt-fixed'): return 'cpu_fixed', conc
    if n.startswith(('sprt-stc', 'long-confirm', 'external')): return 'cpu_tc', None
    if n.startswith('spsa'): return ('cpu_tc', None) if n.endswith('validate') else ('cpu_fixed', conc)  # iterations are 30k-node fixed-node, validation is 3+0.03
    c = [str(x) for x in (cmd or [])]
    if '--tc' in c: return 'cpu_tc', None
    if '--nodes' in c: return 'cpu_fixed', conc
    return 'cpu_tc', None


def _norm_cl(t): return str(t).replace('"', '').replace('/', '\\').lower()


def proc_sig(cmd):
    """Identity signature of a started child: up to 3 distinct path/script arguments of its command line (never the interpreter, never a process name)."""
    toks = []
    for a in list(cmd)[1:]:
        a = str(a)
        if a.startswith('-'): continue
        if '\\' in a or '/' in a or a.lower().endswith(('.py', '.exe')):
            t = _norm_cl(a)
            if t not in toks: toks.append(t)
        if len(toks) >= 3: break
    return toks


def sig_matches(cmdline, sig):
    if not cmdline or not sig: return False
    c = _norm_cl(cmdline)
    return all(t in c for t in sig)


def proc_cmdline(pid):
    try:
        import n6_leases; return n6_leases.proc_cmdline(pid)
    except Exception: return None


def child_status(ch):
    """Verify a child record of state.json. Returns (status, detail): gone | match | mismatch | unknown | nosig (legacy record without signature)."""
    pid = (ch or {}).get('pid')
    if not pid or not pid_alive(pid): return 'gone', ''
    if not ch.get('sig'): return 'nosig', 'record has no command signature'
    cl = proc_cmdline(pid)
    if cl is None: return 'unknown', 'command line not readable'
    return ('match', cl[:200]) if sig_matches(cl, ch['sig']) else ('mismatch', cl[:200])


class Auto:
    def __init__(s, a):
        s.W = Path(a.w); s.R = Path(a.root); s.A = s.R / 'auto'; s.A.mkdir(exist_ok=True)
        s.py = str(s.W / 'pytorch-v05-cu132/Scripts/python.exe')
        s.tools = s.W / 'bt-nr/tools'; s.native = s.W / 'gen2-native'
        s.sp_engine = str(s.native / 'build/bt_selfplay.exe')
        s.rc1 = str(s.W / 'n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe')
        s.sprt = str(s.W / 'blackthink-n4-rapid-iteration/tools/sprt.py')
        s.openings = str(s.W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
        s.excl = str(s.R / 'exclude-keys.hex')
        s.sf = s.A / 'state.json'; s.log = s.A / 'auto.log'
        s.st = json.loads(s.sf.read_text()) if s.sf.exists() else None

    # ---- infrastructure
    def L(s, m):
        with s.log.open('a', encoding='utf-8') as f: f.write(f'{now()} {m}\n')

    def save(s):
        s.st['heartbeat'] = time.time(); s.st['orch_pid'] = os.getpid()
        t = s.sf.with_suffix('.tmp'); t.write_text(json.dumps(s.st, indent=1)); os.replace(t, s.sf)
        if time.time() - getattr(s, '_cs', 0) > 30:  # mutual status file for Codex (real timestamps only)
            s._cs = time.time()
            try:
                ch = s.st.get('child') or {}; c = s.st['champion']
                (s.A / 'claude_status.json').write_text(json.dumps({
                    'agent': 'Claude', 'updated': now(), 'heartbeat': now(), 'process_status': 'paused' if s.st.get('paused') else ('running' if ch else 'between_stages'),
                    'task': ch.get('stage'), 'orchestrator_pid': os.getpid(), 'child_pid': ch.get('pid'), 'generation': s.st.get('gen'),
                    'champion': c['name'], 'champion_sha256': c['sha256'], 'champion_confirmation': c.get('confirmation'),
                    'cpu_owner': s.window_owner(), 'codex_window_file': str(s.A / 'CODEX_WINDOW'),
                    'last_acknowledged_codex_requests': s.st.get('acked', []), 'free_gb_C': round(shutil.disk_usage(str(s.R)).free / 2**30, 1)}, indent=1))
            except Exception: pass

    def kill_tree(s, pid):
        if pid: subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True)

    def kill_selfplay_for(s, out):
        # only bt_selfplay workers whose command line points into OUR out dir
        ps = ("Get-CimInstance Win32_Process -Filter \"name='bt_selfplay.exe'\" | Where-Object { $_.CommandLine -like '*"
              + str(out).replace('\\', '\\\\').replace("'", "''") + "*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
        subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True)

    def cfg(s):
        # quiet-night configuration written by the scheduler/owner: auto/config.json {"workers":4,"conc":4,"games":120000}
        d = {'workers': 8, 'conc': 8, 'games': None}
        try: d.update(json.loads((s.A / 'config.json').read_text(encoding='utf-8-sig')))
        except Exception: pass
        import glob
        try:  # owner overlap order 2026-12-20: while an experimental n7* GPU job holds gpu_train, selfplay is limited to 8 workers (policy cap 8 CPU units with GPU); scheduler rewrites config.json, so the cap lives here
            import glob
            for f in glob.glob(str(s.R / 'leases' / 'gpu_train.*.json')):
                ld = json.loads(Path(f).read_text(encoding='utf-8'))
                if str(ld.get('owner', '')).startswith('n7') and proc_cmdline(ld['pid']): d['workers'] = min(int(d['workers']), 8)
        except Exception: pass
        try:  # resume safety (2026-12-20): the native supervisor refuses to resume with another worker count -> an unfinished selfplay keeps the worker count of its run.json (identity), resources only limit it from outside
            for k, G in (getattr(s, 'st', None) or {}).get('gens', {}).items():
                f = s.R / f'sp-auto-{k}' / 'run.json'
                if 'selfplay' not in G.get('done', []) and f.exists():
                    w = int(json.loads(f.read_text(encoding='utf-8')).get('workers', 0))
                    if w > 0: d['workers'] = w
        except Exception: pass
        return d

    def newest_mtime(s, path):
        path = Path(path)
        if path.is_file(): return path.stat().st_mtime
        m = 0.0
        for r, ds, fs in os.walk(path):
            for f in fs:
                try: m = max(m, os.stat(os.path.join(r, f)).st_mtime)
                except OSError: pass
        return m

    def window_owner(s):  # single authoritative source of the CPU owner: auto/cpu_window.json (read-only mirror everywhere else)
        try: return json.loads((s.A / 'cpu_window.json').read_text(encoding='utf-8-sig')).get('owner', 'claude')
        except Exception: return 'claude'

    def window(s, owner, task, limit=None, pid=None):
        if owner == 'claude' and s.window_owner() == 'codex': return  # never overwrite a granted Codex window
        # shared CPU-window record for Codex (also described in the coordination file)
        try:
            (s.A / 'cpu_window.json').write_text(json.dumps({'owner': owner, 'task': task, 'pid': pid, 'updated': now(), 'max_seconds': limit,
                                                              'next_owner': 'claude', 'pause_file': str(s.A / 'PAUSE')}, indent=1))
        except OSError: pass

    # ---- resource leases (n6_leases): orchestrator side
    hb_every = 20.0   # s between lease heartbeats (hb_ttl of the lease is 120 s)

    def lease_mod(s):
        try:
            import n6_leases as nl; return nl
        except Exception as e:
            if not getattr(s, '_nl_warned', False): s._nl_warned = True; s.L(f'LEASES UNAVAILABLE ({e!r}): stages run WITHOUT resource leases')
            return None

    def lease_acquire(s, name, kind, units):
        """Queue for a lease and wait (FIFO). Keeps the state heartbeat alive, logs 'waiting for lease X held by pid P (cmd)' every 5 min, flags a wait longer
        than LEASE_MAX_WAIT in log + state['lease_wait_exceeded'] (never kills a foreign holder), and honours PAUSE/STOP while waiting (cancel, gate(), queue again)."""
        nl = s.lease_mod()
        if nl is None: return None
        rep = nl.WaitReporter(s.L, every=LEASE_LOG_EVERY, max_wait=LEASE_MAX_WAIT, who=f'stage {name}')
        t_first = time.time(); ex = [False]  # rep.clear() resets rep.exceeded when acquire() returns, so remember it here

        def cb(me, blk, waited):
            try:
                rep(me, blk, waited); ex[0] = ex[0] or rep.exceeded
                s.st['waiting_lease'] = {'stage': name, 'kind': kind, 'since': t_first, 'waited_s': int(waited), 'exceeded': rep.exceeded,
                                         'blockers': [{k: v for k, v in b.items() if k in ('what', 'kind', 'pid', 'owner', 'note')} for b in blk[:3]]}
                if rep.exceeded: s.st['lease_wait_exceeded'] = {'stage': name, 'kind': kind, 'since': t_first, 'waited_s': int(waited)}
                s.save()
            except Exception as e: s.L(f'lease wait callback error (ignored): {e!r}')
            return (s.A / 'PAUSE').exists() or (s.A / 'STOP').exists()
        try:
            while True:
                l = nl.acquire(str(s.R), kind, units=units, timeout=None, pid=os.getpid(), owner='orch', note=name, on_wait=cb, wait_every=getattr(s, 'lease_wait_every', 10.0))
                if l:
                    w = time.time() - t_first
                    if ex[0] or w > 60: s.L(f'lease {kind} granted to {name} after {int(w)}s' + (' (EXCEEDED max wait)' if ex[0] else ''))
                    if ex[0]: s.st['last_lease_wait_exceeded'] = {'stage': name, 'kind': kind, 'waited_s': int(w), 'ended': now()}
                    return l
                s.gate()  # PAUSE/STOP appeared while we waited for the lease: honour it (blocks while PAUSE, exits on STOP), then queue again
        finally:
            s.st.pop('waiting_lease', None); s.st.pop('lease_wait_exceeded', None); s.save()

    def _hb_start(s, kind):
        stop = threading.Event(); nl = s.lease_mod(); R = str(s.R)
        def beat():
            while not stop.wait(s.hb_every):
                try: nl.heartbeat(R, kind)
                except Exception: pass
        threading.Thread(target=beat, daemon=True).start(); return stop

    @contextlib.contextmanager
    def lease_ctx(s, name, kind=None, units=None):
        """with s.lease_ctx('train-x'): ...  acquires the lease for the stage (before the work), heart-beats it, releases it in finally."""
        nl = s.lease_mod()
        if nl is None: yield None; return
        if kind is None: kind, units = stage_lease(name, None, workers=s.cfg()['workers'], conc=s.cfg()['conc'])
        s.lease_acquire(name, kind, units); s.st['paused'] = False
        hb = s._hb_start(kind)
        try: yield kind
        finally:
            hb.set()
            try: nl.release(str(s.R), kind)
            except Exception as e: s.L(f'lease release failed (reaped by TTL): {e!r}')

    def run(s, name, cmd, logf, env=None, cwd=None, limit=None, stall=None, watch=None, append=False):
        e = dict(os.environ); e.update(env or {})
        # NIGHT MODE (owner order 2026-12-18, daily 22:00-09:00): GPU trainings are not started at night (they would be suspended anyway) - wait for the day phase
        while name.startswith('train') and (s.A / 'NIGHT_MODE').exists():
            s.st['paused'] = True; s.save(); time.sleep(60)
        s.st['paused'] = False
        kind, units = stage_lease(name, cmd, workers=s.cfg()['workers'], conc=s.cfg()['conc'])
        s.night_wait(name, kind)
        with s.lease_ctx(name, kind, units):  # lease BEFORE Popen; limit/stall timers (t0 in _run_child) start after the grant
            return s._run_child(name, cmd, logf, e, cwd, limit, stall, watch, append, kind)

    poll_s = 10.0   # s between child polls

    def night_hold(s, name, kind, now=None):
        """QUIET NIGHT (owner order 2026-12-19, valid only inside auto/night_quiet.json 'valid_until'): returns a reason string while this stage must not start, else None.
        Time-control stages (cpu_tc) never run at night and do not start in the last 20 min before the night profile (they would be disturbed by its CPU cap);
        GPU training waits only if the profile says gpu_training=false (otherwise it runs duty-cycled, see nnue_train.py). Everything else (selfplay with few workers,
        qc/mkpack/export, fixed-node SPRT with conc from auto/config.json) runs."""
        import datetime as dt
        now = now or dt.datetime.now()
        try: cfg = json.loads((s.A / 'night_quiet.json').read_text(encoding='utf-8-sig'))
        except Exception: return None
        try: valid = now < dt.datetime.strptime(cfg['valid_until'], '%Y-%m-%d %H:%M')
        except Exception: return None
        if not valid or cfg.get('enabled') is False: return None
        try: nq = json.loads((s.A / 'NIGHT_QUIET').read_text(encoding='utf-8-sig'))
        except Exception: nq = None
        st_h, st_m = (int(x) for x in str(cfg.get('start', '22:00')).split(':'))
        before = now.replace(hour=st_h, minute=st_m, second=0, microsecond=0) - dt.timedelta(minutes=20)
        in_window = nq is not None or (before <= now < before + dt.timedelta(minutes=20))
        if kind == 'cpu_tc' and in_window: return 'time-control stage not started at night / in the last 20 min before the quiet-night profile'
        if name.startswith('train') and not name.startswith('trainpack') and nq is not None and not nq.get('gpu_training'): return 'GPU training off tonight (profile gpu_training=false / fallback)'
        return None

    def night_wait(s, name, kind):
        why = s.night_hold(name, kind)
        if not why: return
        s.L(f'quiet night: {name} deferred - {why}')
        while why:
            s.st['paused'] = True; s.save(); time.sleep(60); why = s.night_hold(name, kind)
        s.st['paused'] = False; s.L(f'quiet night over: {name} proceeds')

    def _run_child(s, name, cmd, logf, e, cwd, limit, stall, watch, append, lease_kind=None):
        with open(logf, 'ab' if append else 'wb') as lf:
            p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=e, cwd=cwd, creationflags=BELOW | NEWGRP | NOWIN)
        s.st['child'] = {'pid': p.pid, 'stage': name, 'log': str(logf), 'start': time.time(), 'sig': proc_sig(cmd), 'lease': lease_kind}; s.save()
        s.window('claude', name, limit, p.pid)
        t0 = time.time()
        while p.poll() is None:
            time.sleep(s.poll_s); s.save(); s.ensure_watchdog()
            if (s.A / 'NIGHT_MODE').exists() or (s.A / 'NIGHT_QUIET').exists(): t0 += s.poll_s  # (duty-cycled quiet-night training runs ~3x longer) # night mode: a suspended/throttled child must not run into its time limit or stall detector (progress is kept, not lost)
            if time.time() - s.st.get('last_progress', 0) > 3600: s.progress()
            if stall and time.time() - max(t0, s.newest_mtime(watch or logf)) > stall:
                s.L(f'{name} STALLED (no output for {stall}s, child tree alive but silent) -> killing own child tree')
                s.kill_tree(p.pid); time.sleep(3); s.st['child'] = None; s.save(); s.window('free', None); return -998
            if limit and time.time() - t0 > limit:
                s.L(f'{name} TIME LIMIT {limit}s reached -> killing own child tree'); s.kill_tree(p.pid); time.sleep(3)
                s.st['child'] = None; s.save(); s.window('free', None); return -999
        s.st['child'] = None; s.save(); s.window('free', None)
        s.L(f'{name} exit {p.returncode}'); return p.returncode

    def codex_active(s):
        # Codex counts as active if the coordination branch has a commit within 3 h that is not an automatic status/Claude commit
        try:
            r = subprocess.run(['git', '-C', str(s.W / 'bt-n51'), 'fetch', '-q', 'origin', 'claude/n51-night'], capture_output=True, timeout=60)
            o = subprocess.run(['git', '-C', str(s.W / 'bt-n51'), 'log', '-40', '--format=%ct|%s', 'origin/claude/n51-night'], capture_output=True, text=True).stdout
            for ln in o.splitlines():
                ts, sub = ln.split('|', 1)
                if time.time() - int(ts) < 3 * 3600 and not sub.startswith(('N6 status', 'Claude')): return True
        except Exception as e: s.L(f'codex_active check failed: {e}'); return True  # unknown -> do not take over
        return False

    def spsa_allowed(s):
        # never two SPSA campaigns: no Codex activity signal AND no reserved window AND no SPSA process of anyone on this machine
        if (s.A / 'CODEX_WINDOW').exists() or s.codex_active(): return False
        try:  # Codex owns search tuning while its status file is fresh (< 3 h) - never two SPSA campaigns
            cs = json.loads((s.A / 'codex_status.json').read_text(encoding='utf-8-sig')); import datetime
            if time.time() - datetime.datetime.fromisoformat(cs['updated']).timestamp() < 3 * 3600: s.L('SPSA suppressed: codex_status.json fresh'); return False
        except Exception: pass
        try:
            o = subprocess.run(['powershell', '-NoProfile', '-Command',
                                "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'spsa' -and $_.ProcessId -ne $PID } | Select-Object -First 3 -ExpandProperty ProcessId"],
                               capture_output=True, text=True, errors='replace', timeout=60, stdin=subprocess.DEVNULL).stdout.strip()
            if o: s.L(f'SPSA suppressed: another process mentions spsa ({o.split()[:3]})'); return False
        except Exception: return False  # unknown -> do not start
        return True

    def uci_options(s, exe):
        try:
            r = subprocess.run([str(exe)], input='uci\nquit\n', capture_output=True, text=True, errors='replace', timeout=20)
            return {m.group(1).strip() for m in re.finditer(r'^option name (.+?) type', r.stdout, re.M)}
        except Exception: return set()

    def adopt_codex_opts(s):
        # Codex publishes tuned search options only with its own SPRT verdict H1; I apply them to BOTH sides of all later net comparisons
        f = s.A / 'codex_search_opts.json'
        if not f.exists(): return
        try:
            d = json.loads(f.read_text(encoding='utf-8-sig')); h = hashlib.sha256(f.read_bytes()).hexdigest()
            if h == s.st.get('codex_opts_hash'): return
            if str(d.get('sprt_verdict', '')).upper().startswith('H1') and d.get('opts') and all(re.fullmatch(r'\w+=-?\d+', x) for x in d['opts']):
                s.st['search_opts'] = list(d['opts']); s.st['codex_opts_hash'] = h; s.L(f'adopted Codex search options {d["opts"]} ({d.get("evidence")})')
                s.result(s.st.get('gen', 0), 'SEARCH-OPTS-ADOPTED', 'codex', {'opts': d['opts'], 'evidence': d.get('evidence')})
            else: s.L('codex_search_opts.json present but not H1/valid -> ignored'); s.st['codex_opts_hash'] = h
            s.save()
        except Exception as e: s.L(f'codex_search_opts read failed: {e}')

    def side_stages(s, k):
        s.gate(); s.adopt_codex_opts()
        mode = s.ext_mode(); ps = s.st.get('promos_since_ext', 0)
        auto_due = ps >= 2 or (k >= 6 and not s.st.get('ext_first_done'))
        if (mode == 'auto' and auto_due) or (s.A / 'EXTERNAL_NOW').exists():  # EXTERNAL_NOW = explicit manual request, always honoured
            s.external(k); (s.A / 'EXTERNAL_NOW').unlink(missing_ok=True)
        elif auto_due and s.st.get('ext_skip_logged') != ps:  # automatic external calibration switched off: the real promotion counter is kept, nothing is reset
            s.st['ext_skip_logged'] = ps; s.save(); s.L(f'external calibration due (promotions since last external run: {ps}) but automatic trigger is OFF (auto/ext_calibration.json external_calibration={mode}); counter kept, request manually with auto/EXTERNAL_NOW')
        if s.st['rejects'] >= 2 and not s.st.get('spsa_done') and s.spsa_allowed():
            s.spsa(k)

    def ext_mode(s):
        """auto/ext_calibration.json {"external_calibration": "auto"|"off"}; default auto (unchanged behaviour). Read at every use, no restart needed after the first deployment."""
        try:
            m = str(json.loads((s.A / 'ext_calibration.json').read_text()).get('external_calibration', 'auto')).lower()
            return m if m in ('auto', 'off') else 'auto'
        except Exception: return 'auto'

    def external(s, k):
        ch = s.st['champion']
        res = {'time': now(), 'champion': ch['name'], 'champion_sha256': ch['sha256'], 'confirmation': ch.get('confirmation'), 'engine_exe_sha256': sha(s.rc1),
               'tc': '10+0.1', 'threads': 1, 'hash_mb': 64, 'pairs_per_opponent': EXT_PAIRS, 'paired_openings': 'balanced_8ply (colour-swapped)', 'vs': {}}
        s.L(f'external calibration of {ch["name"]} ({ch.get("confirmation")}); pairs/opponent {EXT_PAIRS}')
        # opponents only (never teachers). near opponents first (Stash), then the 24-hour LLM engines (README Elo claims are self-reported, not verified)
        opps = [(f'stash-{v}', s.W / f'ext-engines/stash-{v}.exe') for v in (37, 33, 30)] + \
               [(n, s.W / f'ext-engines/llm/{n}.exe') for n in ('sonnet-5.5', 'opus-5.5', 'fable-5.2')]
        for oname, opp in opps:
            if not opp.exists(): res['vs'][oname] = 'binary missing'; continue
            opts = s.uci_options(opp)
            if not opts: res['vs'][oname] = 'no UCI handshake'; continue
            s.gate(); st = s.R / 'sprt' / f'ext-{ch["name"]}-{oname}'
            cmd = [s.py, '-u', s.sprt, '--candidate', s.rc1, '--baseline', str(opp), '--cand-opt', f'EvalFile={ch["bnn"]}', '--cand-opt', 'Hash=64',
                   '--cand-opt', 'Threads=1', '--openings', s.openings, '--tc', '10+0.1',
                   '--concurrency', str(s.cfg()['conc']), '--max-pairs', str(EXT_PAIRS), '--min-pairs', str(EXT_PAIRS), '--no-sprt-stop', '--elo0', '0', '--elo1', '15',
                   '--alpha', '.05', '--beta', '.05', '--state', str(st) + '.jsonl', '--pgn', str(st) + '.pgn']
            unsupported = []
            for kv in ('Hash=64', 'Threads=1'):
                if kv.split('=')[0] in opts: cmd += ['--base-opt', kv]
                else: unsupported.append(kv)
            for kv in s.st.get('search_opts', []): cmd += ['--cand-opt', kv]
            rc = s.run(f'external-{oname}', cmd, str(st) + '.log', limit=EXT_LIMIT, stall=900)
            v = s.verdict(str(st) + '.log', rc)
            res['vs'][oname] = {'result': v[2], 'class': 'TECHNICAL' if v[2] is None else 'MEASURED', 'engine_sha256': sha(opp), 'unsupported_options': unsupported}
        with (s.A / 'external.jsonl').open('a', encoding='utf-8') as f: f.write(json.dumps(res) + '\n')
        s.st['promos_since_ext'] = 0; s.st['ext_first_done'] = True; s.save(); s.result(k, 'EXTERNAL', ch['name'], res['vs'])

    def spsa(s, k):
        # Compact SPSA over UCI search options (no engine code change): theta+ vs theta- with the champion net on both sides, 3+0.03.
        P = {'RFPMargin': (80, 0, 400, 20), 'RFPDepth': (6, 0, 12, 1), 'NMPBase': (3, 1, 8, 1), 'NMPDiv': (6, 1, 32, 2),
             'NMPMinDepth': (3, 2, 12, 1), 'LMRBase': (75, 0, 300, 20), 'LMRDiv': (225, 50, 600, 40), 'AspDelta': (25, 5, 200, 8)}
        import random
        rnd = random.Random(20261216 + k); ch = s.st['champion']; th = {n: float(v[0]) for n, v in P.items()}
        for kv in s.st.get('search_opts', []): n, v = kv.split('='); th[n] = float(v)
        start = dict(th); t0 = time.time(); s.L(f'SPSA start (rejects={s.st["rejects"]}, Codex inactive): {start}')
        for it in range(SPSA_ITERS):
            if time.time() - t0 > SPSA_LIMIT: break
            s.gate(); eta = 1.0 / (1 + it / 20.0); d = {n: rnd.choice((-1, 1)) for n in P}
            def opts(sign): return [f'{n}={int(round(min(P[n][2], max(P[n][1], th[n] + sign * d[n] * P[n][3]))))}' for n in P]
            st = s.R / 'sprt' / f'spsa-{k}-{it}'
            cmd = [s.py, '-u', s.sprt, '--candidate', s.rc1, '--baseline', s.rc1, '--cand-opt', f'EvalFile={ch["bnn"]}', '--cand-opt', 'Hash=64',
                   '--base-opt', f'EvalFile={ch["bnn"]}', '--base-opt', 'Hash=64', '--openings', s.openings, '--nodes', '30000', '--concurrency', str(s.cfg()['conc']),
                   '--max-pairs', '8', '--min-pairs', '8', '--no-sprt-stop', '--elo0', '0', '--elo1', '15', '--alpha', '.05', '--beta', '.05',
                   '--state', str(st) + '.jsonl', '--pgn', str(st) + '.pgn']
            for kv in opts(1): cmd += ['--cand-opt', kv]
            for kv in opts(-1): cmd += ['--base-opt', kv]
            s.run(f'spsa-{k}-{it}', cmd, str(st) + '.log', limit=300)
            num = s.verdict(str(st) + '.log')[2]
            if not num: continue
            g = max(-1.0, min(1.0, num['elo'] / 80.0))  # 8 pairs per iteration are noisy: damped sign-like step
            for n in P: th[n] = min(P[n][2], max(P[n][1], th[n] + eta * g * d[n] * P[n][3]))
            s.L(f'SPSA it {it}: d_elo {num["elo"]:+.1f} theta {({n: round(v, 1) for n, v in th.items()})}')
        final = [f'{n}={int(round(v))}' for n, v in th.items()]
        base = [f'{n}={int(round(v))}' for n, v in start.items()]
        # validation: tuned vs previous options with the same net, STC; adopt only on SPRT H1
        st = s.R / 'sprt' / f'spsa-{k}-validate'
        cmd = [s.py, '-u', s.sprt, '--candidate', s.rc1, '--baseline', s.rc1, '--cand-opt', f'EvalFile={ch["bnn"]}', '--cand-opt', 'Hash=128',
               '--base-opt', f'EvalFile={ch["bnn"]}', '--base-opt', 'Hash=128', '--openings', s.openings, '--tc', '3+0.03', '--concurrency', str(s.cfg()['conc']),
               '--max-pairs', '400', '--min-pairs', '100', '--elo0', '0', '--elo1', '15', '--alpha', '.05', '--beta', '.05',
               '--state', str(st) + '.jsonl', '--pgn', str(st) + '.pgn']
        for kv in final: cmd += ['--cand-opt', kv]
        for kv in base: cmd += ['--base-opt', kv]
        s.run(f'spsa-{k}-validate', cmd, str(st) + '.log', limit=STC_LIMIT)
        v = s.verdict(str(st) + '.log'); ok = v[0] == 'H1'
        if ok: s.st['search_opts'] = final
        s.st['spsa_done'] = True; s.save()
        s.result(k, 'SPSA-ADOPTED' if ok else 'SPSA-NOT-ADOPTED', ch['name'], {'start': base, 'final': final, 'validation': v})

    def ensure_watchdog(s):
        hb = s.A / 'watchdog.hb'
        if hb.exists() and time.time() - hb.stat().st_mtime < 180: return
        wd = str(s.tools / 'n6_gen2_watchdog.py')
        try: spawn_detached(s.py, ['-u', wd, '--root', str(s.R), '--w', str(s.W)], str(s.A / 'watchdog'))
        except Exception as e: s.L(f'watchdog spawn failed: {e}')
        hb.write_text('starting'); s.L('watchdog (re)started by orchestrator')

    gate_poll = 30.0   # s between checks while a foreign holder owns the machine
    pause_poll = 20.0  # s between checks while auto/PAUSE exists

    def gate(s):  # honours PAUSE/STOP between stages
        while (s.A / 'PAUSE').exists():
            s.st['paused'] = True; s.save(); time.sleep(s.pause_poll)
        # a control chain / TC test (cpu_tc lease, foreign gpu_train lease, or legacy ctl9/RUNNING with a live pid) owns the machine: no heavy orchestrator stage meanwhile.
        # The orchestrator's OWN leases (owner 'orch') never count (shim n6_leases.ctl_holder), so it can never wait on itself.
        nl = s.lease_mod()
        if nl is not None: holder = nl.ctl_holder
        else:
            try:
                from n6_ctl_guard import ctl_running
                holder = lambda R: ({'pid': ctl_running(R), 'kind': 'ctl9', 'owner': 'legacy', 'note': 'ctl9/RUNNING'} if ctl_running(R) else None)
            except Exception: holder = lambda R: None
        t_first = None; last_log = 0.0; exceeded = False
        while True:
            h = holder(s.R)
            if not h: break
            t = time.time(); t_first = t_first or t
            if nl is not None:
                try: nl.note_demand(str(s.R))  # lets the fairness window give us the machine right after the holder's release
                except Exception: pass
            if t - last_log >= LEASE_LOG_EVERY:
                last_log = t; cl = proc_cmdline(h['pid']) or h.get('note') or ''
                s.L(f"waiting for lease {h['kind']} held by pid {h['pid']} (owner {h.get('owner')}, cmd {cl[:160]!r}) [orchestrator gate, waited {int(t - t_first)}s]")
            s.st['waiting_lease'] = {'stage': 'gate', 'kind': h['kind'], 'since': t_first, 'waited_s': int(t - t_first), 'exceeded': exceeded, 'blockers': [{'what': 'lease', **h}]}
            if t - t_first > LEASE_MAX_WAIT and not exceeded:
                exceeded = True; s.st['lease_wait_exceeded'] = {'stage': 'gate', 'kind': h['kind'], 'pid': h['pid'], 'since': t_first}
                s.L(f"LEASE WAIT EXCEEDED: gate waited {int(t - t_first)}s > max {int(LEASE_MAX_WAIT)}s for {h['kind']} pid {h['pid']}; still waiting, foreign holders are never killed; human review needed")
            s.st['paused'] = True; s.save(); time.sleep(s.gate_poll)
            while (s.A / 'PAUSE').exists(): s.save(); time.sleep(s.pause_poll)  # PAUSE set meanwhile is honoured as well
        if t_first is not None:
            s.st.pop('waiting_lease', None); s.st.pop('lease_wait_exceeded', None)
            if exceeded: s.st['last_lease_wait_exceeded'] = {'stage': 'gate', 'ended': now()}
            s.save()
        s.st['paused'] = False
        if (s.A / 'STOP').exists():
            s.L('STOP file found, halting'); s.st['halted'] = True; s.save(); sys.exit(0)

    # ---- champion registry
    def promote(s, g, cand, evidence):
        cd = s.R / 'champions'; cd.mkdir(exist_ok=True)
        dst = cd / f'{cand["name"]}.bnn'; shutil.copy2(cand['bnn'], dst)
        for ext in ('best.pt', 'checkpoint.pt', 'config.json'):
            src = Path(cand['run']) / ext
            if src.exists(): shutil.copy2(src, cd / f'{cand["name"]}-{ext}')
        ch = {'name': cand['name'], 'bnn': str(dst), 'sha256': sha(dst), 'promoted': now(), 'gen': g, 'evidence': evidence,
              'previous': s.st['champion']['name']}
        s.st['champion'] = ch; s.st.setdefault('history', []).append(ch)
        (cd / 'champion.json').write_text(json.dumps(ch, indent=1))

    # ---- stage helpers
    def verdict(s, logf, rc=0):
        """returns (class, lines, numbers). class: H1 | H0 | INCONCLUSIVE (test ran to its limit without decision) | TECHNICAL (no valid result)"""
        try: raw = Path(logf).read_bytes()
        except OSError: return 'TECHNICAL', [], None
        t = raw.decode('utf-16', 'ignore') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8', 'ignore')
        t = t.replace('\x00', '')
        m = re.findall(r'verdict:\s*(H[01]) accepted', t); anyv = re.findall(r'^verdict:', t, re.M)
        el = [x.strip()[:160] for x in t.splitlines() if 'Elo' in x or 'ordered-replay' in x]
        n = re.findall(r'pairs\s+(\d+)\s+games\s+(\d+)\s+W/D/L\s+(\d+)/(\d+)/(\d+).*?Elo\s+([+-]?\d+\.\d+)\s+\[\s*([+-]?\d+\.\d+)\s*,\s*([+-]?\d+\.\d+)\s*\]', t)
        num = None
        if n:
            q = n[-1]; num = {'pairs': int(q[0]), 'games': int(q[1]), 'w': int(q[2]), 'd': int(q[3]), 'l': int(q[4]), 'elo': float(q[5]), 'lo': float(q[6]), 'hi': float(q[7])}
            num['score'] = round((num['w'] + 0.5 * num['d']) / max(1, num['games']), 4)
        if m: cls = m[-1]
        elif anyv and rc not in (-998, -999): cls = 'INCONCLUSIVE'
        else: cls = 'TECHNICAL'  # killed (time limit / stall) or no verdict line: not a sporting result
        return cls, el[-2:], num

    def sprt_cmd(s, cand, base, mode, state, pgn, max_pairs, min_pairs, conc=None):
        conc = conc or s.cfg()['conc']
        c = [s.py, '-u', s.sprt, '--candidate', s.rc1, '--baseline', s.rc1,
             '--cand-opt', f'EvalFile={cand}', '--cand-opt', 'Hash=128', '--base-opt', f'EvalFile={base}', '--base-opt', 'Hash=128']
        for kv in s.st.get('search_opts', []):  # adopted SPSA parameters apply to BOTH sides (fair net comparison)
            c += ['--cand-opt', kv, '--base-opt', kv]
        c += [
             '--openings', s.openings, '--concurrency', str(conc), '--max-pairs', str(max_pairs), '--min-pairs', str(min_pairs),
             '--elo0', '0', '--elo1', '15', '--alpha', '.05', '--beta', '.05', '--state', str(state), '--pgn', str(pgn)]
        return c + (['--nodes', '25000'] if mode == 'fixed' else ['--tc', '3+0.03'])

    # ---- main loop
    def init_state(s):
        if s.st: return
        c4 = s.R / 'h512-c4.bnn'
        s.st = {'created': now(), 'gen': 5,
                'champion': {'name': 'h512-c4', 'bnn': str(c4), 'sha256': sha(c4), 'promoted': 'pre-automation', 'gen': 4,
                             'evidence': 'fixed-node SPRT chain c->c3->c4 (H1 each) + STC c4 vs H512-25M +65 on 200 games; no independent confirmation'},
                'history': [], 'gens': {}, 'rejects': 0}
        # generation 5: self-play (teacher h512-c, seed 20261219) + QC + pack already finished before automation
        s.st['gens']['5'] = {'teacher': str(s.R / 'h512-c.bnn'), 'teacher_name': 'h512-c', 'seed': 20261219,
                             'pack': str(s.R / 'pack-g21'), 'done': ['selfplay', 'qc', 'mkpack'], 'train_packs': [str(s.R / 'pack-g21')],
                             'variant': 0}
        s.save()

    VARIANTS = [  # escalation after consecutive rejected candidates (no repetition of a refuted setup)
        {'epochs': 12, 'lr': 0.0003, 'prev': 1, 'games': 200000, 'nodes': 2500},
        {'epochs': 16, 'lr': 0.0003, 'prev': 3, 'games': 200000, 'nodes': 2500},
        {'epochs': 16, 'lr': 0.0005, 'prev': 3, 'games': 120000, 'nodes': 5000},
        {'epochs': 20, 'lr': 0.0002, 'prev': 4, 'games': 200000, 'nodes': 2500},
        # variant 4 (never chosen by the reject escalation): 4x teacher depth at equal compute (50k games x 10k nodes ~ 200k x 2.5k); selected via auto/GEN_VARIANT_<k>
        {'epochs': 12, 'lr': 0.0003, 'prev': 1, 'games': 50000, 'nodes': 10000},
        # variant 5 (Gen15 cell B, selected only via auto/GEN_VARIANT_<k>): equal node budget as Gen14 (100k games x 5,000 nodes); training recipe = Gen14 c0 recipe (20 ep, lr 2e-4, pool prev 4)
        {'epochs': 20, 'lr': 0.0002, 'prev': 4, 'games': 100000, 'nodes': 5000},
    ]

    def new_gen(s, k):
        v = s.st['rejects'] % 4; ch = s.st['champion']
        vf = s.R / 'auto' / f'GEN_VARIANT_{k}'
        if vf.exists(): v = int(vf.read_text().strip())
        tf = s.R / 'auto' / f'TEACHER_{k}'   # 2026-12-21: optional fixed teacher (name of a file champions/<name>.bnn), e.g. Gen15 control = same teacher as the Gen14 control (Gen13 c0) although the champion changed
        if tf.exists():
            tn = tf.read_text().strip(); tb = s.R / 'champions' / f'{tn}.bnn'
            if not tb.exists(): s.critical(f'gen {k}: TEACHER_{k} names missing net {tn}'); return
            ch = dict(ch, bnn=str(tb), name=tn)
        s.st['gens'][str(k)] = {'teacher': ch['bnn'], 'teacher_name': ch['name'], 'seed': 20261220 + k, 'variant': v, 'done': [],
                                'pack': str(s.R / f'pack-auto-{k}')}
        s.L(f'gen {k}: teacher {ch["name"]} variant {v} {s.VARIANTS[v]}'); s.save()

    def stage_ok(s, G, name):
        return name in G['done']

    def mark(s, G, name):
        G['done'].append(name); s.save()

    def free_gb(s):
        return shutil.disk_usage(str(s.R)).free / 2**30

    def aside(s, path):  # never delete possibly valuable partial outputs: move them away
        path = Path(path)
        if path.exists(): os.rename(path, str(path) + f'.old-{int(time.time())}')

    def champ_ckpt(s, ch):
        for c in (s.R / 'champions' / f'{ch["name"]}-best.pt', s.R / ch['name'] / 'best.pt'):
            if c.exists(): return str(c)
        return None

    def do_gen(s, k):
        G = s.st['gens'][str(k)]; V = s.VARIANTS[G['variant']]; R = s.R
        out = R / f'sp-auto-{k}'; qout = R / f'pack-auto-{k}-q'
        env = {'PYTHONPATH': str(s.native / 'tools')}
        if not s.stage_ok(G, 'selfplay'): s.check_teacher(k, G)   # right teacher before any selfplay data is produced
        if not s.stage_ok(G, 'selfplay') or not s.stage_ok(G, 'trainpack'):
            if s.free_gb() < 8: raise Blocked(f'free disk space {s.free_gb():.1f} GB < 8 GB')
        # 1 selfplay (resumable; a stale lock may only exist after OUR processes were killed -> clean those first)
        if not s.stage_ok(G, 'selfplay'):
            for attempt in range(5):
                s.gate()
                lock = out / 'owner.lock'
                if lock.exists():
                    s.kill_selfplay_for(out); time.sleep(3)
                    pidf = lock / 'pid.txt'; old = int(pidf.read_text()) if pidf.exists() and pidf.read_text().strip().isdigit() else 0
                    s.kill_tree(old); time.sleep(2)
                    shutil.rmtree(lock, ignore_errors=True); s.L(f'removed stale lock of own killed supervisor {out.name}')
                cmd = [s.py, '-u', str(s.native / 'tools/n6_native_supervisor.py'), '--engine', s.sp_engine, '--eval-file', G['teacher'],
                       '--out', str(out), '--workers', str(s.cfg()['workers']), '--games', str(V['games'] if (s.R / 'auto' / f'GEN_VARIANT_{k}').exists() else (s.cfg()['games'] or V['games'])), '--nodes', str(V['nodes']),
                       '--fast-nodes', str(V['nodes']), '--sample-every', '1', '--block-games', '500', '--seed', str(G['seed'])]
                if s.run(f'selfplay-{k}', cmd, R / f'auto-sp-{k}.log', env, stall=2400, watch=out, append=True) == 0: break
                s.kill_selfplay_for(out)
                try: tail = (R / f'auto-sp-{k}.log').read_text(errors='replace')[-6000:]
                except Exception: tail = ''
                # deterministic errors (identity of an existing run differs from the request) never heal by retrying: stop at once, data stay untouched
                if deterministic_resume_error(tail):
                    s.L(f'selfplay gen {k}: DETERMINISTIC resume mismatch (run.json vs request) - no retry; existing data untouched')
                    return s.critical(f'selfplay gen {k} resume mismatch (deterministic); compare run.json with request')
                time.sleep(30)
            else:
                return s.block(f'selfplay gen {k} failed 5x')
            s.mark(G, 'selfplay')
        # 2 QC (same seed as selfplay; exclusion keys include all holdouts/suites)
        if not s.stage_ok(G, 'qc'):
            s.gate(); s.aside(qout)
            roots = []
            for d in sorted(out.glob('worker-*')): roots += ['--root', str(d)]
            cmd = [s.py, '-u', str(s.native / 'tools/n6_native_qc.py')] + roots + ['--out', str(qout), '--exclude-keys', s.excl, '--seed', str(G['seed'])]
            if s.run(f'qc-{k}', cmd, R / f'auto-qc-{k}.log', env, stall=3600) != 0: return s.block(f'qc gen {k} failed')
            s.mark(G, 'qc')
        # 3 trainer-format pack (hash-verified hardlinks) + data statistics
        if not s.stage_ok(G, 'mkpack'):
            pk = Path(G['pack'])
            with s.lease_ctx(f'mkpack-{k}'):  # 1 export unit: must not run on top of a timing-sensitive test
                r = subprocess.run([s.py, str(R / 'mkpack.py'), str(qout), str(pk)], capture_output=True, text=True, errors='replace')
            if r.returncode != 0 or 'ok' not in (r.stdout or ''): return s.block(f'mkpack gen {k}: {(r.stderr or "")[-300:]}')
            try:
                sp = json.loads((qout / 'manifest.json').read_text())['splits']
                G['data'] = {'train_rows': sp['train']['rows'], 'val_rows': sp['validation']['rows'],
                             'excluded_or_duplicate': sp['train']['excluded_or_duplicate'] + sp['validation']['excluded_or_duplicate'],
                             'dup_share': round(sp['train']['excluded_or_duplicate'] / max(1, sp['train']['rows'] + sp['train']['excluded_or_duplicate']), 4)}
                import numpy as np
                a = np.memmap(Path(G['pack']) / 'train.btd', dtype=np.uint8, mode='r').reshape(-1, 32)
                idx = np.random.default_rng(1).integers(0, a.shape[0], 400000)
                sc = np.ascontiguousarray(a[np.sort(idx), 24:26]).view('<i2').ravel().astype(np.int32)
                G['data'].update({'score_abs_median': int(np.median(np.abs(sc))), 'share_abs_lt100': round(float((np.abs(sc) < 100).mean()), 3),
                                  'share_abs_gt600': round(float((np.abs(sc) > 600).mean()), 3), 'score_mean': round(float(sc.mean()), 1)})
            except Exception as ex: G['data'] = {'stats_error': str(ex)[:120]}
            s.L(f'gen {k} data: {G["data"]}'); s.mark(G, 'mkpack')
        # 4 training pack list: this generation + previous fresh packs (more data, as measured: fresh data in fine-tune role helps)
        if 'train_packs' not in G:
            G['train_packs'] = s.pool_packs(k, G, V['prev']); s.save()
        tp = R / f'pack-auto-{k}-train'
        if not s.stage_ok(G, 'trainpack'):
            s.build_trainpack(G['train_packs'], tp)
            s.mark(G, 'trainpack')
        # candidates of this generation. A: recipe C (init h512-p16).  W: warm start from the champion at generation start (controlled A/B, same data/epochs/lr)
        if 'recipes' not in G:
            ck = s.champ_ckpt(s.st['champion'])
            if k >= NEW_RECIPES_FROM and ck: G['recipes'] = s.recipes_gen12(k, G)
            else:
                if k >= NEW_RECIPES_FROM: s.L(f'gen {k}: champion checkpoint missing -> FALLBACK to the legacy p16 recipes (no warm candidates possible)')
                G['recipes'] = [{'tag': '', 'init': 'p16', 'lam': 0.25}] + ([{'tag': 'w', 'init': 'champion', 'lam': 0.0, 'lr': 0.0001}] if ck else []) + \
                               [{'tag': 'f', 'init': 'p16', 'lam': 0.0}]  # f = score-only target (reference projects found game-result blending costly)
            G['start_ckpt'] = ck; s.save()
        for rc_ in G['recipes']:
            s.do_cand(k, G, V, rc_, s.pool_dir(k, G, V, rc_, tp))
        if k >= NEW_RECIPES_FROM: s.close_gen(k, G)

    # ---- data pools ('prev'): pool(prev) = this generation's pack + the packs of up to `prev` most recent earlier generations (>= 5) whose manifest exists.
    # Train rows come from all pool packs, validation rows ONLY from this generation's pack. Legacy variants use VARIANTS[v]['prev'] (one pool per generation);
    # generation >= 12 recipes carry their own 'prev' (c0/v1/v3: 4, v2: 2) -> a second pool directory pack-auto-<k>-train-p2 is built for v2.
    def pool_packs(s, k, G, prev):
        packs = [G['pack']]
        xf = s.R / 'auto' / f'POOL_EXCLUDE_{k}'   # optional (owner, e.g. Gen15 depth isolation): comma-separated earlier generations that must NOT enter this generation's pool
        excl = {int(x) for x in xf.read_text().replace(',', ' ').split() if x.strip().isdigit()} if xf.exists() else set()
        for j in range(k - 1, 4, -1):
            if len(packs) > prev: break
            if j in excl: continue
            pj = s.st['gens'].get(str(j), {}).get('pack')
            if pj and Path(pj, 'manifest.json').exists(): packs.append(pj)
        return packs

    @staticmethod
    def pool_rows(packs):  # number of TRAIN rows of a pool
        n = 0
        for p in packs:
            m = json.loads(Path(p, 'manifest.json').read_text()); n += sum(f['rows'] for f in m['files'] if f['split'] == 'train')
        return n

    def build_trainpack(s, packs, tp):
        tp = Path(tp); tp.mkdir(exist_ok=True); files = []
        for i, p in enumerate(packs):
            m = json.loads(Path(p, 'manifest.json').read_text())
            for f in m['files']:
                if f['split'] == 'train' or (f['split'] == 'validation' and i == 0):
                    dn = f'p{i}-{f["file"]}'; d = tp / dn
                    if not d.exists(): os.link(Path(p) / f['file'], d)
                    files.append({'file': dn, 'rows': f['rows'], 'sha256': f['sha256'], 'split': f['split']})
        (tp / 'manifest.json').write_text(json.dumps({'format': 'BTDATA1', 'record_bytes': 32, 'files': files,
                                                      'release_approved': False, 'status': 'quarantine-own-selfplay'}, indent=1))

    def pool_dir(s, k, G, V, rc_, tp):
        prev = rc_.get('prev')
        if prev is None or prev == V['prev']: return tp  # legacy recipes and recipes whose pool equals the generation's pool
        G.setdefault('pools', {})
        key = str(prev); d = s.R / f'pack-auto-{k}-train-p{prev}'
        if key not in G['pools']: G['pools'][key] = s.pool_packs(k, G, prev); s.save()
        if not s.stage_ok(G, f'trainpack_p{prev}'):
            s.build_trainpack(G['pools'][key], d); s.mark(G, f'trainpack_p{prev}')
        return d

    def recipes_gen12(s, k, G):
        """Generation >= 12: four warm champion-init candidates, pure lambda 0 (score-only) targets, everything else (seed 6, batch 16384, QAT, lr-final-ratio 0.1) as before.
        c0 = control {lr 2e-4, 20 epochs, pool prev 4};  v1 = lower lr 1e-4;  v2 = smaller pool prev 2 with epochs scaled so that the number of optimizer steps equals c0's
        (epochs_v2 = round(20 * ceil(rows_prev4 / batch) / ceil(rows_prev2 / batch)), from the manifests' TRAIN rows);  v3 = small game-result share lambda 0.1.
        p16-init controls ('' lam .25 and 'f' lam 0) only every 4th generation from 16 (k % 4 == 0 and k >= 16)."""
        base = {'init': 'champion', 'lam': 0.0, 'lr': 2e-4, 'epochs': 20, 'prev': 4}
        rows4 = s.pool_rows(s.pool_packs(k, G, 4)); rows2 = s.pool_rows(s.pool_packs(k, G, 2))
        steps4 = base['epochs'] * max(1, math.ceil(rows4 / TRAIN_BATCH)); ep2 = max(1, round(steps4 / max(1, math.ceil(rows2 / TRAIN_BATCH))))
        G['recipe_audit'] = {'rows_prev4': rows4, 'rows_prev2': rows2, 'steps_c0': steps4, 'epochs_v2': ep2, 'steps_v2': ep2 * max(1, math.ceil(rows2 / TRAIN_BATCH))}
        recs = [dict(base, tag='c0'), dict(base, tag='v1', lr=1e-4), dict(base, tag='v2', prev=2, epochs=ep2), dict(base, tag='v3', lam=0.1)]
        recs = [{'tag': r['tag'], **{kk: r[kk] for kk in ('init', 'lam', 'lr', 'epochs', 'prev')}} for r in recs]
        if k % 4 == 0 and k >= 16: recs += [{'tag': '', 'init': 'p16', 'lam': 0.25}, {'tag': 'f', 'init': 'p16', 'lam': 0.0}]
        steps_ref = s.st['gens'].get('14', {}).get('recipe_audit', {}).get('steps_c0', 69220)   # optional tag 'c0s': c0 with epochs scaled to the SAME number of optimizer steps as Gen14 c0 (rows/steps control for depth isolation)
        recs.append({'tag': 'c0s', **{kk: base[kk] for kk in ('init', 'lam', 'lr', 'prev')}, 'epochs': max(1, round(steps_ref / max(1, math.ceil(rows4 / TRAIN_BATCH))))})
        recs = [r for r in recs if r['tag'] != 'c0s' or (s.R / 'auto' / f'RECIPES_{k}').exists() and 'c0s' in (s.R / 'auto' / f'RECIPES_{k}').read_text()]   # never part of the default set
        rf = s.R / 'auto' / f'RECIPES_{k}'   # optional (owner): comma-separated recipe tags to run (e.g. 'c0' only); default = all as before
        if rf.exists():
            keep = {x for x in rf.read_text().replace(',', ' ').split()}; recs = [r for r in recs if r['tag'] in keep] or recs
        return recs

    def close_gen(s, k, G):
        """Generation-level reject accounting for k >= 12 (reject() does not count per candidate there): a generation in which NO candidate was promoted and at
        least one candidate was a sporting rejection (H0 / INCONCLUSIVE) counts as exactly ONE reject (st['rejects'] += 1, once: G['reject_counted']).
        A generation with a promotion counts none (st['rejects'] was reset by the promotion); technical failures are never counted."""
        if 'reject_counted' in G: return
        cands = G.get('cands', {})
        if any(str(c.get('final', '')).startswith('PROMOTED') for c in cands.values()): G['reject_counted'] = False; s.save(); return
        if any(c.get('final') in ('H0', 'INCONCLUSIVE') for c in cands.values()):
            s.st['rejects'] += 1; G['reject_counted'] = True
            fin = ', '.join('%s=%s' % (n, c.get('final')) for n, c in cands.items())
            s.L(f'gen {k}: no candidate promoted ({fin}) -> ONE reject (rejects={s.st["rejects"]})')
        else: G['reject_counted'] = False
        s.save()

    def do_cand(s, k, G, V, rc_, tp):
        R = s.R; name = f'h512-a{k}{rc_["tag"]}'; run = R / name
        C = G.setdefault('cands', {}).setdefault(name, {'done': [], 'tech': 0})
        if rc_['tag'] == '' and not C['done'] and G.get('done') and 'train' in G['done']:  # migrate generation-5 state of the first orchestrator version
            C['done'] = [x for x in G['done'] if x in ('train', 'export', 'sprt_fixed', 'sprt_stc')]
            for kk in ('fixed', 'stc', 'sha256', 'fixed_timeout', 'stc_timeout'):
                if kk in G: C[kk] = G[kk]
        if C.get('final'): return
        champ = s.st['champion']; sd = R / 'sprt'; sd.mkdir(exist_ok=True)
        init = str(R / 'h512-p16/best.pt') if rc_['init'] == 'p16' else G.get('start_ckpt')
        if not init or not Path(init).exists():
            C['final'] = 'SKIPPED'; s.save(); return s.reject(k, C, name, f'init checkpoint missing ({rc_["init"]})', {}, count=False)
        # 5 train
        if 'train' not in C['done']:
            s.gate()
            cmd = [s.py, '-u', str(s.tools / 'nnue_train.py'), '--pack', str(tp), '--out', str(run), '--hidden', '512', '--arch', '2',
                   '--bucket-scheme', '1', '--qat', '--epochs', str(rc_.get('epochs', V['epochs'])), '--batch', str(TRAIN_BATCH), '--lr', str(rc_.get('lr', V['lr'])),
                   '--lr-final-ratio', '0.1', '--wdl-lambda', str(rc_.get('lam', 0.25)), '--save-best', '--seed', '6', '--device', 'cuda',
                   '--owner-approved-gpu', '--stream-chunk-rows', '262144', '--save-every-epoch', '--init-checkpoint', init]  # 2026-12-20: epoch-XX.pt kept for averaging/best-vs-last studies (does not change training)
            s.aside(run); t0 = time.time()
            if s.run(f'train-{name}', cmd, R / f'auto-train-{name}.log', limit=7200, stall=1500) != 0 or not (run / 'best.pt').exists():
                return s.block(f'train {name} failed')
            C['train_seconds'] = round(time.time() - t0); C['init'] = rc_['init']; C['lam'] = rc_.get('lam', 0.25); C['epochs'] = V['epochs']; C['lr'] = V['lr']
            if 'epochs' in rc_: C['epochs'] = rc_['epochs']; C['lr'] = rc_['lr']; C['prev'] = rc_.get('prev'); C['recipe'] = dict(rc_)  # generation >= 12 recipes record what they really used
            try:
                mt = [json.loads(x) for x in (run / 'metrics.jsonl').read_text().splitlines() if x.strip()]
                C['val_loss_last'] = mt[-1].get('val_loss', mt[-1])
            except Exception: pass
            C['done'].append('train'); s.save()
        # 6 export + gates; every mandatory field must be present AND pass (missing field = failure, never a pass)
        bnn = R / f'{name}.bnn'; q3 = R / f'{name}-q3.json'
        if 'export' not in C['done']:
            s.gate()
            cmd = [s.py, '-u', str(s.tools / 'nnue_export.py'), '--run', str(run), '--pack', str(tp), '--checkpoint', 'best.pt', '--out', str(bnn),
                   '--report', str(q3), '--engine', s.rc1, '--fast-validation']
            rc = s.run(f'export-{name}', cmd, R / f'auto-export-{name}.log', limit=3600, stall=900)
            ok, why = False, 'no report'
            if rc == 0 and q3.exists() and bnn.exists():
                try:
                    d = json.loads(q3.read_text()); g = d['q3_gates']; ec = d['engine_cross_check']
                    fid = [v for k2, v in g.items() if k2.startswith('Q3_FID')]
                    binding = [v for k2, v in g.items() if isinstance(v, bool) and 'binding only without QAT' not in k2]
                    ok = ec['mismatches'] == 0 and ec['positions'] > 0 and len(fid) >= 1 and all(binding) and d.get('qat_run') is True
                    why = '' if ok else f'engine {ec} gates {g} qat {d.get("qat_run")}'
                except Exception as ex: why = f'report incomplete: {ex!r}'  # missing mandatory field -> failure
            if not ok: C['final'] = 'TECHNICAL'; s.save(); s.critical(f'{name}: export/Q3 gate failed (invalid net file): {why[:200]}')
            if False: return s.reject(k, C, name, f'export/Q3 gate failed: {why[:200]}', {}, count=False)
            C['sha256'] = sha(bnn); C['done'].append('export'); s.save()
        cand = {'name': name, 'bnn': str(bnn), 'run': str(run)}
        # 7 fixed-node SPRT vs champion (class H1/H0/INCONCLUSIVE/TECHNICAL; technical -> up to 2 repeats, state file resumes)
        if 'sprt_fixed' not in C['done']:
            s.gate(); base = f'{name}-vs-{champ["name"]}'; lg = sd / f'{base}.log'
            cmd = s.sprt_cmd(bnn, champ['bnn'], 'fixed', sd / f'{base}.jsonl', sd / f'{base}.pgn', 1500, 100)
            rc = s.run(f'sprt-fixed-{name}', cmd, lg, limit=FIXED_LIMIT, stall=900)
            C['fixed'] = s.verdict(lg, rc); C['fixed_vs'] = champ['name']
            if C['fixed'][0] == 'TECHNICAL' and C['tech'] < 2:
                C['tech'] += 1; s.L(f'{name} fixed-node test TECHNICAL (rc {rc}), repeat {C["tech"]}/2'); s.save(); return s.block(f'sprt fixed technical {name}')
            C['done'].append('sprt_fixed'); s.save()
        if C['fixed'][0] != 'H1':
            C['final'] = C['fixed'][0]; return s.reject(k, C, name, f'fixed-node SPRT {C["fixed"][0]}', {}, count=C['fixed'][0] in ('H0', 'INCONCLUSIVE'))
        # 8 STC confirmation (alone on the CPU)
        if 'sprt_stc' not in C['done']:
            s.gate(); base = f'{name}-vs-{champ["name"]}-stc'; lg = sd / f'{base}.log'
            cmd = s.sprt_cmd(bnn, champ['bnn'], 'stc', sd / f'{base}.jsonl', sd / f'{base}.pgn', 300, 60)
            rc = s.run(f'sprt-stc-{name}', cmd, lg, limit=STC_LIMIT, stall=900)
            C['stc'] = s.verdict(lg, rc)
            if C['stc'][0] == 'TECHNICAL' and C['tech'] < 2:
                C['tech'] += 1; s.L(f'{name} STC TECHNICAL (rc {rc}), repeat {C["tech"]}/2'); s.save(); return s.block(f'sprt stc technical {name}')
            C['done'].append('sprt_stc'); s.save()
        stc = C['stc']
        if stc[0] in ('H0', 'TECHNICAL'):
            C['final'] = stc[0]; return s.reject(k, C, name, f'STC {stc[0]}', {}, count=stc[0] == 'H0')
        full = stc[0] == 'H1'
        if not full and not (stc[2] and stc[2]['elo'] > 0):
            C['final'] = 'INCONCLUSIVE'; return s.reject(k, C, name, f'STC inconclusive, estimate not positive {stc[2]}', {}, count=True)
        # 9 promote. full = fixed-node H1 AND STC H1. provisional = fixed-node H1, STC inconclusive with positive estimate (working teacher, NOT confirmed)
        ev = {'fixed_node': C['fixed'], 'stc_3+0.03': stc, 'vs': champ['name'], 'q3': str(q3), 'confirmation': 'full' if full else 'provisional',
              'init': rc_['init'], 'wdl_lambda': rc_.get('lam', 0.25), 'train_seconds': C.get('train_seconds'), 'val_loss_last': C.get('val_loss_last'), 'data': G.get('data'), 'teacher': G['teacher_name']}
        if 'epochs' in rc_: ev['recipe'] = dict(rc_)  # generation >= 12
        s.promote(k, cand, ev); C['final'] = 'PROMOTED-' + ev['confirmation'].upper()
        s.st['champion']['confirmation'] = ev['confirmation']
        s.st['rejects'] = 0; s.st['spsa_done'] = False; s.st['promos_since_ext'] = s.st.get('promos_since_ext', 0) + 1
        if full: s.st['confirmed'] = dict(s.st['champion']); s.st['prov_count'] = 0
        else: s.st['prov_count'] = s.st.get('prov_count', 0) + 1
        s.result(k, 'PROMOTED-' + ev['confirmation'].upper(), name, ev); s.L(f'gen {k}: PROMOTED ({ev["confirmation"]}) {name} over {champ["name"]}')
        if not full and s.st['prov_count'] >= 2: s.long_confirm(k)

    def long_confirm(s, k):
        # guard against creeping degradation: after 2 unconfirmed promotions the working champion must beat the last fully confirmed one (STC H1) or is reverted
        ch = s.st['champion']; cf = s.st.get('confirmed')
        if not cf or cf['name'] == ch['name']: return
        s.gate(); sd = s.R / 'sprt'; base = f'confirm-{ch["name"]}-vs-{cf["name"]}'; lg = sd / f'{base}.log'
        cmd = s.sprt_cmd(ch['bnn'], cf['bnn'], 'stc', sd / f'{base}.jsonl', sd / f'{base}.pgn', 500, 150)
        rc = s.run(f'long-confirm-{ch["name"]}', cmd, lg, limit=5400, stall=900); v = s.verdict(lg, rc)
        if v[0] == 'H1':
            s.st['champion']['confirmation'] = 'full'; s.st['confirmed'] = dict(s.st['champion']); s.st['prov_count'] = 0
            s.result(k, 'CONFIRMED', ch['name'], {'vs': cf['name'], 'verdict': v})
        elif v[0] == 'TECHNICAL': s.result(k, 'TECHNICAL-NOT-COUNTED', ch['name'], {'long_confirm': v})
        else:
            s.result(k, 'REVERTED-TO-CONFIRMED', ch['name'], {'vs': cf['name'], 'verdict': v, 'to': cf['name']})
            s.st['champion'] = dict(cf); s.st['prov_count'] = 0; s.st['rejects'] += 1
        s.save()

    def reject(s, k, G, name, why, ev, count=True):
        # count=False: technical failure (export gate, test time-out/kill) - NOT a sporting result, does not feed the SPSA trigger
        # generation >= 12: sporting rejections are counted once per GENERATION in close_gen(), not per candidate (4 candidates would make rejects jump by 4)
        if count and k < NEW_RECIPES_FROM: s.st['rejects'] += 1
        s.result(k, 'REJECTED' if count else 'TECHNICAL-NOT-COUNTED', name, {'why': why, 'fixed': G.get('fixed'), 'stc': G.get('stc'), 'class': G.get('final')})
        s.L(f'gen {k}: REJECTED {name}: {why}; champion stays {s.st["champion"]["name"]}'); s.save()

    def progress(s):
        s.st['last_progress'] = time.time()
        try: s.result(s.st.get('gen', 0), 'STATUS', '-', {'stage': (s.st.get('child') or {}).get('stage'), 'champion': s.st['champion']['name'],
                                                          'confirmation': s.st['champion'].get('confirmation'), 'rejects': s.st['rejects'], 'free_gb': round(s.free_gb(), 1)})
        except Exception as e: s.L(f'progress failed: {e}')

    def block(s, why):
        raise Blocked(why)

    def critical(s, why):
        """Owner rule 2026-12-20: damaged training data, wrong teacher, invalid net file or faulty checkpoint must STOP the chain safely (no retry, no next generation, no restart by the watchdog).
        Non-critical technical problems (disk space, selfplay worker failures, test infrastructure) keep the retry/continue behaviour."""
        msg = f'CRITICAL HALT: {why}'; s.L(msg)
        (s.A / 'HALT_CRITICAL').write_text(time.strftime('%F %T ') + msg + '\nReview required: fix the cause, then delete auto/HALT_CRITICAL and auto/PAUSE.\n')
        (s.A / 'PAUSE').write_text('HOLD: ' + msg + ' (delete auto/HALT_CRITICAL and auto/PAUSE after review)')
        s.st['halted'] = True; s.st['critical'] = {'why': why, 'time': now()}; s.save(); sys.exit(3)

    def check_teacher(s, k, G):
        ch = s.st['champion']; t = Path(G['teacher'])
        if not t.is_file(): s.critical(f'gen {k}: teacher net missing: {t}')
        if G.get('teacher_name') == ch['name'] and ch.get('sha256') and sha(t) != ch['sha256']: s.critical(f'gen {k}: teacher file hash differs from champion {ch["name"]} ({sha(t)[:12]} vs {ch["sha256"][:12]})')

    def result(s, k, status, name, ev):
        rec = {'time': now(), 'gen': k, 'candidate': name, 'status': status, 'evidence': ev, 'champion_after': s.st['champion']['name']}
        with (s.A / 'results.jsonl').open('a', encoding='utf-8') as f: f.write(json.dumps(rec) + '\n')
        try:
            doc = s.W / 'bt-nr/docs/V0.5/N6-GEN2-AUTO-LOG-2026-12-16.md'
            lines = [json.loads(x) for x in (s.A / 'results.jsonl').read_text(encoding='utf-8').splitlines()]
            t = ['# N6 Gen-2 automatic campaign log (quarantine; no release, no Lichess, no main)', '',
                 'Automatically generated by `tools/n6_gen2_auto.py`. Each row: candidate vs the champion at that time; fixed-node 25k SPRT [0,15] then STC 3+0.03 SPRT [0,15] (gate: not H0).', '',
                 '| time | gen | candidate | status | evidence | champion after |', '|---|---|---|---|---|---|']
            for r in lines: t.append(f'| {r["time"]} | {r["gen"]} | {r["candidate"]} | {r["status"]} | `{json.dumps(r["evidence"])[:300]}` | {r["champion_after"]} |')
            doc.write_text('\n'.join(t) + '\n', encoding='utf-8')
            g = ['git', '-C', str(s.W / 'bt-nr')]
            subprocess.run(g + ['add', str(doc)], capture_output=True)
            subprocess.run(g + ['commit', '-m', f'N6 Gen-2 auto: gen {k} {name} {status}\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc'], capture_output=True)
            subprocess.run(g + ['push', '-q', 'origin', 'claude/n6-nnue-repair'], capture_output=True, timeout=120)
        except Exception as e: s.L(f'result doc/push failed (non fatal): {e}')

    def refuse_duplicate(s):
        """DUPLICATE-ORCHESTRATOR protection. take_lock = OS file lock auto/orch.lock.mutex (held for the process lifetime, released by the OS at death, so no
        stale-lock race) + auto/orch.lock/pid.txt (also honoured: a live legacy holder without the mutex, identified by pid AND command line 'n6_gen2_auto')."""
        if take_lock(s.A / 'orch.lock', expect='n6_gen2_auto'): return False
        try: who = (s.A / 'orch.lock' / 'pid.txt').read_text().strip()
        except Exception: who = '?'
        msg = f'REFUSING to start: another live orchestrator holds auto/orch.lock (pid {who}); this process (pid {os.getpid()}) exits without touching anything'
        print(msg); s.L(msg); return True

    def reap_orphan_child(s):
        """On (re)start: the child recorded in state.json by a previous, dead orchestrator is an orphan. It is killed ONLY if the process with that pid still has the
        recorded command-line signature (child_status == 'match'); never by name. Mismatch (pid reused), unreadable or legacy records (no signature) are NOT killed."""
        ch = s.st.get('child')
        if not ch: return
        st, det = child_status(ch)
        if st == 'match': s.kill_tree(ch['pid']); s.L(f'orphan child pid {ch["pid"]} ({ch.get("stage")}) verified by command line and killed')
        elif st == 'gone': s.L(f'recorded child pid {ch.get("pid")} ({ch.get("stage")}) is already gone')
        else:
            s.L(f'recorded child pid {ch.get("pid")} ({ch.get("stage")}) NOT killed: {st} ({det}); check it manually')
            s.st['orphan_unverified'] = {'pid': ch.get('pid'), 'stage': ch.get('stage'), 'why': st, 'time': now()}
        s.st['child'] = None

    def main(s):
        if s.refuse_duplicate(): return
        import atexit; atexit.register(lambda: release_lock(s.A / 'orch.lock'))
        if s.sf.exists():
            try: s.st = json.loads(s.sf.read_text())  # re-read: a previous orchestrator may have saved after our __init__
            except Exception: pass
        s.init_state()
        # adopt: a child recorded by a previous (dead) orchestrator belongs to us -> kill before resuming, but only after verifying its command line
        s.reap_orphan_child()
        s.st.pop('waiting_lease', None); s.st.pop('lease_wait_exceeded', None)
        s.st.pop('blocked', None); s.st.pop('halted', None)
        ch = s.st['champion']
        if 'confirmation' not in ch:  # champions promoted by the first orchestrator version: full only if its STC was H1; c4 = trusted chain baseline
            stc = (ch.get('evidence') or {}).get('stc_3+0.03') if isinstance(ch.get('evidence'), dict) else None
            ch['confirmation'] = 'full' if ch['name'] == 'h512-c4' or (stc and stc[0] == 'H1') else 'provisional'
        if 'confirmed' not in s.st:
            if ch['confirmation'] == 'full': s.st['confirmed'] = dict(ch)
            else:
                c4 = s.R / 'h512-c4.bnn'; s.st['confirmed'] = {'name': 'h512-c4', 'bnn': str(c4), 'sha256': sha(c4), 'confirmation': 'full'}
                s.st['prov_count'] = max(1, s.st.get('prov_count', 0))
        s.st['acked'] = ['COORD-CODEX-20261216-2107-01', 'COORD-CODEX-20261216-2109-02', 'COORD-CODEX-20261216-2117-03', 'COORD-CODEX-20261216-2121-04', 'COORD-CODEX-20261216-2125-05']
        s.save(); s.L(f'orchestrator start pid {os.getpid()} champion {ch["name"]} ({ch["confirmation"]}), confirmed baseline {s.st["confirmed"]["name"]}')
        while True:
            k = s.st['gen']
            s.side_stages(k)
            pg = s.st['gens'].get(str(k - 1))
            if pg and pg.get('teacher_name') == s.st['champion']['name'] and k >= 10 and not (s.R / 'auto' / f'ALLOW_GEN_{k}').exists():
                # review guard (owner order 2026-12-17): a generation whose candidates were ALL rejected must be reviewed before the next one starts
                (s.R / 'auto' / 'PAUSE').write_text(f'HOLD: gen {k-1} produced no promotion; review required (create auto/ALLOW_GEN_{k} to continue)'); s.L(f'review guard: no new generation {k} without auto/ALLOW_GEN_{k}')
                s.gate()
            if str(k) not in s.st['gens']: s.new_gen(k)
            try: s.do_gen(k)
            except Blocked as e:
                if re.match(r'(qc gen|mkpack gen|train )', str(e)): s.critical(f'gen {k}: {e}')   # damaged data / faulty checkpoint: halt safely, no retry, no next generation
                # technical failure: retry the resumable stages (3 x, 5 min apart); then skip the generation, NOT counted as sporting rejection
                G = s.st['gens'][str(k)]; G['tech_retries'] = G.get('tech_retries', 0) + 1; s.L(f'TECHNICAL failure gen {k}: {e} (retry {G["tech_retries"]}/3)'); s.save()
                if G['tech_retries'] < 3: time.sleep(120); continue
                s.result(k, 'TECHNICAL-NOT-COUNTED', f'h512-a{k}', {'why': str(e)})
                if k >= NEW_RECIPES_FROM: s.close_gen(k, G)  # sporting rejections of candidates that did finish still count once
            s.st['gen'] = k + 1; s.save()


def spawn_detached(py, args, out):
    """Start a process that is NOT in our process tree (taskkill /T of the orchestrator must not kill the watchdog and vice versa):
    powershell Start-Process exits right away, so the child's parent is gone."""
    a = ' '.join('"%s"' % x for x in args)
    ps = (f"$p = Start-Process -FilePath '{py}' -ArgumentList '{a}' -RedirectStandardOutput '{out}.out' -RedirectStandardError '{out}.err' "
          "-WindowStyle Hidden -PassThru; $p.PriorityClass = 'BelowNormal'")
    subprocess.run(['powershell', '-NoProfile', '-Command', ps], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


_MUTEX_FILES = {}   # lock dir -> open file object holding the OS byte lock for the lifetime of the process


def _os_mutex(d):
    """Exclusive non-blocking OS lock on <d>.mutex (msvcrt byte lock; released by the OS when the process dies, however it dies). False if another process holds it."""
    import msvcrt
    key = str(d)
    if key in _MUTEX_FILES: return True  # this process already owns it
    f = open(str(d) + '.mutex', 'a+b')
    try:
        f.seek(0, 2)
        if f.tell() == 0: f.write(b'x'); f.flush()
        f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError: f.close(); return False
    _MUTEX_FILES[key] = f; return True


def take_lock(d, expect=None):
    """Single-instance lock. Race-free: the OS file lock <d>.mutex is the arbiter (only its holder ever creates/renames the lock dir), the dir <d>/pid.txt stays for
    readers (scheduler, watchdog). A pid.txt that names ANOTHER live process (a legacy holder that does not use the mutex) also refuses; when `expect` is given the
    live pid must additionally have that text in its command line, otherwise the pid was reused by an unrelated process and the lock is stale."""
    d = Path(d)
    if not _os_mutex(d): return False
    if d.exists():
        try: pid = int((d / 'pid.txt').read_text().strip())
        except Exception: pid = -1
        if pid > 0 and pid != os.getpid() and pid_alive(pid):
            cl = proc_cmdline(pid) if expect else None
            if not expect or cl is None or expect.lower() in cl.lower():
                f = _MUTEX_FILES.pop(str(d), None)
                if f: f.close()  # releases the OS lock again
                return False
        try: os.rename(d, str(d) + f'.stale-{os.getpid()}-{int(time.time())}')
        except OSError:
            shutil.rmtree(d, ignore_errors=True)
    try: d.mkdir(exist_ok=True); (d / 'pid.txt').write_text(str(os.getpid())); return True
    except OSError:
        f = _MUTEX_FILES.pop(str(d), None)
        if f: f.close()
        return False


def release_lock(d):
    try:
        if int((Path(d) / 'pid.txt').read_text()) == os.getpid(): shutil.rmtree(d, ignore_errors=True)
    except Exception: pass
    f = _MUTEX_FILES.pop(str(Path(d)), None)
    if f:
        try: f.close()
        except Exception: pass


def pid_alive(pid):
    import ctypes
    k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h: return False
    code = ctypes.c_ulong(); k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
    return code.value == 259  # STILL_ACTIVE


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True)
    Auto(ap.parse_args()).main()
