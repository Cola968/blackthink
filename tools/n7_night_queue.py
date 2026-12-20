#!/usr/bin/env python3
"""Night queue (owner rule 2026-12-20, valid for all following nights): 22:20-09:00, at most FOUR CPU threads in total for all Blackthink tasks (owner order 2026-12-20 21:15: Lichess is PAUSED at night, so this queue uses all 4: 4 concurrent fixed-node games = 4 threads, Codex none), no GPU training (except the one-time Gen14 Mirror extension to 22:40, owned by n7_gen14_mirror_chain), no exclusive NPS/TC benchmarks.
Fixed criteria (set before the data existed, never changed afterwards): fixed 25,000 nodes/move, same engine (n7.exe) and Hash for both sides, independent openings (balanced_8ply_confirm for net tests,
rand8-6000 for search arms), colour-swapped pairs, SPRT [0,+15] alpha=beta=0.05 min 30 / max 400 pairs for NET tests (as the existing N7-A/orchestrator net criterion), SPRT [0,+5] max 3000 pairs for SEARCH arms.
Order: g14c0-vs-g13c0 (skipped if the orchestrator already recorded its own fixed-node result), g14m-vs-g14c0, g14m avg3/avg5/last20 vs g14c0, best confirmed mirror vs g13c0, then the open search arms.
Jobs run in <=40 min slices (sprt.py --state resumes exactly), priorities are re-evaluated after every slice, hard stop 09:00 (own process trees killed with taskkill /T, states stay resumable).
Safety: GPU temp/fan/power logged every 60 s to night/monitor.csv (stop at >80 C), WHEA events since start checked every 5 min (any -> all tests stop, night/HALT written). Status: night/status.json."""
import ast, csv, datetime as dt, json, os, re, subprocess, sys, time
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; N = R / 'n7'; Q = N / 'night'; Q.mkdir(exist_ok=True); sys.path.insert(0, str(W / 'bt-nr/tools'))
from n6_leases import Lease
os.environ['PATH'] = str(W / 'llvm-mingw-20261202-ucrt-x86_64/bin') + os.pathsep + os.environ['PATH']
PY = str(W / 'pytorch-v05-cu132/Scripts/python.exe'); ENG_NET = str(N / 'build/n7.exe'); ENG_SEARCH = str(R / 'codex-window/6fde27f1263f/build/blackthink.exe')
O_NET = str(W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply_confirm.txt'); O_SEARCH = str(N / 'openings-rand8-6000.txt'); O_FINAL = str(N / 'openings-final-3000.txt')   # lines 3000-5999 of rand8-6000: never used by any arm (arms use idx<3000)
import hashlib
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
G13 = R / 'champions/h512-a13c0.bnn'
START = dt.time(22, 20); END = dt.time(9, 0); CONC = 4; SLICE = 40 * 60
RES = Q / 'results.jsonl'; STATUS = Q / 'status.json'; MON = Q / 'monitor.csv'; LOGF = Q / 'queue.log'
def L(m): open(LOGF, 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n')
def in_night(now=None):
    t = (now or dt.datetime.now()).time(); return t >= START or t < END
def deadline():
    n = dt.datetime.now(); d = n.replace(hour=9, minute=0, second=0, microsecond=0)
    return d + dt.timedelta(days=1) if n.time() >= END and n.time() >= START else d
def results():
    d = {}
    if RES.exists():
        for l in RES.read_text(encoding='utf-8').splitlines(): r = json.loads(l); d[r['job']] = r
    return d
def a14c0():
    for p in (R / 'h512-a14c0.bnn', R / 'champions/h512-a14c0.bnn'):
        if p.exists(): return p
def orch_fixed14():
    try:
        c = json.loads((R / 'auto/state.json').read_text())['gens']['14']['cands']['h512-a14c0']; return c.get('fixed')
    except Exception: return None
def net_jobs():
    g14c = a14c0(); j = []
    if g14c and not orch_fixed14(): j.append(('g14c0-vs-g13c0', g14c, G13))
    mir = N / 'h512-n7a-g14m.bnn'
    if mir.exists() and g14c: j.append(('g14m-vs-g14c0', mir, g14c))
    for nm in ('avg3', 'avg5', 'last20'):
        p = N / f'h512-n7a-g14m-{nm}.bnn'
        if p.exists() and g14c: j.append((f'g14m-{nm}-vs-g14c0', p, g14c))
    # best CONFIRMED mirror candidate (H1 vs Gen14 c0) vs Gen13 c0
    res = results(); conf = []
    for nm, p in (('g14m', mir), ('g14m-avg3', N / 'h512-n7a-g14m-avg3.bnn'), ('g14m-avg5', N / 'h512-n7a-g14m-avg5.bnn'), ('g14m-last20', N / 'h512-n7a-g14m-last20.bnn')):
        r = res.get(f'{nm}-vs-g14c0'.replace('g14m-g14m', 'g14m') if nm != 'g14m' else 'g14m-vs-g14c0')
        if r and 'H1' in r.get('verdict', '') and p.exists(): m = re.search(r'Elo ([+-][\d.]+)', r.get('final', '')); conf.append((float(m.group(1)) if m else 0, nm, p))
    seen = {}; out = []   # identical net files (same sha256 of candidate+base) are tested once
    for name, cand, base in j:
        k = (sha(cand), sha(base))
        if k in seen: L(f'dedupe: {name} identical files to {seen[k]} -> not tested twice'); continue
        seen[k] = name; out.append((name, cand, base))
    j = out
    allm = []   # SELECTED mirror candidate = highest point estimate vs c0 (>0); final confirmation with never-used openings, same criteria
    for nm, p in (('g14m', mir), ('g14m-avg3', N / 'h512-n7a-g14m-avg3.bnn'), ('g14m-avg5', N / 'h512-n7a-g14m-avg5.bnn'), ('g14m-last20', N / 'h512-n7a-g14m-last20.bnn')):
        r = res.get(f'{nm}-vs-g14c0')
        if r and p.exists():
            m = re.search(r'Elo ([+-][\d.]+)', r.get('final', ''))
            if m and float(m.group(1)) > 0: allm.append((float(m.group(1)), nm, p))
    if allm and g14c and not any(n.endswith('-vs-g14c0') and n not in res for n, _, _ in j):
        allm.sort(reverse=True); b = allm[0]; j.append((f'FINAL-{b[1]}-vs-g14c0', b[2], g14c, 'final')); j.append((f'FINAL-{b[1]}-vs-g13c0', b[2], G13, 'final'))
    return j
def arm_defs():
    src = (W / 'bt-nr/tools/n7_search_screen.py').read_text(encoding='utf-8'); i = src.index('ARMS = ['); k = src.index('def done()')
    return ast.literal_eval(src[i + len('ARMS = '):k].strip())
def monitor_once():
    try:
        o = subprocess.run(['nvidia-smi', '--query-gpu=temperature.gpu,fan.speed,power.draw,utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=20).stdout.strip().split(', ')
        row = [time.strftime('%F %T')] + o
        new = not MON.exists()
        with open(MON, 'a', newline='') as f:
            w = csv.writer(f)
            if new: w.writerow(['time', 'gpu_temp_c', 'fan_pct', 'power_w', 'gpu_util'])
            w.writerow(row)
        return float(o[0])
    except Exception: return 0.0
WHEA_T0 = dt.datetime.now()
def whea():
    r = subprocess.run(['powershell', '-NoProfile', '-Command', f"(Get-WinEvent -FilterHashtable @{{LogName='System';ProviderName='Microsoft-Windows-WHEA-Logger';StartTime=[datetime]'{WHEA_T0:%Y-%m-%d %H:%M:%S}'}} -ErrorAction SilentlyContinue | Measure-Object).Count"], capture_output=True, text=True, timeout=120)
    try: return int(r.stdout.strip() or 0)
    except Exception: return 0
def killtree(pid): subprocess.run(['taskkill', '/F', '/T', '/PID', str(pid)], capture_output=True)
def run_slice(name, cmd, log, until, kind):
    """Runs one sprt.py slice under a lease (2 units), monitors temp/WHEA, kills the own process tree at slice end / 09:00 / alarm. Returns (rc|None, alarm)."""
    t_end = min(time.time() + SLICE, until.timestamp()); alarm = None; last_who = time.time()
    units = int(cmd[cmd.index('--concurrency') + 1])
    with Lease(R, 'cpu_fixed', units=units, owner='n7_night_queue', note=f'night {name}', max_hold=SLICE + 900, timeout=3600):
        with open(log, 'a', encoding='utf-8') as f: p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=str(W))
        STATUS.write_text(json.dumps({'job': name, 'kind': kind, 'pid': p.pid, 'slice_end': time.strftime('%F %T', time.localtime(t_end)), 'updated': time.strftime('%F %T')}))
        while True:
            try: return p.wait(timeout=60), alarm
            except subprocess.TimeoutExpired: pass
            temp = monitor_once()
            if temp > 80: alarm = f'GPU temp {temp}'
            if time.time() - last_who > 300:
                last_who = time.time()
                if whea() > 0: alarm = 'WHEA event'
            if alarm or time.time() >= t_end: killtree(p.pid); p.wait(); return None, alarm
def record(name, log, extra=None):
    lines = Path(log).read_text(encoding='utf-8', errors='replace').splitlines(); fin = [l for l in lines if l.startswith('final')][-1:]; ver = [l for l in lines if l.startswith('verdict')][-1:]
    if not ver: return False
    r = {'job': name, 'final': fin[0] if fin else '', 'verdict': ver[0], 'time': time.strftime('%F %T')}; r.update(extra or {})
    open(RES, 'a', encoding='utf-8').write(json.dumps(r) + '\n'); L(f'RESULT {name}: {r["final"]} | {r["verdict"]}'); return True
def sprt_cmd(eng, cand_opts, base_opts, openings, pgn, state, max_pairs, elo1):
    c = [PY, '-u', str(W / 'bt-nr/tools/sprt.py'), '--candidate', eng, '--baseline', eng, '--concurrency', str(CONC), '--max-pairs', str(max_pairs), '--min-pairs', '30', '--elo0', '0', '--elo1', str(elo1), '--alpha', '0.05', '--beta', '0.05',
         '--nodes', '25000', '--openings', openings, '--pgn', str(pgn), '--state', str(state)]
    for x in cand_opts: c += ['--cand-opt', x]
    for x in base_opts: c += ['--base-opt', x]
    return c
def exports_pending():
    # mirror finished but the averaging/export chain is not done: exports use 1 thread -> tests use 3 meanwhile (<=4 total)
    lg = N / 'chain-avg-g14m.log'
    return (R / 'h512-n7a-g14m' / 'epoch-20.pt').exists() and not (lg.exists() and lg.read_text(errors='replace').rstrip().endswith('done'))
def pick():
    res = results()
    for jb in net_jobs():
        name, cand, base = jb[:3]
        if name in res: continue
        return ('net', name, sprt_cmd(ENG_NET, [f'EvalFile={cand}', 'Hash=64'], [f'EvalFile={base}', 'Hash=64'], O_FINAL if len(jb) > 3 else O_NET, Q / f'{name}.pgn', Q / f'{name}.state.jsonl', 400, 15), Q / f'{name}.log')
    sres = {}
    sr = N / 'search-screen/results.jsonl'
    if sr.exists():
        for l in sr.read_text(encoding='utf-8').splitlines(): r = json.loads(l); sres[r['arm']] = r
    S = N / 'search-screen'
    for name, c, b, parent in arm_defs():
        if name in sres or (parent and not (parent in sres and 'H1' in sres[parent]['verdict'])): continue
        if not Path(ENG_SEARCH).exists(): return None
        cmd = sprt_cmd(ENG_SEARCH, [f'EvalFile={G13}'] + c, [f'EvalFile={G13}'] + b, O_SEARCH, S / f'{name}.pgn', S / f'{name}.state.jsonl', 3000, 5)
        return ('arm', name, cmd, S / f'{name}.log')
    return None
def main():
    L(f'queue start pid {os.getpid()}; window {START}-{END}; threads: {CONC} (rule: <=4 total incl. Lichess 2)')
    last_mon = 0; stopped_day = False
    while True:
        now = dt.datetime.now()
        if (Q / 'HALT').exists(): L('HALT file present: stopped, resume only after manual review'); return 4
        if not in_night(now):
            pf = R / 'lichess' / 'PAUSE'
            if pf.exists() and pf.read_text().startswith('night queue'): pf.unlink(); L('Lichess PAUSE removed (day)')
            time.sleep(120); continue
        if not stopped_day:   # first pass of the night: stop MY day screening script (4 threads) incl. its sprt/engine tree; its sprt state is resumable (nothing is lost), the night queue continues the same arms with 2 threads
            out = subprocess.run(['powershell', '-NoProfile', '-Command', "Get-CimInstance Win32_Process | ?{ $_.CommandLine -match 'n7_search_screen\\.py' -and $_.Name -match 'python' } | %{ $_.ProcessId }"], capture_output=True, text=True).stdout.split()
            for pid in out: killtree(int(pid)); L(f'day screening script stopped (pid {pid}); not restarted automatically (restart after the 09:20 exclusive stage)')
            stopped_day = True
        # guard: no night work while the GPU training extension (one-time, until 22:40) or its export is still using the machine -> the lease manager serialises (cpu_fixed vs gpu_train without overlap policy)
        (R / 'lichess' / 'PAUSE').write_text('night queue: all four threads for the fixed-node campaign (owner 2026-12-20)\n')
        job = pick()
        if not job:
            STATUS.write_text(json.dumps({'job': None, 'note': 'nothing eligible (waiting for nets / searches done)', 'updated': time.strftime('%F %T')})); monitor_once(); time.sleep(120); continue
        kind, name, cmd, log = job
        CONC_NOW = 3 if exports_pending() else 4
        cmd = [x if x != '4' or cmd[i - 1] != '--concurrency' else str(CONC_NOW) for i, x in enumerate(cmd)]
        until = deadline()
        if time.time() >= until.timestamp(): time.sleep(120); continue
        L(f'slice {kind} {name}')
        rc, alarm = run_slice(name, cmd, log, until, kind)
        if alarm:
            (Q / 'HALT').write_text(time.strftime('%F %T ') + f'ALARM {alarm}: all productive tests stopped; states are resumable\n'); L(f'ALARM {alarm} -> HALT'); return 5
        if rc == 0:
            if not record(name, log) and kind == 'net': L(f'{name}: rc 0 but no verdict line')
            if kind == 'arm':
                sr = N / 'search-screen/results.jsonl'; lines = Path(log).read_text(encoding='utf-8', errors='replace').splitlines(); fin = [l for l in lines if l.startswith('final')][-1:]; ver = [l for l in lines if l.startswith('verdict')][-1:]
                if ver: open(sr, 'a', encoding='utf-8').write(json.dumps({'arm': name, 'rc': 0, 'final': fin[0] if fin else '', 'verdict': ver[0], 'time': time.strftime('%F %T'), 'night': True}) + '\n')
        elif rc is not None: L(f'{name} failed rc {rc}: pausing 10 min, retrying next pick'); time.sleep(600)
if __name__ == '__main__': sys.exit(main())
