import json, sys, tempfile, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import n6_hold as h, n6_recovery as r

NOW = 1_000_000.0
def snap(**kw):
    s = {'pause_text': None, 'state': {}, 'orch_pid': 1, 'orch_alive': True, 'wd_pid': 2, 'wd_alive': True, 'flags': [], 'live_leases': 0, 'oldest_ticket_age_s': None, 'dead_since': {'orch': None, 'wd': None}, 'hold_owner_alive': True}
    s.update(kw); return s
def acts(s): return [a for a, _ in r.decide(s, NOW)]
def hold(owner='coordinator', since=NOW - 10, ttl=600, pid=5): return 'HOLD ' + json.dumps({'owner': owner, 'pid': pid, 'since': since, 'ttl_s': ttl, 'reason': 'x'})

class Rec(unittest.TestCase):
    def test_active_hold_kept(self): self.assertEqual(acts(snap(pause_text=hold())), ['report'])
    def test_expired_hold_removed(self): self.assertIn('remove_hold', acts(snap(pause_text=hold(since=NOW - 1000, ttl=600))))
    def test_dead_owner_removed(self): self.assertIn('remove_hold', acts(snap(pause_text=hold(), hold_owner_alive=False)))
    def test_foreign_and_legacy_never_removed(self):
        for t in (hold(owner='codex', since=NOW - 99999, ttl=1), 'HOLD: lease-deploy 2026-12-19', 'quiet phase; set by scheduler', 'HOLD {broken'):
            self.assertNotIn('remove_hold', acts(snap(pause_text=t, hold_owner_alive=False)))
    def test_start_orch_only_when_free(self):
        d = {'orch': NOW - 400, 'wd': None}
        self.assertIn('start_orch', acts(snap(orch_alive=False, dead_since=d)))
        self.assertNotIn('start_orch', acts(snap(orch_alive=False, dead_since={'orch': NOW - 100, 'wd': None})))  # grace
        for kw in ({'flags': ['STOP']}, {'flags': ['NIGHT']}, {'state': {'paused': True}}, {'state': {'blocked': 'x'}}, {'pause_text': 'quiet phase'}):
            self.assertNotIn('start_orch', acts(snap(orch_alive=False, dead_since=d, **kw)))
    def test_start_wd(self): self.assertIn('start_wd', acts(snap(wd_alive=False, dead_since={'orch': None, 'wd': NOW - 500})))
    def test_stall_alert(self):
        self.assertIn('alert', acts(snap(oldest_ticket_age_s=2000)))
        self.assertNotIn('alert', acts(snap(oldest_ticket_age_s=2000, live_leases=1)))
    def test_hold_tool(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'auto').mkdir()
            self.assertEqual(h.main(['set', '--root', d, '--ttl-min', '1', '--reason', 't']), 0)
            self.assertEqual(h.main(['set', '--root', d]), 2)                      # no overwrite
            self.assertEqual(h.main(['clear', '--root', d, '--owner', 'someone']), 2)
            self.assertEqual(h.main(['clear', '--root', d]), 0)
    def test_guard_once_dry(self):
        with tempfile.TemporaryDirectory() as d:
            A = Path(d) / 'auto'; A.mkdir(); (A / 'PAUSE').write_text(hold(since=time.time() - 5000, ttl=60))
            g = r.Guard(d, d, dry=True); g.step()
            self.assertTrue((A / 'PAUSE').exists()); self.assertIn('DRY ACTION remove_hold', (A / 'recovery.log').read_text())
            g.dry = False; g.step(); self.assertFalse((A / 'PAUSE').exists())
if __name__ == '__main__': unittest.main()
