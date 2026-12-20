#!/usr/bin/env python3
"""Morning report generator (night queue): games played, Elo/CI/SPRT verdicts, GPU temp/fan/power, queue busy/idle time. Output: gen2-run/n7/night/MORNING-REPORT.md"""
import csv, json, re, time, datetime as dt
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); N = W / 'gen2-run/n7'; Q = N / 'night'; S = N / 'search-screen'
def games(state):
    return sum(1 for _ in open(state, encoding='utf-8')) * 2 if Path(state).exists() else 0
out = ['# Morning report (night queue)', f'generated {time.strftime("%F %T")}', '', '## Net tests (fixed 25k nodes, SPRT [0,+15], independent openings)']
if (Q / 'results.jsonl').exists():
    for l in (Q / 'results.jsonl').read_text(encoding='utf-8').splitlines():
        r = json.loads(l); out.append(f'- {r["job"]}: {r["final"]} | {r["verdict"]}')
out += ['', '## Unfinished / resumable net jobs']
for st in sorted(Q.glob('*.state.jsonl')):
    n = st.name[:-len('.state.jsonl')]
    if not (Q / 'results.jsonl').exists() or n not in (Q / 'results.jsonl').read_text(encoding='utf-8'): out.append(f'- {n}: {games(st)} games so far')
out += ['', '## Search arms (25k nodes, SPRT [0,+5], rand8 openings)']
if (S / 'results.jsonl').exists():
    for l in (S / 'results.jsonl').read_text(encoding='utf-8').splitlines():
        r = json.loads(l); out.append(f'- {r["arm"]}: {r["final"]} | {r["verdict"]}')
for st in sorted(S.glob('*.state.jsonl')):
    out.append(f'- state {st.name}: {games(st)} games')
tot = sum(games(s) for s in list(Q.glob('*.state.jsonl')) + list(S.glob('*.state.jsonl')))
out += ['', f'Total games in all state files (cumulative incl. daytime): {tot}', '', '## Hardware']
if (Q / 'monitor.csv').exists():
    rows = list(csv.DictReader(open(Q / 'monitor.csv'))); t = [float(r['gpu_temp_c']) for r in rows]; f = [float(r['fan_pct'] or 0) for r in rows if r['fan_pct'].replace('.', '').isdigit()]; p = [float(r['power_w']) for r in rows]
    out.append(f'- GPU samples {len(rows)}: temp max {max(t):.0f} C mean {sum(t)/len(t):.1f}; fan max {max(f) if f else 0:.0f} %; power max {max(p):.0f} W (CPU temperature is not exposed by this system: not measured)')
out.append('- HALT file: ' + ('PRESENT: ' + (Q / 'HALT').read_text() if (Q / 'HALT').exists() else 'none (no WHEA/alarm stop)'))
log = (Q / 'queue.log').read_text(encoding='utf-8') if (Q / 'queue.log').exists() else ''
out += ['', '## Queue log (last 40 lines)'] + ['    ' + x for x in log.splitlines()[-40:]]
(Q / 'MORNING-REPORT.md').write_text('\n'.join(out), encoding='utf-8'); print('written')
