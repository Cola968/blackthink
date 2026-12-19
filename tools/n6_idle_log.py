"""Idle-time accounting: every 60 s sample CPU % and GPU %; GPU idle (<10 %) rows get a CAUSE. Output <out>/idle-YYYYMMDD.csv.
Usage: n6_idle_log.py [--root gen2-run] [--out <root>/idle] [--interval 60] [--samples N] | --summary [YYYYMMDD]
Read-only against <root> (auto/auto.log, auto/state.json, auto/PAUSE|NIGHT|STOP, leases/, ctl9/RUNNING). Start it yourself only by order."""
import argparse, csv, subprocess, time, json, os, sys
from pathlib import Path
DEF_ROOT = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\gen2-run')
HDR = ['time', 'cpu', 'gpu', 'gpu_idle', 'cause', 'detail']


def cpu_pct():
    try:
        import psutil; return float(psutil.cpu_percent(interval=1))
    except Exception: pass
    try:
        o = subprocess.run(['powershell', '-NoProfile', '-Command', '(Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average'], capture_output=True, text=True, timeout=30).stdout.strip()
        return float(o)
    except Exception: return -1.0


def gpu_pct():
    try:
        o = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=20).stdout.split()
        return float(o[0])
    except Exception: return -1.0


def cmdline(pid):
    try:
        return subprocess.run(['powershell', '-NoProfile', '-Command', f'(Get-CimInstance Win32_Process -Filter "ProcessId={int(pid)}").CommandLine'], capture_output=True, text=True, timeout=20).stdout.strip()[:160]
    except Exception: return ''


def tail(p, n=1):
    try: return Path(p).read_text(encoding='utf-8', errors='ignore').strip().splitlines()[-n:]
    except Exception: return []


def cause(R):
    """-> (cause, detail). Order: flags, foreign lease/lock holder, orchestrator state, unknown."""
    A = R / 'auto'
    for f in ('HOLD', 'PAUSE', 'NIGHT', 'STOP', 'HARD_LOCK', 'OWNER_QUIET'):
        if f == 'HOLD':
            t = ''.join(tail(A / 'PAUSE'));
            if t.upper().startswith('HOLD'): return 'pause_hold', t[:100]
            continue
        if (A / f).exists(): return f.lower(), ''.join(tail(A / f))[:100]
    try:
        sys.path.insert(0, str(Path(__file__).parent)); import n6_leases as nl
        pid = nl.ctl_running(R)
    except Exception: pid = None
    if pid:
        try:  # the orchestrator is queued behind this holder: report it as waiting_for_lease (exclusive TC block = intended, not a fault) with the holder named
            w = json.loads((A / 'state.json').read_text()).get('waiting_lease')
            if w: return 'waiting_for_lease', f"orch stage {w.get('stage')} wants {w.get('kind')} {w.get('waited_s')}s; holder pid {pid} {cmdline(pid)}"[:200]
        except Exception: pass
        return 'tc_or_lock_holder', f'pid {pid} {cmdline(pid)}'
    try:
        st = json.loads((A / 'state.json').read_text())
        if st.get('blocked') or st.get('halted'): return 'orch_blocked', str(st.get('blocked') or 'halted')[:100]
        w = st.get('waiting_lease')
        if w: return 'waiting_for_lease', f"stage {w.get('stage')} wants {w.get('kind')} for {w.get('waited_s')}s blockers {w.get('blockers')}"[:160]  # orchestrator queued behind a foreign holder
        ch = st.get('child')
        if ch: return 'gpu_stage_not_gpu', f"stage {ch.get('stage')} pid {ch.get('pid')}"  # child running but GPU idle: CPU stage (selfplay/sprt/export) or loading
    except Exception: pass
    return 'orch_between_stages_or_dead', ' | '.join(tail(A / 'auto.log'))[:120]


def sample(R, out):
    now = time.localtime(); c, g = cpu_pct(), gpu_pct(); idle = 0 <= g < 10
    ca, de = cause(R) if idle else ('', '')
    out.mkdir(parents=True, exist_ok=True); f = out / time.strftime('idle-%Y%m%d.csv', now); new = not f.exists()
    with open(f, 'a', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        if new: w.writerow(HDR)
        w.writerow([time.strftime('%F %T', now), c, g, int(idle), ca, de])
    return f


def summary(out, day=None, interval=1.0):
    f = out / f"idle-{day or time.strftime('%Y%m%d')}.csv"; cnt = {}; n = 0
    if not f.exists(): print('no data', f); return
    for r in csv.DictReader(open(f, encoding='utf-8')):
        n += 1
        if r['gpu_idle'] == '1': cnt[r['cause']] = cnt.get(r['cause'], 0) + 1
    print(f'{f.name}: {n} samples, GPU idle {sum(cnt.values())} ({sum(cnt.values()) * interval:.0f} min at 60 s sampling)')
    for k, v in sorted(cnt.items(), key=lambda x: -x[1]): print(f'  {k:32s} {v * interval:6.0f} min')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default=str(DEF_ROOT)); ap.add_argument('--out'); ap.add_argument('--interval', type=float, default=60)
    ap.add_argument('--samples', type=int, default=0, help='0 = run forever'); ap.add_argument('--summary', nargs='?', const='')
    a = ap.parse_args(); R = Path(a.root); out = Path(a.out) if a.out else R / 'idle'
    if a.summary is not None: summary(out, a.summary or None, a.interval / 60); sys.exit(0)
    i = 0
    while True:
        sample(R, out); i += 1
        if a.samples and i >= a.samples: break
        time.sleep(a.interval)
    summary(out, None, a.interval / 60)
