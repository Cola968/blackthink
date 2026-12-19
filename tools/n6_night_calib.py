#!/usr/bin/env python3
"""Quiet overnight external calibration (owner order 2026-12-18 23:xx).
Phases: A a10w vs a8f (10+0.1, confirm), B Singular on a10w, FREEZE (exe+net+options+sha256), D round-robin vs external engines
in chunks of 25 pairs (resumable via sprt --state) until the hard deadline. Max 4 concurrent games, 1 thread/engine, below-normal priority.
Measurements only: never promotes, never touches A8F / champion files. Holds ctl9/RUNNING (own pid)."""
import json, re, subprocess, sys, time, os, ctypes, threading, hashlib, shutil
from pathlib import Path
sys.path.insert(0, r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-nr\tools')
from n6_ctl_guard import acquire_ctl, release_ctl
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W/'gen2-run'; D = R/'calib-night-20261218'; D.mkdir(exist_ok=True)
NR = W/'bt-nr'
PY = str(W/'pytorch-v05-cu132/Scripts/python.exe'); EXE_SRC = W/'s1-build/bt-s1-q.exe'
OPEN = str(W/'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
DEADLINE = time.mktime(time.strptime(time.strftime('%Y-%m-%d') + ' 08:45', '%Y-%m-%d %H:%M'))
if DEADLINE < time.time(): DEADLINE += 86400
CONC = 4
ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)  # BELOW_NORMAL, inherited by children
def L(m):
    with open(D/'driver.log', 'a') as f: f.write(time.strftime('%F %T ') + m + '\n')
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
def final(tag):
    try:
        t = (D/f'{tag}.log').read_text().splitlines(); l = [x for x in t if x.startswith('final')][-1]
        return l, float(re.search(r'Elo ([+-][\d.]+)', l).group(1))
    except Exception: return None, None
def match(tag, exe, copts, opp, bopts, pairs):
    cmd = [PY, '-u', str(NR/'tools/sprt.py'), '--candidate', str(exe), '--baseline', str(opp), '--tc', '10+0.1', '--concurrency', str(CONC),
           '--max-pairs', str(pairs), '--no-sprt-stop', '--openings', OPEN, '--pgn', str(D/f'{tag}.pgn'), '--state', str(D/f'{tag}.state.jsonl')]
    for o in copts: cmd += ['--cand-opt', o]
    for o in bopts: cmd += ['--base-opt', o]
    t0 = time.time()
    with open(D/f'{tag}.log', 'a') as f: rc = subprocess.call(cmd, cwd=str(NR), stdout=f, stderr=subprocess.STDOUT)
    L(f'{tag} pairs<={pairs} rc={rc} {int(time.time()-t0)}s')
# ---- telemetry + 15-min GitHub status ----
def telem():
    while True:
        try:
            g = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,power.draw,temperature.gpu', '--format=csv,noheader'], capture_output=True, text=True).stdout.strip()
            c = subprocess.run(['powershell', '-NoProfile', '-Command', '(Get-CimInstance Win32_Processor).LoadPercentage'], capture_output=True, text=True).stdout.strip()
            open(D/'telemetry.csv', 'a').write(f'{time.strftime("%F %T")},cpu%={c},gpu={g}\n')
        except Exception: pass
        time.sleep(300)
def status_push():
    doc = NR/'docs/V0.5/night/CALIB-STATUS-2026-12-18.md'
    while True:
        time.sleep(900)
        try:
            rows = []
            for p in sorted(D.glob('*.log')):
                if p.name == 'driver.log': continue
                l, e = final(p.stem); rows.append(f'- {p.stem}: {l or "running / no final yet"}')
            tail = '\n'.join((D/'driver.log').read_text().splitlines()[-8:])
            doc.write_text('# Overnight calibration status (auto, every 15 min)\n\nLocal relative measurements only; not official Elo.\n\n' + time.strftime('%F %T') + '\n\n' + '\n'.join(rows) + '\n\n```\n' + tail + '\n```\n', encoding='utf-8')
            msg = 'N6 night calibration status\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc'
            subprocess.run(['git', 'add', str(doc)], cwd=str(NR)); subprocess.run(['git', 'commit', '-q', '-m', msg, '--', str(doc)], cwd=str(NR))
            subprocess.run(['git', 'push', '-q', 'origin', 'claude/n6-nnue-repair'], cwd=str(NR))
        except Exception as e: L(f'status_push error {e}')
acquire_ctl(R); L('lock acquired; deadline ' + time.strftime('%F %T', time.localtime(DEADLINE)))
threading.Thread(target=telem, daemon=True).start(); threading.Thread(target=status_push, daemon=True).start()
try:
    A8F = R/'champions/h512-a8f.bnn'; A10W = R/'champions/h512-a10w.bnn'
    base = ['Hash=64', 'Threads=1']
    EXE = D/'blackthink-frozen.exe'
    if not EXE.exists(): shutil.copy2(EXE_SRC, EXE)
    # A: confirm a10w vs a8f at 10+0.1 (150 pairs)
    match('A-a10w-vs-a8f', EXE, base + [f'EvalFile={A10W}'], EXE, base + [f'EvalFile={A8F}'], 150)
    la, ea = final('A-a10w-vs-a8f'); L(f'A result: {la}')
    net = A10W if (ea is not None and ea > 0) else A8F
    # B: Singular on the selected net
    match('B-singular-vs-default', EXE, base + [f'EvalFile={net}', 'Singular=1'], EXE, base + [f'EvalFile={net}'], 150)
    lb, eb = final('B-singular-vs-default'); L(f'B result: {lb}')
    sing = eb is not None and eb > 0
    copts = base + [f'EvalFile={net}'] + (['Singular=1'] if sing else [])
    man = {'frozen_at': time.strftime('%F %T'), 'exe': str(EXE), 'exe_sha256': sha(EXE), 'net': str(net), 'net_sha256': sha(net),
           'options': copts, 'rule': 'a10w if A point Elo>0 else a8f; Singular if B point Elo>0', 'A': la, 'B': lb, 'tc': '10+0.1', 'conc': CONC}
    (D/'MANIFEST.json').write_text(json.dumps(man, indent=1)); L('FROZEN ' + json.dumps({k: man[k] for k in ('net', 'options')}))
    # D: round-robin chunks
    E = W/'ext-engines'; RES = E/'llm-repos/chess-engine-benchmark/chess-engine-benchmark-main/resources/engines'
    opps = [(f'stash-{v}', RES/f'stash-{v}.0-windows-x86_64-bmi2.exe') for v in ('37', '33', '30', '25', '21')] + [('stash-20.0.1', RES/'stash-20.0.1-windows-x86_64-bmi2.exe'),
            ('koivisto-8.0', RES/'Koivisto_8.0-x64-windows-avx2.exe')] + [(n, E/f'llm/{n}.exe') for n in ('sonnet-5.5', 'opus-5.5', 'fable-5.2')]
    json.dump({n: {'path': str(p), 'sha256': sha(p) if p.exists() else None} for n, p in opps}, open(D/'opponents.json', 'w'), indent=1)
    for target in (25, 50, 75, 100):
        for n, p in opps:
            if time.time() > DEADLINE - 600: L('deadline reached'); raise SystemExit
            if p.exists(): match('D-' + n, EXE, copts, p, ['Hash=64'] if n in ('stash-21', 'stash-20.0.1') else base, target)  # no Threads option in these (sprt hung on it)
    L('calibration finished')
finally:
    release_ctl(R); L('lock released')
