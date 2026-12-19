#!/usr/bin/env python3
"""Every 15 min: write docs/V0.5/night/DEV-STATUS-2026-12-19.md (orchestrator tail, queue3 results, resources) and push only that file. Read-only monitor; also flags 'no progress for 45 min'."""
import subprocess, time, shutil, json
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W/'gen2-run'; NR = W/'bt-nr'; doc = NR/'docs/V0.5/night/DEV-STATUS-2026-12-19.md'
def tail(p, n):
    try: return '\n'.join(Path(p).read_text(errors='replace').splitlines()[-n:])
    except Exception: return '(n/a)'
def sh(c): return subprocess.run(c, capture_output=True, text=True).stdout.strip()
AREAS = [('1 NNUE (Gen11+)', 'claude/n6-nnue-repair', 'bt-nr'), ('2 King Mirroring', 'claude/n6-king-mirror', 'bt-km'), ('3 Staged Move Picker', 'claude/n6-staged-picker', 'bt-smp'),
         ('4 Correction History', 'claude/n6-corr-history', 'bt-ch'), ('5 Search (LMRDiv/FutMargin queue3)', 'claude/n6-search-candidates', 'bt-s1'), ('7 SPSA', 'claude/n6-spsa', 'bt-spsa'), ('6 H768/H1024', 'claude/n6-big-nnue', 'bt-big'), ('8 QA/Perf', 'claude/n6-qa-perf', 'bt-qa'), ('R Resource mgr', 'claude/n6-resource-mgr', 'bt-res')]
def areas():
    rows = ['| Area | Branch | Last commit | Uncommitted files |', '|---|---|---|---|']
    for n, b, d in AREAS:
        wd = W/d; lc = sh(['git', '-C', str(wd), 'log', '-1', '--format=%h %ar %s']); st = len([x for x in sh(['git', '-C', str(wd), 'status', '--porcelain']).splitlines() if x])
        rows.append(f'| {n} | {b} | {lc[:70]} | {st} |')
    extra = tail(R/'queue3/areas.md', 12) if (R/'queue3/areas.md').exists() else ''
    return '\n'.join(rows) + '\n\n' + extra
def idle_summary():
    try:
        return sh([str(W/'pytorch-v05-cu132/Scripts/python.exe'), str(W/'bt-res/tools/n6_idle_log.py'), '--root', str(R), '--out', str(R/'idle'), '--summary'])[-1200:]
    except Exception as e: return f'(n/a {e})'
last = None; stale = 0
while True:
    al = R/'auto/auto.log'; m = al.stat().st_mtime if al.exists() else 0
    q = sorted((R/'queue3').glob('*.log')); qm = max([x.stat().st_mtime for x in q] + [0])
    prog = max(m, qm); stale = 0 if prog != last else stale + 1; last = prog
    free = shutil.disk_usage('C:\\').free / 2**30
    gpu = sh(['nvidia-smi', '--query-gpu=utilization.gpu,power.draw,temperature.gpu', '--format=csv,noheader'])
    cpu = sh(['powershell', '-NoProfile', '-Command', '(Get-CimInstance Win32_Processor).LoadPercentage'])
    flags = [f.name for f in (R/'auto').iterdir() if f.name in ('PAUSE', 'NIGHT', 'STOP', 'HARD_LOCK')]
    txt = f"# Dev status (auto, 15 min)\n\n{time.strftime('%F %T')} local. Measurements are local/relative; nothing promoted/released.\n\n- CPU {cpu}% | GPU {gpu} | C: free {free:.0f} GB | flags {flags or 'none'} | ctl9/RUNNING {(R/'ctl9/RUNNING').exists()}\n- no-progress checks in a row: {stale} (alarm at 3)\n\n## orchestrator (auto.log)\n```\n{tail(al, 8)}\n```\n\n## Idle log (GPU idle <10% with cause; tools/n6_idle_log.py)\n```\n{idle_summary()}\n```\n\n## Development areas\n{areas()}\n\n## queue3 (LMRDiv/FutMargin on A10W+Singular)\n```\n{tail(R/'queue3/queue3.log', 8)}\n```\n"
    doc.write_text(txt, encoding='utf-8')
    msg = 'N6 dev status\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc'
    subprocess.run(['git', 'add', str(doc)], cwd=str(NR)); subprocess.run(['git', 'commit', '-q', '-m', msg, '--', str(doc)], cwd=str(NR)); subprocess.run(['git', 'push', '-q', 'origin', 'claude/n6-nnue-repair'], cwd=str(NR))
    time.sleep(900)
