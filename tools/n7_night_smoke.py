"""Functional test of the night queue code path (sprt slice -> kill at slice end -> resume from state -> verdict recorded in a results file). Uses n7.exe, N7-A seed-1 net vs Gen13 c0, 6 pairs, temp files in night/smoke."""
import sys, json, time
from pathlib import Path
sys.path.insert(0, r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\bt-nr\tools')
import n7_night_queue as q
S = q.Q / 'smoke'; S.mkdir(exist_ok=True)
for f in S.glob('*'): f.unlink()
q.RES = S / 'results.jsonl'; q.LOGF = S / 'queue.log'; q.MON = S / 'monitor.csv'; q.STATUS = S / 'status.json'
cmd = q.sprt_cmd(q.ENG_NET, [f'EvalFile={q.N / "h512-n7a-g13.bnn"}', 'Hash=64'], [f'EvalFile={q.G13}', 'Hash=64'], q.O_FINAL, S / 's.pgn', S / 's.state.jsonl', 60, 15)
log = S / 's.log'; until = __import__('datetime').datetime.now() + __import__('datetime').timedelta(hours=1)
q.SLICE = 6; rc, alarm = q.run_slice('smoke', cmd, log, until, 'net'); n1 = sum(1 for _ in open(S / 's.state.jsonl')) if (S / 's.state.jsonl').exists() else 0
print('slice1 rc', rc, 'alarm', alarm, 'pairs in state', n1)
q.SLICE = 600; rc2, alarm2 = q.run_slice('smoke', cmd, log, until, 'net'); n2 = sum(1 for _ in open(S / 's.state.jsonl'))
ok = q.record('smoke', log)
print('slice2 rc', rc2, 'alarm', alarm2, 'pairs in state', n2, 'recorded', ok); print(open(q.RES).read() if ok else 'no result')
print('SMOKE', 'PASS' if (0 < n1 < 60 and n2 >= 60 and ok and rc2 == 0) else 'CHECK')
