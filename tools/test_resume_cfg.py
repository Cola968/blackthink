"""Regression test: Auto.cfg() must reuse the worker count of an unfinished selfplay run (run.json) even if the scheduler writes another number, and must not alter a finished run's config."""
import json, sys, tempfile, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import n6_gen2_auto as M
def make(td, cfg_workers, run_workers, done=False):
    R = Path(td); (R / 'auto').mkdir(); (R / 'leases').mkdir(); (R / 'sp-auto-14').mkdir()
    (R / 'auto/config.json').write_text(json.dumps({'workers': cfg_workers, 'conc': 8, 'games': 200000}))
    (R / 'sp-auto-14/run.json').write_text(json.dumps({'workers': run_workers, 'games': 200000}))
    if done: (R / 'sp-auto-14/DONE').write_text('x')
    a = types.SimpleNamespace(w=td, root=td); o = M.Auto.__new__(M.Auto); o.W = Path(td); o.R = R; o.A = R / 'auto'; return o
for cw, rw, done, want in ((12, 8, False, 8), (12, 8, True, 12), (4, 8, False, 8), (8, 8, False, 8)):
    with tempfile.TemporaryDirectory() as td:
        got = make(td, cw, rw, done).cfg()['workers']; assert got == want, (cw, rw, done, got, want); print('ok', cw, rw, done, '->', got)
print('PASS')
