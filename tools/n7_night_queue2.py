#!/usr/bin/env python3
"""Night/day continuation queue v2 (2026-12-21). Replaces the arm logic of n7_night_queue.py (which idled 03:44-09:00 because every remaining arm needed an H1 parent) but re-uses its
slice runner (lease + temperature/WHEA monitor + HALT file + hard stop). Work comes from a PRE-APPROVED manifest (n7/night/work-queue.json): priority-ordered fixed-node SPRT jobs, optional `requires` (names that must have H1),
`fallback` jobs (also pre-approved by the owner, run only when nothing of lower priority number is eligible). Rules: no budget growth (max_pairs is fixed in the manifest), every idle period is logged with its cause (night/idle.log),
technical failures are retried at most 2x (10 min pause, stderr/log tail saved in night/failures.log) and then skipped so later jobs continue, a job whose state file is already used by a running process is not started twice, a preflight
(`--preflight`, also run at start) estimates whether the approved work covers the whole window.
Modes: night (22:20-09:00, 4 threads, writes the Lichess PAUSE as before) and --day (09:20-21:50, 12 threads, Lichess untouched, still lease-controlled)."""
import argparse, datetime as dt, json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_night_queue as q
from n6_leases import status as lease_status
R, N, Q = q.R, q.N, q.Q
MAN = Q / 'work-queue.json'; ST = Q / 'queue2-state.json'; IDLE = Q / 'idle.log'; FAIL = Q / 'failures.log'
ENG = {k: str(R / 'fastcheck' / f'build-{k}' / 'blackthink.exe') for k in ('OA', 'OB', 'OD')}; ENG['N7'] = str(N / 'build/n7.exe')   # N7 = Mirror engine for pure net tests
def P(x): return x if Path(x).is_absolute() else str(N / x)
SEC_PER_PAIR = 1.2   # measured on the night queue at 4 threads (3000 pairs ~ 1 h incl. slice restarts); scaled by 4/conc below
def L(m): q.L('[q2] ' + m)
def load():
    jobs = json.loads(MAN.read_text(encoding='utf-8')); return sorted(jobs, key=lambda j: (j.get('fallback', False), j['prio']))
def state(): return json.loads(ST.read_text()) if ST.exists() else {}
def save(s): ST.write_text(json.dumps(s))
def running(pattern):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', f"(Get-CimInstance Win32_Process | ?{{$_.CommandLine -like '*{pattern}*' -and $_.Name -match 'python'}}).Count"], capture_output=True, text=True).stdout.strip()
    return r not in ('', '0')
def eligible(jobs, res, st):
    ok, why = [], []
    for j in jobs:
        n = j['name']
        if n in res: continue
        if st.get(n, {}).get('fails', 0) >= 3: why.append(f'{n}: failed 3x (see failures.log)'); continue
        miss = [r for r in j.get('requires', []) if not (r in res and 'H1' in res[r].get('verdict', ''))]
        if miss: why.append(f'{n}: waits for H1 of {miss}'); continue
        miss_f = [f for f in j.get('requires_file', []) if not Path(P(f)).exists()]
        if miss_f: why.append(f'{n}: waits for file {miss_f}'); continue
        if not Path(ENG[j['engine']]).exists(): why.append(f'{n}: engine {j["engine"]} not built yet'); continue
        if running(j['name'] + '.state.jsonl'): why.append(f'{n}: already running'); continue
        ok.append(j)
    return ok, why
def cmd(j, conc):
    net = str(N / 'h512-n7a-g14m-avg3.bnn') if j.get('net', 'avg3') == 'avg3' else str(R / 'champions/h512-a13c0.bnn')
    cnet, bnet = (P(j['cand_net']), P(j['base_net'])) if 'cand_net' in j else (net, net)
    d = Q / 'q2'; d.mkdir(exist_ok=True)
    c = q.sprt_cmd(ENG[j['engine']], [f'EvalFile={cnet}', 'Hash=64'] + j.get('cand', []), [f'EvalFile={bnet}', 'Hash=64'] + j.get('base', []), str(N / j['openings']), d / f'{j["name"]}.pgn', d / f'{j["name"]}.state.jsonl', j['max_pairs'], j.get('elo1', 5))
    c[c.index('--concurrency') + 1] = str(conc); return c, d / f'{j["name"]}.log'
def preflight(conc, until):
    jobs = load(); res = q.results(); st = state(); ok, why = eligible(jobs, res, st)
    now = dt.datetime.now(); hours_left = 10 + 40 / 60 if not q.in_night(now) and conc == 4 else max(0.0, (until - now).total_seconds() / 3600)   # outside the night window: assess the coming night (22:20-09:00 = 10.7 h)
    est = lambda j: j['max_pairs'] * SEC_PER_PAIR * 4 / conc / 3600
    core = sum(est(j) for j in ok if not j.get('fallback')); fb = sum(est(j) for j in ok if j.get('fallback'))
    msg = f'PREFLIGHT {time.strftime("%F %T")}: window left {hours_left:.1f} h; eligible core work (upper bound, max pairs) {core:.1f} h + fallback {fb:.1f} h; ' + ('COVERED' if core + fb >= hours_left else f'NOT COVERED: {hours_left - core - fb:.1f} h without approved work') + '; blocked: ' + '; '.join(why)
    (Q / 'PREFLIGHT.txt').write_text(msg + '\n'); L(msg); return core + fb >= hours_left
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--day', action='store_true'); ap.add_argument('--preflight', action='store_true'); a = ap.parse_args()
    conc = 12 if a.day else 4; q.CONC = conc
    win = (lambda now: dt.time(9, 20) <= now.time() < dt.time(21, 50)) if a.day else q.in_night
    def until():
        n = dt.datetime.now()
        return n.replace(hour=21, minute=50, second=0, microsecond=0) if a.day else q.deadline()
    if a.preflight: preflight(conc, until()); return 0
    L(f'queue2 start pid {__import__("os").getpid()} mode {"day" if a.day else "night"} conc {conc}'); idle_since = None; cause = ''; pf = 0
    while True:
        if (Q / 'HALT').exists(): L('HALT present: stopped'); return 4
        now = dt.datetime.now()
        if not win(now):
            if not a.day:
                pf_ = R / 'lichess' / 'PAUSE'
                if pf_.exists() and pf_.read_text().startswith('night queue'): pf_.unlink(); L('Lichess PAUSE removed (day)')
            time.sleep(120); continue
        if not a.day: (R / 'lichess' / 'PAUSE').write_text('night queue: all four threads for the fixed-node campaign (owner 2026-12-20)\n')
        if time.time() - pf > 3600: preflight(conc, until()); pf = time.time()
        jobs = load(); res = q.results(); st = state(); ok, why = eligible(jobs, res, st)
        if not ok:
            c = '; '.join(why) or 'manifest empty'
            if idle_since is None: idle_since = time.time(); cause = c; L(f'IDLE start: {c}')
            q.STATUS.write_text(json.dumps({'job': None, 'note': 'idle: ' + c[:300], 'updated': time.strftime('%F %T')})); q.monitor_once(); time.sleep(120); continue
        if idle_since is not None:
            open(IDLE, 'a', encoding='utf-8').write(f'{time.strftime("%F %T", time.localtime(idle_since))} -> {time.strftime("%F %T")} {int(time.time() - idle_since)} s cause: {cause[:400]}\n'); idle_since = None
        j = ok[0]; c, log = cmd(j, conc)
        if time.time() >= until().timestamp(): time.sleep(120); continue
        L(f'slice {j["name"]} (prio {j["prio"]}{" fallback" if j.get("fallback") else ""})')
        try: rc, alarm = q.run_slice(j['name'], c, log, until(), 'arm')
        except Exception as e:   # e.g. lease wait timeout: log, keep the queue alive (no crash = no idle night)
            L(f'{j["name"]}: slice not run ({type(e).__name__}: {str(e)[:150]}); retry in 60 s'); time.sleep(60); continue
        if alarm: (Q / 'HALT').write_text(time.strftime('%F %T ') + f'ALARM {alarm}: all productive tests stopped; states are resumable\n'); L(f'ALARM {alarm} -> HALT'); return 5
        if rc == 0:
            if not q.record(j['name'], log): L(f'{j["name"]}: rc 0 but no verdict line')
        elif rc is not None:   # technical failure: keep evidence, retry at most 2x, then skip so later jobs continue
            s = st.get(j['name'], {}); s['fails'] = s.get('fails', 0) + 1; st[j['name']] = s; save(st)
            tail = Path(log).read_text(encoding='utf-8', errors='replace').splitlines()[-15:]
            open(FAIL, 'a', encoding='utf-8').write(f'{time.strftime("%F %T")} {j["name"]} rc {rc} fail #{s["fails"]}\n  ' + '\n  '.join(t[:200] for t in tail) + '\n')
            L(f'{j["name"]} failed rc {rc} (#{s["fails"]}); pause 10 min' + ('; giving up after 3rd failure' if s['fails'] >= 3 else '')); time.sleep(600)
if __name__ == '__main__': sys.exit(main())
