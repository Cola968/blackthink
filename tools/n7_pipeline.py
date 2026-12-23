#!/usr/bin/env python3
"""Staged feature test pipeline (owner approval 2026-12-22).   usage: n7_pipeline.py day | night
Queue: gen2-run/pipeline/queue.jsonl, one JSON per line: {id, cand, base, cand_opts, base_opts, net, kind: "strength"|"speed"}.
DAY (09:00-22:00, fixed 25k nodes):
  S0 determinism   : 10 positions x 100k nodes twice; speed candidates must additionally equal the baseline move/score/nodes.
  S1 100 pairs     : dropped only if Elo < -25        S2 extended to 300 pairs: dropped only if Elo < -12   (screening only rejects)
  S3 fresh openings: SPRT [0,+5], alpha=beta=0.05, up to all 5700 pairs; undecided stays "undecided" (no 6000-game cap)
  S4 -> appended to night.jsonl (independent openings, time control).  Speed candidates skip S1-S3 (neutral fixed Elo is expected).
  Next to GPU training only after the reproducibility check passed; trainer loss > 15 % (2 windows), GPU > 82 C or free RAM < 2.5 GB
  SUSPENDS the match (never the training); it resumes when the training is over.
NIGHT (22:20-08:40): night.jsonl, 2 concurrent games, 1 thread per engine, no GPU, exclusive; resumable; manifest with hashes per job."""
import shutil
import ctypes, datetime as dt, hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; Q = R / 'pipeline'; Q.mkdir(exist_ok=True)
sys.path.insert(0, str(W / 'bt-nr/tools')); import n6_leases as nl
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); NOWIN = 0x08000000; BELOW = 0x4000; CONC = 12
OPEN = R / 'n7/openings-rand8-6000.txt'; NIGHT_OPEN = R / 'n7/openings-final-3000.txt'
def L(m): open(Q / 'pipeline.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def jl(p): return [json.loads(l) for l in p.read_text(encoding='utf-8').splitlines() if l.strip()] if p.exists() else []
def jr(p, d=None): return json.loads(p.read_text(encoding='utf-8')) if p.exists() else d
def jw(p, o): p.write_text(json.dumps(o, indent=1), encoding='utf-8')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ps(cmd): return subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, text=True, creationflags=NOWIN).stdout.strip()
def tree(pid):
    rows = [tuple(map(int, l.split())) for l in ps("Get-CimInstance Win32_Process | %{ \"$($_.ProcessId) $($_.ParentProcessId)\" }").splitlines() if l.strip()]
    out = [pid]
    for p in out: out += [c for c, par in rows if par == p and c not in out]
    return out
def suspend(pid, on):
    k, n = ctypes.windll.kernel32, ctypes.windll.ntdll
    for p in tree(pid):
        h = k.OpenProcess(0x0800, False, p)
        if h: (n.NtSuspendProcess if on else n.NtResumeProcess)(ctypes.c_void_p(h)); k.CloseHandle(h)
def free_ram_gb():
    class M(ctypes.Structure): _fields_ = [('l', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(x, ctypes.c_ulonglong) for x in ('tp', 'ap', 'tpf', 'apf', 'tv', 'av', 'ex')]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.ap / 2**30
def cpu_times():
    v = [ctypes.c_ulonglong() for _ in range(3)]; ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, v)); return v[0].value, v[1].value + v[2].value
def gpu():
    try: return [float(x) for x in subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,temperature.gpu,memory.used', '--format=csv,noheader,nounits'], capture_output=True, text=True, creationflags=NOWIN, timeout=10).stdout.split(',')]
    except Exception: return [0.0, 0.0, 0.0]
def training():
    """(holder of a gpu_train lease or None, metrics.jsonl of the run that is training right now or None)"""
    h = [d for d in nl._leases(nl._dirs(str(R))) if d['kind'] == 'gpu_train' and d['pid'] != os.getpid()]
    m = [p for p in list(R.glob('*/metrics.jsonl')) + list(R.glob('n7/*/metrics.jsonl')) if time.time() - p.stat().st_mtime < 45]
    return (h[0] if h else None), (max(m, key=lambda p: p.stat().st_mtime) if m else None)
def rate(metrics, since=None, until=None):
    """steps/s over log intervals (gaps > 60 s ignored); since/until are elapsed_s bounds"""
    r = [x for x in (json.loads(l) for l in metrics.read_text().splitlines()[-600:]) if 'elapsed_s' in x and 'step' in x]
    r = [x for x in r if (since is None or x['elapsed_s'] >= since) and (until is None or x['elapsed_s'] <= until)]
    d = [(b['step'] - a['step'], b['elapsed_s'] - a['elapsed_s']) for a, b in zip(r, r[1:]) if 0 < b['elapsed_s'] - a['elapsed_s'] < 60 and b['step'] > a['step']]
    s, t = sum(x for x, _ in d), sum(y for _, y in d)
    return (s / t if t >= 20 else None), (r[-1]['elapsed_s'] if r else None)
def overlap(on):
    p = R / 'leases/policy.json'; pol = jr(p, {}); pol['match_overlap'] = {'enabled': on, 'max_units': CONC, 'day_start': '09:00', 'day_end': '22:00', 'approved': 'owner 2026-12-22'}; jw(p, pol)
def sprt(job_dir, name, spec, extra, openings, pairs, conc, guard=True, deadline=None):
    """Run one match; monitors and, next to training, suspends it if the trainer slows down. Returns the parsed final line or None."""
    c = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', spec['cand'], '--baseline', spec['base']]
    for side, key in (('--cand-opt', 'cand_opts'), ('--base-opt', 'base_opts')):
        for o in [f"EvalFile={spec['net']}", 'Hash=64'] + spec.get(key, []): c += [side, o]
    c += extra + ['--concurrency', str(conc), '--max-pairs', str(pairs), '--openings', str(openings), '--pgn', str(job_dir / f'{name}.pgn'), '--state', str(job_dir / f'{name}.state.jsonl')]
    log = job_dir / f'{name}.log'; before = log.stat().st_size if log.exists() else 0   # only this run's output counts
    with open(log, 'a') as f: p = subprocess.Popen(c, stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=BELOW | NOWIN)
    ref = None; bad = 0; paused = False; idle, total = cpu_times()
    while p.poll() is None:
        time.sleep(5 if deadline else 30)
        if deadline and dt.datetime.now() >= deadline:
            for q in reversed(tree(p.pid)): subprocess.run(['taskkill', '/F', '/PID', str(q)], capture_output=True, creationflags=NOWIN)
            return None
        if not guard: continue
        held, m = training(); g = gpu(); i2, t2 = cpu_times(); load = 100 * (1 - (i2 - idle) / max(t2 - total, 1)); idle, total = i2, t2; ram = free_ram_gb(); now_rate = None
        if held and m:
            now_rate, last = rate(m, since=(rate(m)[1] or 0) - 90)
            if ref is None: ref = rate(m, until=(last or 0) - 120)[0]
            bad = bad + 1 if ref and now_rate and now_rate < 0.85 * ref else 0
        open(Q / 'monitor.csv', 'a').write(f'{time.strftime("%F %T")},{name},{load:.0f},{g[0]:.0f},{g[1]:.0f},{g[2]:.0f},{ram:.1f},{now_rate or ""},{ref or ""},{int(paused)}\n')
        if not paused and held and (bad >= 4 or g[1] > 82 or ram < 2.5): suspend(p.pid, True); paused = True; L(f'PAUSED {name}: trainer {now_rate} vs {ref} steps/s, GPU {g[1]} C, RAM {ram:.1f} GB')
        elif paused and not held: suspend(p.pid, False); paused = False; bad = 0; L(f'RESUMED {name}')
    new = log.read_bytes()[before:].decode(errors='replace').splitlines()
    finals = [l for l in new if l.startswith('final:')]
    if not finals: return None
    x = re.search(r'pairs\s+(\d+) games.*?Elo ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\].*forfeits c/b (\d+)/(\d+)', finals[-1])
    said = [l for l in new if l.startswith('verdict:')]   # the SPRT decision is not part of the 'final:' line
    v = 'H1' if said and 'H1' in said[-1] else 'H0' if said and 'H0' in said[-1] else 'undecided'
    return dict(verdict=v, line=finals[-1], pairs=int(x[1]), elo=float(x[2]), lo=float(x[3]), hi=float(x[4]), forf=int(x[5]))
def lease(owner, note):   # jump: while a training holds the GPU the queued timed tests cannot run anyway, so a match need not queue behind them
    return nl.Lease(str(R), 'cpu_fixed', units=CONC, owner=owner, note=note, max_hold=2 * 3600, timeout=24 * 3600, jump=bool(training()[0]))
def engine(exe, opts, net, fen, nodes=100000):
    p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1, creationflags=NOWIN)
    def tx(s): p.stdin.write(s + '\n'); p.stdin.flush()
    tx(f'setoption name EvalFile value {net}'); tx('setoption name Hash value 64')
    for o in opts: k, v = o.split('='); tx(f'setoption name {k} value {v}')
    tx('isready')
    while 'readyok' not in p.stdout.readline(): pass
    tx('position fen ' + fen); tx(f'go nodes {nodes}'); last = ''
    while True:
        l = p.stdout.readline()
        if not l: raise RuntimeError('engine died')
        if l.startswith('info') and ' score ' in l and ' pv ' in l: last = l
        if l.startswith('bestmove'): break
    tx('quit'); p.wait(10); return (l.split()[1], re.search(r'nodes (\d+)', last)[1], re.search(r'score (\S+ -?\d+)', last)[1])
def stage0(spec):
    d = json.load(open(R / 'release-test/equality-fens.json')); fens = [f if isinstance(f, str) else f.get('fen') for f in (d if isinstance(d, list) else list(d.values()))][:10]
    for fen in fens:
        a = engine(spec['cand'], spec.get('cand_opts', []), spec['net'], fen)
        if a != engine(spec['cand'], spec.get('cand_opts', []), spec['net'], fen): return 'not deterministic'
        if spec.get('kind') == 'speed' and a != engine(spec['base'], spec.get('base_opts', []), spec['net'], fen): return 'parity differs from baseline'
    return None
def to_night(spec, why):
    with open(Q / 'night.jsonl', 'a', encoding='utf-8') as f: f.write(json.dumps(dict(spec, id=spec['id'] + '-tc', tc='10+0.1', max_pairs=3000, elo0=0, elo1=5, why=why)) + '\n')
def day_step(long_ok=True):
    """one stage of one candidate; breadth first (lowest stage first). Returns False if nothing is left."""
    todo = []
    for spec in jl(Q / 'queue.jsonl'):
        st = jr(Q / spec['id'] / 'status.json', {'stage': 0})
        if 'verdict' not in st and (long_ok or st['stage'] < 3): todo.append((st['stage'], spec, st))   # long SPRT chunks yield to waiting planned work
    if not todo: return False
    stage, spec, st = min(todo, key=lambda t: t[0]); d = Q / spec['id']; d.mkdir(exist_ok=True)
    op = OPEN.read_text().split('\n'); (Q / 'screen.txt').write_text('\n'.join(op[:300]) + '\n'); (Q / 'main.txt').write_text('\n'.join(x for x in op[300:] if x) + '\n')
    if stage == 0:
        with lease('match-pipeline', f"S0 {spec['id']}"): bad = stage0(spec)
        st.update(stage=1, s0=bad or 'ok', sha={k: sha(spec[k]) for k in ('cand', 'base', 'net')})
        if bad: st['verdict'] = 'failed-s0: ' + bad
        elif spec.get('kind') == 'speed': st['verdict'] = 'to-night'; to_night(spec, 'speed candidate with parity')
    else:
        with lease('match-pipeline', f"S{stage} {spec['id']}"):
            if stage in (1, 2): r = sprt(d, 'screen', spec, ['--nodes', '25000', '--min-pairs', str(100 if stage == 1 else 300), '--no-sprt-stop'], Q / 'screen.txt', 100 if stage == 1 else 300, CONC)
            else:
                total = len((Q / 'main.txt').read_text().split('\n')) - 1; done = len(jl(d / 'sprt.state.jsonl'))
                r = sprt(d, 'sprt', spec, ['--nodes', '25000', '--elo0', '0', '--elo1', '5'], Q / 'main.txt', min(total, done + 1000), CONC)
        if not r: st['verdict'] = 'error: no final line, see log'
        else:
            st[f's{stage}'] = r
            if r['forf']: st['verdict'] = 'failed: candidate forfeit'
            elif stage == 1: st['stage'] = 2; st.update({'verdict': 'dropped-s1'} if r['elo'] < -25 else {})
            elif stage == 2: st['stage'] = 3; st.update({'verdict': 'dropped-s2'} if r['elo'] < -12 else {})
            else:
                if r['verdict'] == 'H1': st['verdict'] = 'H1-fixed'
                elif r['verdict'] == 'H0': st['verdict'] = 'H0-fixed'
                elif r['pairs'] >= total: st['verdict'] = 'undecided-fixed'
                if st['verdict'] == 'H1-fixed': to_night(spec, 'passed fixed-node SPRT')
    jw(d / 'status.json', st); L(f"{spec['id']} stage {stage}: {st.get('verdict') or 'continues'} {st.get(f's{stage}', {}).get('line', '') if stage else st.get('s0')}")
    return True
def repro():
    """Reproducibility/interference check before matches may run next to training: identical fixed-node match isolated and in parallel."""
    st = jr(Q / 'repro.json', {}); d = Q / 'repro'; d.mkdir(exist_ok=True)
    if 'verdict' in st: return
    spec = jl(Q / 'queue.jsonl')[0]; op = OPEN.read_text().split('\n'); (d / 'open.txt').write_text('\n'.join(op[:200]) + '\n')
    ex = ['--nodes', '25000', '--min-pairs', '200', '--no-sprt-stop']
    held, m = training()
    if 'iso' not in st and not held:
        with lease('match-repro', 'isolated half'): r = sprt(d, 'iso', spec, ex, d / 'open.txt', 200, CONC, guard=False)
        st['iso'] = r['line'] if r else None
    elif 'iso' in st and held and m and held.get('note', '').startswith('train'):
        before, last = rate(m)
        if not before or gpu()[0] < 30: return
        overlap(True)
        with lease('match-repro', 'parallel half'):
            t0 = time.time(); r = sprt(d, 'par', spec, ex, d / 'open.txt', 200, CONC)
        during = rate(m, since=last)[0]; games = lambda n: {j['idx']: [g.split('\n\n', 1)[1] for g in j['pgn']] for j in jl(d / f'{n}.state.jsonl')}
        same = games('iso') == games('par'); loss = None if not during else 1 - during / before
        st.update(par=r['line'] if r else None, identical_games=same, trainer_loss=loss, match_seconds=round(time.time() - t0))
        st['verdict'] = 'pass' if same and loss is not None and loss <= 0.15 else 'fail' if (not same or (loss or 0) > 0.15) else 'inconclusive'
        overlap(st['verdict'] == 'pass'); L(f'overlap check: {st["verdict"]} identical={same} trainer loss={loss}')
        if st['verdict'] == 'inconclusive': del st['verdict']
    jw(Q / 'repro.json', st)
import n7_away
def day():
    L('day runner started')
    while True:
        try:
            now = dt.datetime.now().time()
            if (Q / 'STOP').exists(): return
            if n7_away.active() or dt.time(9, 0) <= now < dt.time(21, 40):
                waiting = [x for x in nl._tickets(nl._dirs(str(R))) if x['pid'] != os.getpid()]
                repro()
                if training()[0] and jr(Q / 'repro.json', {}).get('verdict') != 'pass': time.sleep(60); continue
                if not day_step(long_ok=not waiting or bool(training()[0])): time.sleep(120)
                else: time.sleep(5)
            else: time.sleep(600)
        except TimeoutError: time.sleep(60)
        except Exception as e: L(f'ERROR {e!r}'); time.sleep(600)
def pid_runs(pid):
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
    if not h: return False
    code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(h)); return code.value == 259
def done_job(i): f = Q / i / 'status.json'; return f.exists() and 'verdict' in jr(f)
def night_pick(jobs):
    """first job that is not finished and whose entry condition is decided; a job with a failed condition is closed as skipped"""
    for j in jobs:
        if done_job(j['id']): continue
        req = j.get('requires')
        if req:
            if not done_job(req['job']): continue
            m = re.search(r'\[([+-][\d.]+), ', jr(Q / req['job'] / 'status.json').get('line', ''))
            if not m or float(m[1]) <= req['lower_bound_above']:
                (Q / j['id']).mkdir(exist_ok=True); jw(Q / j['id'] / 'status.json', dict(verdict='skipped', line=f"entry condition not met ({req['job']} lower bound {m[1] if m else 'missing'})")); L(f"night {j['id']}: skipped, entry condition not met"); continue
        return j
    return None
def night_extras(end):
    """after the last match: independent test-set games on four CPU threads (auto/SILENT), stopped at the morning deadline, resumable"""
    O = R / 'n7/testset'; tries = O / 'night-tries'
    if (O / 'games-done').exists() or (tries.exists() and int(tries.read_text()) >= 3) or dt.datetime.now() + dt.timedelta(minutes=20) > end: return
    if any(not done_job(x['id']) for x in jl(Q / 'night.jsonl')): return
    O.mkdir(parents=True, exist_ok=True); tries.write_text(str(int(tries.read_text()) + 1 if tries.exists() else 1)); L('night: test-set generation started')
    with open(O / 'generate.log', 'a') as f: p = subprocess.Popen([PY, '-u', str(W / 'bt-nr/tools/n7_testset_job.py'), 'generate'], stdout=f, stderr=subprocess.STDOUT, cwd=str(W), creationflags=BELOW | NOWIN)
    while p.poll() is None and dt.datetime.now() < end: time.sleep(30)
    if p.poll() is None:
        for q in reversed(tree(p.pid)): subprocess.run(['taskkill', '/F', '/PID', str(q)], capture_output=True, creationflags=NOWIN)
        L('night: test-set generation stopped at the morning deadline (finished blocks are kept)')
    else:
        L(f'night: test-set generation ended rc={p.returncode}')
        if p.returncode == 0: (O / 'games-done').write_text(time.strftime('%F %T'))
def night():
    L('night runner started'); (Q / 'night.pid').write_text(str(os.getpid()))
    while True:
        now = dt.datetime.now(); t = now.time()
        if (Q / 'STOP').exists(): return
        ov = jr(Q / 'night_end.json', {}).get('until'); ov = dt.datetime.fromisoformat(ov) if ov else None   # owner: one-night extension
        ov = ov if ov and dt.timedelta(0) < ov - now < dt.timedelta(hours=14) else None
        import n7_dayext
        if n7_dayext.active() or n7_away.active() or not (t >= dt.time(22, 20) or t < dt.time(8, 30) or ov): time.sleep(60); continue   # away window: the autopilot owns the nights
        end = now.replace(hour=8, minute=40, second=0, microsecond=0)
        if end <= now: end += dt.timedelta(days=1)
        if ov: end = ov
        if shutil.disk_usage(str(R)).free < 75 * 2**30: L('night: less than 75 GB free, no new job'); time.sleep(600); continue
        j = night_pick(jl(Q / 'night.jsonl'))
        if not j: night_extras(end); time.sleep(600); continue
        d = Q / j['id']; d.mkdir(exist_ok=True)
        if ps("@(Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | Where-Object { $_.CommandLine -match 'sprt\\.py' }).Count") not in ('0', ''): L('night: another match process is still running, waiting'); time.sleep(120); continue
        lk = nl.acquire(str(R), 'cpu_tc', owner='night-tc', note=j['id'], timeout=60, pid=os.getpid())
        if not lk:
            # a night-suspended trainer keeps its gpu_train lease: then run without a lease, but only if nothing else is active
            other = [x for x in nl._leases(nl._dirs(str(R))) if x['kind'] != 'gpu_train']
            guard_train = (R / 'auto/GPU_GUARD.json').exists() and len(other) < len(nl._leases(nl._dirs(str(R))))
            if other or guard_train or gpu()[0] >= 10 or ps("@(Get-Process blackthink,engine,bt_selfplay -ErrorAction SilentlyContinue).Count") != '0': time.sleep(120); continue
        r = None; err = None
        try:
            sh = lambda p: subprocess.run(['git', '-C', str(W / p), 'rev-parse', 'HEAD'], capture_output=True, text=True, creationflags=NOWIN).stdout.strip()
            jw(d / 'manifest.json', dict(job=j, started=time.strftime('%F %T'), sha={k: sha(j[k]) for k in ('cand', 'base', 'net')}, tools_commit=sh('bt-nr'), concurrency=2))
            op = NIGHT_OPEN.read_text().split('\n'); (d / 'openings.txt').write_text('\n'.join(x for x in op if x) + '\n')
            if lk:
                import threading
                stop = threading.Event()
                def beat():
                    while not stop.wait(20): nl.heartbeat(str(R), 'cpu_tc', os.getpid())
                threading.Thread(target=beat, daemon=True).start()
            extra = ['--nodes', str(j['nodes']), '--no-sprt-stop', '--min-pairs', str(j['max_pairs']), '--elo0', str(j['elo0']), '--elo1', str(j['elo1'])] if 'nodes' in j else ['--tc', j['tc'], '--elo0', str(j['elo0']), '--elo1', str(j['elo1'])]
            r = sprt(d, 'tc', j, extra, d / 'openings.txt', j['max_pairs'], 2, guard=False, deadline=end)
            if lk: stop.set()
            if r: jw(d / 'status.json', dict(r, finished=time.strftime('%F %T'))); L(f"night {j['id']}: {r['line']}")
        except Exception as e: err = repr(e)
        finally:
            if lk: nl.release(str(R), 'cpu_tc', os.getpid())
        if not r and dt.datetime.now() < end:   # not the morning deadline: a crash or a missing result; bounded retry, the sprt state file keeps finished pairs
            f = d / 'attempts'; n = int(f.read_text()) + 1 if f.exists() else 1; f.write_text(str(n)); L(f"night {j['id']}: attempt {n} ended without result ({err})")
            if n >= 2: jw(d / 'status.json', dict(verdict='failed', line=f'two attempts without result: {err}'))
            time.sleep(60)
if __name__ == '__main__': {'day': day, 'night': night}[sys.argv[1]]()
