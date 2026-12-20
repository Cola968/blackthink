"""Regression test: Auto.cfg() must reuse the worker count of an unfinished selfplay run (run.json) even if the scheduler writes another number, and must not alter a finished run's config."""
import json, sys, tempfile, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n6_gen2_auto as M
def make(td, cfg_workers, run_workers, done=False):
    R = Path(td); (R / 'auto').mkdir(); (R / 'leases').mkdir(); (R / 'sp-auto-14').mkdir()
    (R / 'auto/config.json').write_text(json.dumps({'workers': cfg_workers, 'conc': 8, 'games': 200000}))
    (R / 'sp-auto-14/run.json').write_text(json.dumps({'workers': run_workers, 'games': 200000}))
    a = types.SimpleNamespace(w=td, root=td); o = M.Auto.__new__(M.Auto); o.W = Path(td); o.R = R; o.A = R / 'auto'; o.st = {'gens': {'14': {'done': ['selfplay'] if done else []}}}; return o
for cw, rw, done, want in ((12, 8, False, 8), (12, 8, True, 12), (4, 8, False, 8), (8, 8, False, 8)):
    with tempfile.TemporaryDirectory() as td:
        got = make(td, cw, rw, done).cfg()['workers']; assert got == want, (cw, rw, done, got, want); print('ok', cw, rw, done, '->', got)
# resource limits that change over time: night profile (workers 4), day (12), GPU-overlap cap (8) must never change an unfinished run's identity
for cw in (4, 8, 12, 16):
    with tempfile.TemporaryDirectory() as td:
        assert make(td, cw, 8, False).cfg()['workers'] == 8, cw
with tempfile.TemporaryDirectory() as td:  # no run.json yet (fresh generation): resource config applies unchanged
    o = make(td, 12, 8, False); (Path(td) / 'sp-auto-14/run.json').unlink(); assert o.cfg()['workers'] == 12
with tempfile.TemporaryDirectory() as td:  # other generation's finished/unrelated run dirs are ignored
    o = make(td, 12, 8, False); (Path(td) / 'sp-auto-13').mkdir(); (Path(td) / 'sp-auto-13/run.json').write_text(json.dumps({'workers': 5, 'games': 200000})); o.st['gens']['13'] = {'done': ['selfplay']}; assert o.cfg()['workers'] == 8
# error classification
real = 'Traceback (most recent call last):\n  File x\nValueError: resume configuration/teacher mismatch\n'
assert M.deterministic_resume_error(real)
assert not M.deterministic_resume_error('Traceback (most recent call last):\nOSError: disk full\n')
assert not M.deterministic_resume_error('')
assert not M.deterministic_resume_error(real + 'Traceback (most recent call last):\nOSError: out of memory\n')
print('PASS')
