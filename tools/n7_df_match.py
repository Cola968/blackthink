#!/usr/bin/env python3
"""DataForge pilot match: arm X against arm A (same architecture, both best-validation checkpoints), fixed 25k 1000 pairs; if the lower
95 % bound is above 0, a time-control SPRT [0,+5] up to 1000 pairs. usage: n7_df_match.py B|C|D"""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n7_h768_pilot as P, n7_pipeline as pl
from n6_leases import Lease
R = P.R; O = R / 'n7/dataforge'; arm = sys.argv[1]; D = O / f'match-{arm}'; D.mkdir(parents=True, exist_ok=True)
P.O = D; P.L = lambda m: open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + m + '\n'); P.ENGINE = D / 'engine.exe'
P.ENGINE.write_bytes((R / 'n7/h768/build-static/blackthink.exe').read_bytes())
for x in ('A', arm): P.export(O / f'train-{x}', O / f'net-{x}.bnn', 'best.pt', O / f'arm-{x}')
spec = dict(id=f'df-{arm}', cand=str(P.ENGINE), base=str(P.ENGINE), net=str(O / f'net-{arm}.bnn'), cand_opts=[], base_opts=[f'EvalFile={O / "net-A.bnn"}'])
silent = (R / 'auto/SILENT').exists(); conc = 2 if silent else pl.CONC
op = (R / 'n7/openings-rand8-6000.txt').read_text().split('\n'); (D / 'open.txt').write_text('\n'.join(op[2000:3000]) + '\n'); (D / 'open-tc.txt').write_text('\n'.join(op[3000:4000]) + '\n')
with Lease(R, 'cpu_fixed', units=conc, owner='match-df', note=f'DataForge {arm} vs A fixed', max_hold=4 * 3600, timeout=24 * 3600):
    r = pl.sprt(D, 'fixed25k', spec, ['--nodes', '25000', '--min-pairs', '1000', '--no-sprt-stop'], D / 'open.txt', 1000, conc, guard=False)
if not r: raise SystemExit(1)
P.L(f'{arm} vs A fixed: {r["line"]}'); m = re.search(r'\[([+-][\d.]+), ', r['line'])
if m and float(m[1]) > 0:
    while pl.ps("@(Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' -and $_.CommandLine -match 'n7_v3_tests' }).Count") not in ('0', ''): time.sleep(60)   # no CPU load beside a time-control match
    with Lease(R, 'cpu_tc', owner='claude-df-tc', note=f'DataForge {arm} vs A TC', max_hold=10 * 3600, timeout=24 * 3600):
        r = pl.sprt(D, 'tc10', spec, ['--tc', '10+0.1', '--elo0', '0', '--elo1', '5'], D / 'open-tc.txt', 1000, 2 if silent else 8, guard=False)
    if not r: raise SystemExit(1)
    P.L(f'{arm} vs A TC: {r["line"]}')
