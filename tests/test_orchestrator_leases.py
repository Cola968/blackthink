"""Tests for the lease-integrated orchestrator (tools/n6_gen2_auto.py), watchdog helpers, queue scripts and the Gen12+ recipes.
Everything runs in temp dirs with stub child commands (python -c time.sleep): no SPRT, no selfplay, no training, no GPU, no git. ~60 s.
Run: python tests/test_orchestrator_leases.py"""
import argparse, json, multiprocessing as mp, os, re, subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
os.environ['N6_LEASE_CAP'] = '4'
import n6_gen2_auto as auto
import n6_gen2_watchdog as wd
import n6_leases as nl

STUB = [sys.executable, '-c', 'import time;time.sleep(1)']
SLEEP60 = [sys.executable, '-c', 'import time;time.sleep(60)']


def make_auto(tmp, gen=12, cfg=None):
    W = Path(tmp) / 'W'; R = Path(tmp) / 'R'; (R / 'auto').mkdir(parents=True); W.mkdir()
    (R / 'auto' / 'config.json').write_text(json.dumps(cfg or {'workers': 2, 'conc': 2}))
    a = auto.Auto(argparse.Namespace(w=str(W), root=str(R)))
    a.ensure_watchdog = lambda: None
    a.recorded = []
    a.result = lambda k, status, name, ev: a.recorded.append((k, status, name, ev))  # never touches git
    a.st = {'gen': gen, 'champion': {'name': 'chmp', 'bnn': str(R / 'chmp.bnn'), 'sha256': 'x'}, 'rejects': 0, 'gens': {}, 'history': [], 'last_progress': time.time() + 1e9}
    a.poll_s = 0.2; a.hb_every = 0.5; a.gate_poll = 0.2; a.pause_poll = 0.2; a.lease_wait_every = 0.2
    return a


def log_text(a):
    try: return a.log.read_text(encoding='utf-8')
    except OSError: return ''


def wait_for(pred, timeout=25.0, step=0.1):
    t = time.time()
    while time.time() - t < timeout:
        if pred(): return True
        time.sleep(step)
    return False


def sleeper(sec=60):
    return subprocess.Popen([sys.executable, '-c', f'import time;time.sleep({sec})'])


def state_of(a):
    return json.loads(a.sf.read_text())


class StageMapping(unittest.TestCase):
    def test_kinds(self):
        sl = auto.stage_lease
        self.assertEqual(sl('selfplay-12', workers=6), ('selfplay', 6))
        self.assertEqual(sl('qc-12'), ('export', 1)); self.assertEqual(sl('mkpack-12'), ('export', 1)); self.assertEqual(sl('trainpack'), ('light', 0))
        self.assertEqual(sl('train-h512-a12c0'), ('gpu_train', 2)); self.assertEqual(sl('export-h512-a12c0'), ('export', 1))
        self.assertEqual(sl('sprt-fixed-h512-a12c0', conc=5), ('cpu_fixed', 5))
        self.assertEqual(sl('sprt-stc-h512-a12c0'), ('cpu_tc', None))  # 3+0.03 is protected like 10+0.1
        self.assertEqual(sl('long-confirm-x'), ('cpu_tc', None)); self.assertEqual(sl('external-sonnet-5.5'), ('cpu_tc', None))
        self.assertEqual(sl('spsa-12-3', conc=4), ('cpu_fixed', 4)); self.assertEqual(sl('spsa-12-validate'), ('cpu_tc', None))
        # unknown stage names: classified by command, default exclusive
        self.assertEqual(sl('weird', ['x', '--tc', '3+0.03']), ('cpu_tc', None)); self.assertEqual(sl('weird', ['x', '--nodes', '1000'], conc=3), ('cpu_fixed', 3))
        self.assertEqual(sl('weird', ['x']), ('cpu_tc', None))


class RunAndGate(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(prefix='orch_'); self.a = make_auto(self.d); self.R = str(self.a.R)

    def test_run_stub_acquires_before_popen_and_releases(self):
        a = self.a; seen = {}
        orig = auto.subprocess.Popen
        def spy(*args, **kw):  # at Popen time the lease must already be granted
            seen['lease_files'] = [p.name for p in (a.R / 'leases').glob('*.*.json') if p.name != 'state.json']
            return orig(*args, **kw)
        with mock.patch.object(auto.subprocess, 'Popen', spy):
            rc = a.run('train-h512-a12c0', STUB, a.R / 'x.log', limit=30, stall=30)
        self.assertEqual(rc, 0)
        self.assertEqual(seen['lease_files'], [f'gpu_train.{os.getpid()}.json'])
        self.assertEqual([p.name for p in (a.R / 'leases').glob('gpu_train.*.json')], [])  # released
        self.assertIsNone(a.st['child']); self.assertNotIn('waiting_lease', a.st)

    def test_child_record_has_signature_and_lease_content(self):
        a = self.a; script = Path(self.d) / 'sleep_child.py'; script.write_text('import time;time.sleep(5)')
        cmd = [sys.executable, str(script), '--out', str(Path(self.d) / 'o')]
        got = {}
        t = threading.Thread(target=lambda: got.update(rc=a.run('sprt-stc-x', cmd, a.R / 'y.log', limit=30)))
        t.start()
        self.assertTrue(wait_for(lambda: (a.R / 'leases' / f'cpu_tc.{os.getpid()}.json').exists()))
        lease = json.loads((a.R / 'leases' / f'cpu_tc.{os.getpid()}.json').read_text())
        self.assertEqual((lease['owner'], lease['units'], lease['note']), ('orch', 4, 'sprt-stc-x'))
        self.assertIsNone(nl.ctl_running(self.R))  # orchestrator never blocks itself, also not with its own cpu_tc lease
        self.assertIsNone(nl.acquire(self.R, 'export', timeout=0.4, poll=0.05, owner='other', pid=sleeper_pid(self)))  # TC is exclusive with 1-unit work
        self.assertTrue(wait_for(lambda: a.sf.exists() and (state_of(a).get('child') or {}).get('sig')))
        ch = state_of(a)['child']; self.assertEqual(ch['lease'], 'cpu_tc'); self.assertTrue(any('sleep_child.py' in x for x in ch['sig']))
        t.join(30); self.assertEqual(got['rc'], 0)
        self.assertFalse(list((a.R / 'leases').glob('cpu_tc.*.json')))

    def test_limit_timer_starts_after_grant_and_lease_released_on_kill(self):
        a = self.a; holder = sleeper(); got = {}
        try:
            nl.acquire(self.R, 'gpu_train', pid=holder.pid, owner='codex_train', cap=4)  # foreign GPU job: orchestrator train stage must queue
            t0 = time.time()
            t = threading.Thread(target=lambda: got.update(rc=a.run('train-x', SLEEP60, a.R / 'z.log', limit=1.5)))
            t.start(); time.sleep(2.5)  # waiting longer than 'limit': must NOT count as run time
            self.assertTrue(t.is_alive()); self.assertIsNone(state_of(a).get('child') if a.sf.exists() else None)
            nl.release(self.R, 'gpu_train', holder.pid); t.join(40)
            self.assertEqual(got['rc'], -999)  # limit hit only after the grant
            self.assertFalse(list((a.R / 'leases').glob('gpu_train.*.json')))  # lease released in finally after the kill
            self.assertGreater(time.time() - t0, 3.5)
        finally: holder.kill()

    def test_waits_for_competing_holder_logs_flags_and_never_kills(self):
        a = self.a; holder = sleeper(); got = {}
        try:
            nl.acquire(self.R, 'cpu_tc', pid=holder.pid, owner='queue5', note='tc-staged', cap=4)
            with mock.patch.object(auto, 'LEASE_LOG_EVERY', 0.5), mock.patch.object(auto, 'LEASE_MAX_WAIT', 1.0):
                t = threading.Thread(target=lambda: got.update(rc=a.run('sprt-fixed-x', STUB, a.R / 'w.log', limit=30)))
                t.start()
                self.assertTrue(wait_for(lambda: 'waiting for lease cpu_tc held by pid %d' % holder.pid in log_text(a)))
                self.assertTrue(wait_for(lambda: 'LEASE WAIT EXCEEDED' in log_text(a)))
                st = state_of(a); self.assertEqual(st['waiting_lease']['stage'], 'sprt-fixed-x'); self.assertIn('lease_wait_exceeded', st)
                self.assertIsNone(st.get('child'))  # not started
                self.assertIsNone(holder.poll())  # foreign holder untouched
                n_logs = log_text(a).count('waiting for lease cpu_tc held by pid')
                self.assertTrue(wait_for(lambda: log_text(a).count('waiting for lease cpu_tc held by pid') > n_logs, 5))  # keeps logging
                tr = time.time(); nl.release(self.R, 'cpu_tc', holder.pid); t.join(40)
            self.assertEqual(got['rc'], 0)
            self.assertIn('granted to sprt-fixed-x', log_text(a)); self.assertIn('EXCEEDED', log_text(a))
            st = state_of(a); self.assertNotIn('waiting_lease', st); self.assertNotIn('lease_wait_exceeded', st); self.assertIn('last_lease_wait_exceeded', st)
            self.assertIsNone(holder.poll())
        finally: holder.kill()

    def test_pause_during_lease_wait_cancels_ticket_then_resumes(self):
        a = self.a; holder = sleeper(); got = {}
        try:
            nl.acquire(self.R, 'cpu_tc', pid=holder.pid, owner='queue5', cap=4)
            t = threading.Thread(target=lambda: got.update(rc=a.run('export-x', STUB, a.R / 'p.log', limit=30)))
            t.start()
            self.assertTrue(wait_for(lambda: list((a.R / 'leases' / 'queue').glob('*.json'))))  # ticket queued
            (a.A / 'PAUSE').write_text('HOLD test')
            self.assertTrue(wait_for(lambda: not list((a.R / 'leases' / 'queue').glob('*.json')) and state_of(a).get('paused') is True))  # cancelled, now in gate()
            nl.release(self.R, 'cpu_tc', holder.pid); time.sleep(1.0); self.assertTrue(t.is_alive())  # PAUSE still blocks the stage
            (a.A / 'PAUSE').unlink(); t.join(60); self.assertEqual(got['rc'], 0)
        finally: holder.kill()

    def test_gate_honours_foreign_holders_not_own_leases(self):
        a = self.a
        self.assertTrue(nl.acquire(self.R, 'cpu_tc', owner='orch', cap=4))  # own orchestrator lease: gate must not wait
        t0 = time.time(); a.gate(); self.assertLess(time.time() - t0, 2.0); nl.release(self.R, 'cpu_tc')
        holder = sleeper(); done = []
        try:
            nl.acquire(self.R, 'gpu_train', pid=holder.pid, owner='codex_train', cap=4)  # foreign GPU job blocks heavy orchestrator stages
            t = threading.Thread(target=lambda: (a.gate(), done.append(1))); t.start()
            self.assertTrue(wait_for(lambda: a.sf.exists() and 'waiting_lease' in state_of(a))); self.assertFalse(done); self.assertEqual(state_of(a)['waiting_lease']['kind'], 'gpu_train')
            nl.release(self.R, 'gpu_train', holder.pid); t.join(20); self.assertTrue(done); self.assertNotIn('waiting_lease', state_of(a))
        finally: holder.kill()

    def test_gate_honours_legacy_ctl9(self):
        a = self.a; holder = sleeper(); done = []
        try:
            (a.R / 'ctl9').mkdir(); (a.R / 'ctl9' / 'RUNNING').write_text(str(holder.pid))
            t = threading.Thread(target=lambda: (a.gate(), done.append(1))); t.start()
            self.assertTrue(wait_for(lambda: a.sf.exists() and 'waiting_lease' in state_of(a))); self.assertFalse(done); self.assertEqual(state_of(a)['waiting_lease']['kind'], 'ctl9')
            holder.kill(); holder.wait(); t.join(20); self.assertTrue(done)  # dead pid = free
        finally: holder.kill()

    def test_gate_registers_demand_so_tc_queue_yields(self):
        a = self.a; holder = sleeper(); done = []
        try:
            nl.acquire(self.R, 'cpu_tc', pid=holder.pid, owner='queue5', cap=4)
            t = threading.Thread(target=lambda: (a.gate(), done.append(1))); t.start()
            lst = a.R / 'leases' / 'state.json'; self.assertTrue(wait_for(lambda: lst.exists() and json.loads(lst.read_text()).get('other_demand_ts', 0) > 0))
            st = json.loads(lst.read_text()); self.assertGreater(st.get('other_demand_ts', 0), st.get('last_tc_grant', 0))
            nl.release(self.R, 'cpu_tc', holder.pid); t.join(20)
            self.assertIsNone(nl.acquire(self.R, 'cpu_tc', cap=4, timeout=0.5, poll=0.05, fair_s=60))  # fairness window: orchestrator goes first
        finally: holder.kill()

    def test_mkpack_style_block_uses_export_lease(self):
        a = self.a
        with a.lease_ctx('mkpack-12') as kind:
            self.assertEqual(kind, 'export'); self.assertTrue((a.R / 'leases' / f'export.{os.getpid()}.json').exists())
        self.assertFalse((a.R / 'leases' / f'export.{os.getpid()}.json').exists())


def sleeper_pid(tc):
    p = sleeper(5); tc.addCleanup(p.kill); return p.pid


def _lock_worker(d, go, outdir, hold):
    go.wait(30)
    ok = auto.take_lock(Path(d)); (Path(outdir) / f'r{os.getpid()}.txt').write_text('1' if ok else '0')
    if ok: time.sleep(hold)


class DuplicateOrchestrator(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(prefix='dup_')

    def test_take_lock_race_exactly_one_winner(self):
        lock = Path(self.d) / 'orch.lock'; out = Path(self.d) / 'out'; out.mkdir(); go = mp.Event()
        ps = [mp.Process(target=_lock_worker, args=(str(lock), go, str(out), 4)) for _ in range(6)]
        [p.start() for p in ps]; time.sleep(1.5); go.set(); [p.join(40) for p in ps]
        res = sorted(f.read_text() for f in out.glob('r*.txt')); self.assertEqual(res, ['0'] * 5 + ['1'], res)
        self.assertTrue(auto.take_lock(lock))  # the winner has exited (OS released the byte lock): lock is takeable, stale dir moved away
        self.assertEqual(int((lock / 'pid.txt').read_text()), os.getpid()); auto.release_lock(lock)

    def test_killed_holder_does_not_block(self):
        lock = Path(self.d) / 'orch.lock'
        code = f"import sys;sys.path.insert(0,r'{TOOLS}');import n6_gen2_auto as a,time;from pathlib import Path;print(a.take_lock(Path(r'{lock}')),flush=True);time.sleep(60)"
        p = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(p.stdout.readline().strip(), 'True')
            self.assertFalse(auto.take_lock(lock))  # live holder (mutex) -> refuse
            p.kill(); p.wait()
            self.assertTrue(wait_for(lambda: auto.take_lock(lock), 10))  # crashed holder: stale lock reclaimed
            self.assertTrue(list(Path(self.d).glob('orch.lock.stale-*')))
        finally: p.kill(); auto.release_lock(lock)

    def test_legacy_live_pid_refuses_unless_pid_reused(self):
        lock = Path(self.d) / 'orch.lock'; lock.mkdir()
        p = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(60)  # n6_gen2_auto.py legacy orchestrator'])
        try:
            (lock / 'pid.txt').write_text(str(p.pid))
            self.assertFalse(auto.take_lock(lock, expect='n6_gen2_auto'))  # live pid whose command line matches: refuse
            self.assertEqual((lock / 'pid.txt').read_text(), str(p.pid)); self.assertIsNone(p.poll())  # nothing touched, nobody killed
            self.assertFalse(auto.take_lock(lock))  # without `expect`: pid alive -> refuse
            self.assertTrue(auto.take_lock(lock, expect='some-other-program-name'))  # pid reused by an unrelated process: stale
        finally: p.kill(); auto.release_lock(lock)

    def test_orchestrator_main_refuses(self):
        a = make_auto(self.d)
        code = f"import sys;sys.path.insert(0,r'{TOOLS}');import n6_gen2_auto as a,time;from pathlib import Path;print(a.take_lock(Path(r'{a.A / 'orch.lock'}'), expect='n6_gen2_auto'),flush=True);time.sleep(60)"
        p = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(p.stdout.readline().strip(), 'True')
            a.main()  # must return immediately without creating state or children
            self.assertIn('REFUSING to start', log_text(a)); self.assertFalse(a.sf.exists()); self.assertIsNone(p.poll())
        finally: p.kill()


class OrphanReaping(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(prefix='orph_'); self.a = make_auto(self.d); self.script = Path(self.d) / 'orphan_child.py'; self.script.write_text('import time;time.sleep(60)')

    def spawn(self): return subprocess.Popen([sys.executable, str(self.script), '--marker', 'abc'])

    def test_matching_child_is_killed(self):
        p = self.spawn()
        try:
            cmd = [sys.executable, str(self.script), '--marker', 'abc']
            self.a.st['child'] = {'pid': p.pid, 'stage': 'train-x', 'sig': auto.proc_sig(cmd)}
            self.a.reap_orphan_child(); self.assertTrue(wait_for(lambda: p.poll() is not None, 15)); self.assertIsNone(self.a.st['child'])
            self.assertIn('verified by command line and killed', log_text(self.a))
        finally: p.kill()

    def test_reused_pid_legacy_and_unreadable_records_are_not_killed(self):
        p = self.spawn()
        try:
            self.a.st['child'] = {'pid': p.pid, 'stage': 'train-x', 'sig': [r'c:\other\program\nnue_train.py']}  # pid reused by a different command
            self.a.reap_orphan_child(); time.sleep(0.5); self.assertIsNone(p.poll()); self.assertEqual(self.a.st['orphan_unverified']['why'], 'mismatch')
            self.a.st['child'] = {'pid': p.pid, 'stage': 'train-x'}  # legacy record without signature
            self.a.reap_orphan_child(); time.sleep(0.5); self.assertIsNone(p.poll()); self.assertEqual(self.a.st['orphan_unverified']['why'], 'nosig')
            self.a.st['child'] = {'pid': 0, 'stage': 'x', 'sig': ['a']}; self.a.reap_orphan_child()  # gone
        finally: p.kill()

    def test_watchdog_child_kill_requires_match(self):
        p = self.spawn()
        try:
            self.assertTrue(wd.child_kill_ok({'pid': p.pid, 'sig': auto.proc_sig([sys.executable, str(self.script)])}))
            self.assertFalse(wd.child_kill_ok({'pid': p.pid, 'sig': ['nothing-like-this.py']})); self.assertFalse(wd.child_kill_ok({'pid': p.pid}))
        finally: p.kill()


class WatchdogBusy(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(prefix='wdg_')

    def test_lease_busy(self):
        R = Path(self.d); (R / 'auto').mkdir()
        self.assertEqual(wd.lease_busy(R, {}), (False, ''))
        st = {'waiting_lease': {'kind': 'cpu_tc', 'stage': 'train-x', 'waited_s': 10}, 'orch_pid': os.getpid(), 'heartbeat': time.time()}
        b, why = wd.lease_busy(R, st); self.assertTrue(b); self.assertIn('waiting for lease', why)
        st['heartbeat'] = time.time() - 1000; self.assertFalse(wd.lease_busy(R, st)[0])  # a hung orchestrator is not 'busy'
        nl.acquire(R, 'gpu_train', owner='orch', cap=4); self.assertFalse(wd.lease_busy(R, {})[0]); nl.release(R, 'gpu_train')  # orchestrator's own stage lease does not hide a hung stage
        h = sleeper()
        try:
            nl.acquire(R, 'cpu_tc', pid=h.pid, owner='queue5', cap=4, hb_ttl=0); self.assertTrue(wd.lease_busy(R, {})[0])
            h.kill(); h.wait(); self.assertFalse(wd.lease_busy(R, {})[0])  # dead holder
        finally: h.kill()


class LeaseAdditions(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp(prefix='la_')

    def test_on_wait_cancel_and_reporter(self):
        h = sleeper()
        try:
            nl.acquire(self.d, 'cpu_tc', pid=h.pid, owner='q', note='n', cap=4)
            calls = []; msgs = []
            rep = nl.WaitReporter(msgs.append, every=0.3, max_wait=0.5)
            def cb(me, blk, w): calls.append(blk); rep(me, blk, w); return len(calls) >= 3
            self.assertIsNone(nl.acquire(self.d, 'export', cap=4, poll=0.05, on_wait=cb, wait_every=0.2))  # cancelled by callback
            self.assertEqual(calls[0][0]['pid'], h.pid); self.assertEqual(calls[0][0]['kind'], 'cpu_tc')
            self.assertFalse(list((Path(self.d) / 'leases' / 'queue').glob('*.json')))  # ticket removed
            self.assertTrue(any('waiting for lease cpu_tc held by pid %d' % h.pid in m for m in msgs)); self.assertTrue(any('EXCEEDED' in m for m in msgs))
            self.assertIsNone(h.poll())
        finally: h.kill()

    def test_legacy_ctl_mirror(self):
        with nl.Lease(self.d, 'cpu_tc', owner='queue5', cap=4, legacy_ctl=True):
            self.assertEqual(int((Path(self.d) / 'ctl9' / 'RUNNING').read_text()), os.getpid()); self.assertEqual(nl.ctl_running(self.d), os.getpid())
        self.assertFalse((Path(self.d) / 'ctl9' / 'RUNNING').exists()); self.assertIsNone(nl.ctl_running(self.d))

    def test_ctl_holder_ignores_orch_owned_and_dead(self):
        nl.acquire(self.d, 'cpu_tc', owner='orch', cap=4); self.assertIsNone(nl.ctl_holder(self.d)); nl.release(self.d, 'cpu_tc')
        nl.acquire(self.d, 'gpu_train', owner='orch', cap=4); self.assertIsNone(nl.ctl_holder(self.d)); nl.release(self.d, 'gpu_train')
        nl.acquire(self.d, 'cpu_fixed', units=2, owner='queue', cap=4); self.assertIsNone(nl.ctl_holder(self.d))  # fixed-node queues do not block the gate


def make_pack(root, name, train_rows, val_rows=1000):
    p = Path(root) / name; p.mkdir(parents=True)
    (p / 'train.btd').write_bytes(b'T' * 64); (p / 'val.btd').write_bytes(b'V' * 64)
    (p / 'manifest.json').write_text(json.dumps({'files': [{'file': 'train.btd', 'rows': train_rows, 'sha256': 'a', 'split': 'train'}, {'file': 'val.btd', 'rows': val_rows, 'sha256': 'b', 'split': 'validation'}]}))
    return str(p)


class Recipes(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='rec_'); self.a = make_auto(self.d); a = self.a
        for g in range(5, 12): a.st['gens'][str(g)] = {'pack': make_pack(a.R, f'pack-auto-{g}', 800000)}
        (a.R / 'champions').mkdir(); (a.R / 'champions' / 'chmp-best.pt').write_text('ckpt')

    def gen(self, k, variant=0, with_ckpt=True):
        a = self.a
        if not with_ckpt: (a.R / 'champions' / 'chmp-best.pt').unlink()
        a.st['gens'][str(k)] = {'pack': str(a.R / f'pack-auto-{k}') if (a.R / f'pack-auto-{k}').exists() else make_pack(a.R, f'pack-auto-{k}', 1000000), 'variant': variant, 'seed': 1, 'teacher': 't', 'teacher_name': 'chmp',
                                'done': ['selfplay', 'qc', 'mkpack', 'trainpack']}
        seen = []
        def fake_cand(kk, G, V, rc_, tp):
            seen.append((rc_, Path(tp).name)); G.setdefault('cands', {})[f'h512-a{kk}{rc_["tag"]}'] = {'final': a.fake_final.get(rc_['tag'], 'H0')}
        a.do_cand = fake_cand; a.fake_final = {}
        return a.st['gens'][str(k)], seen

    def test_gen12_four_warm_recipes(self):
        G, seen = self.gen(12); self.a.do_gen(12)
        rs = [r for r, _ in seen]; self.assertEqual([r['tag'] for r in rs], ['c0', 'v1', 'v2', 'v3'])
        c0, v1, v2, v3 = rs
        for r in rs: self.assertEqual(r['init'], 'champion')
        self.assertEqual((c0['lam'], c0['lr'], c0['epochs'], c0['prev']), (0.0, 2e-4, 20, 4))
        self.assertEqual((v1['lam'], v1['lr'], v1['epochs'], v1['prev']), (0.0, 1e-4, 20, 4))
        self.assertEqual((v3['lam'], v3['lr'], v3['epochs'], v3['prev']), (0.1, 2e-4, 20, 4))
        self.assertEqual((v2['lam'], v2['lr'], v2['prev']), (0.0, 2e-4, 2))
        # steps equal: rows(prev4)=1.0M+4*0.8M=4.2M -> 257 steps/epoch; rows(prev2)=2.6M -> 159; 20*257=5140 -> 32 epochs (5088 steps)
        self.assertEqual(v2['epochs'], 32); au = G['recipe_audit']; self.assertEqual((au['rows_prev4'], au['rows_prev2'], au['steps_c0']), (4200000, 2600000, 5140))
        self.assertLess(abs(au['steps_v2'] - au['steps_c0']) / au['steps_c0'], 0.02)
        self.assertEqual([n for _, n in seen], ['pack-auto-12-train-p4', 'pack-auto-12-train-p4', 'pack-auto-12-train-p2', 'pack-auto-12-train-p4'])  # variant 0 has prev 1
        self.assertEqual(len(G['pools']['4']), 5); self.assertEqual(len(G['pools']['2']), 3); self.assertTrue((self.a.R / 'pack-auto-12-train-p2' / 'manifest.json').exists())
        m2 = json.loads((self.a.R / 'pack-auto-12-train-p2' / 'manifest.json').read_text()); self.assertEqual(sum(f['rows'] for f in m2['files'] if f['split'] == 'train'), 2600000)
        self.assertEqual(sum(1 for f in m2['files'] if f['split'] == 'validation'), 1)  # validation only from this generation
        self.assertEqual(G['start_ckpt'], str(self.a.R / 'champions' / 'chmp-best.pt'))

    def test_gen12_variant3_c0_uses_legacy_pool_dir(self):
        G, seen = self.gen(12, variant=3); self.a.do_gen(12)
        self.assertEqual([n for _, n in seen], ['pack-auto-12-train', 'pack-auto-12-train', 'pack-auto-12-train-p2', 'pack-auto-12-train'])

    def test_gen11_unchanged_legacy_recipes(self):
        G, seen = self.gen(11); self.a.do_gen(11)
        self.assertEqual([r for r, _ in seen], [{'tag': '', 'init': 'p16', 'lam': 0.25}, {'tag': 'w', 'init': 'champion', 'lam': 0.0, 'lr': 0.0001}, {'tag': 'f', 'init': 'p16', 'lam': 0.0}])
        self.assertTrue(all(n == 'pack-auto-11-train' for _, n in seen)); self.assertNotIn('pools', G); self.assertNotIn('recipe_audit', G); self.assertNotIn('reject_counted', G)
        self.assertEqual(self.a.st['rejects'], 0)  # generation < 12: close_gen is not used (rejects are counted per candidate in reject())

    def test_gen11_resumed_state_keeps_its_recipes(self):
        G, seen = self.gen(11); G['recipes'] = [{'tag': '', 'init': 'p16', 'lam': 0.25}, {'tag': 'w', 'init': 'champion', 'lam': 0.0, 'lr': 0.0001}]; G['train_packs'] = [G['pack']]
        self.a.do_gen(11); self.assertEqual([r['tag'] for r, _ in seen], ['', 'w'])

    def test_p16_controls_only_every_fourth_generation_from_16(self):
        for k, expect in ((13, ['c0', 'v1', 'v2', 'v3']), (15, ['c0', 'v1', 'v2', 'v3']), (14, ['c0', 'v1', 'v2', 'v3']), (16, ['c0', 'v1', 'v2', 'v3', '', 'f']), (20, ['c0', 'v1', 'v2', 'v3', '', 'f']), (24, ['c0', 'v1', 'v2', 'v3', '', 'f'])):
            a = self.a; a.st['gens'][str(k - 1)] = {'pack': make_pack(a.R, f'pk{k}', 800000)}
            G = {'pack': make_pack(a.R, f'cur{k}', 1000000)}; self.assertEqual([r['tag'] for r in a.recipes_gen12(k, G)], expect, k)
        G = {'pack': make_pack(self.a.R, 'cur12', 1000000)}; recs = self.a.recipes_gen12(16, G)
        self.assertEqual(recs[4], {'tag': '', 'init': 'p16', 'lam': 0.25}); self.assertEqual(recs[5], {'tag': 'f', 'init': 'p16', 'lam': 0.0})
        self.assertEqual(self.a.recipes_gen12(12, G)[0], {'tag': 'c0', 'init': 'champion', 'lam': 0.0, 'lr': 2e-4, 'epochs': 20, 'prev': 4})

    def test_gen12_without_champion_checkpoint_falls_back(self):
        G, seen = self.gen(12, with_ckpt=False); self.a.do_gen(12)
        self.assertEqual([r['tag'] for r, _ in seen], ['', 'f']); self.assertIn('FALLBACK', log_text(self.a))

    def test_reject_accounting_one_per_generation(self):
        a = self.a; C = {'final': 'H0'}
        a.reject(11, C, 'n', 'x', {}); a.reject(11, C, 'n', 'x', {}); self.assertEqual(a.st['rejects'], 2)  # legacy: per candidate
        a.st['rejects'] = 0
        G, seen = self.gen(12); a.do_gen(12)  # all four H0
        self.assertEqual(a.st['rejects'], 1); self.assertTrue(G['reject_counted'])
        a.do_gen(12); self.assertEqual(a.st['rejects'], 1)  # resume: counted once
        for _ in range(4): a.reject(12, C, 'n', 'x', {})
        self.assertEqual(a.st['rejects'], 1)  # per-candidate rejects do not count for k>=12
        a.st['rejects'] = 3; a.new_gen(13); self.assertEqual(a.st['gens']['13']['variant'], 3)  # variant escalation (rejects % 4) still works
        a.st['rejects'] = 5; a.new_gen(14); self.assertEqual(a.st['gens']['14']['variant'], 1); self.assertEqual(a.st['gens']['14']['teacher_name'], 'chmp')  # teacher = champion

    def test_gen_with_promotion_or_technical_failures_counts_nothing(self):
        a = self.a
        G, seen = self.gen(12); a.fake_final = {'v1': 'PROMOTED-FULL'}; a.do_gen(12); self.assertEqual(a.st['rejects'], 0); self.assertFalse(G['reject_counted'])
        a2 = make_auto(tempfile.mkdtemp(prefix='rec2_'))
        for g in range(5, 12): a2.st['gens'][str(g)] = {'pack': make_pack(a2.R, f'pack-auto-{g}', 800000)}
        (a2.R / 'champions').mkdir(); (a2.R / 'champions' / 'chmp-best.pt').write_text('c')
        a2.st['gens']['12'] = {'pack': make_pack(a2.R, 'pack-auto-12', 1000000), 'variant': 0, 'done': ['selfplay', 'qc', 'mkpack', 'trainpack']}
        a2.do_cand = lambda kk, G, V, rc_, tp: G.setdefault('cands', {}).__setitem__(f'h512-a{kk}{rc_["tag"]}', {'final': 'TECHNICAL'})
        a2.do_gen(12); self.assertEqual(a2.st['rejects'], 0)

    def test_train_command_of_v2_and_promotion_evidence(self):
        a = self.a; G, seen = self.gen(12)
        a.do_cand = type(a).do_cand.__get__(a)  # real do_cand
        cmds = []
        def fake_run(name, cmd, logf, env=None, **kw):
            cmds.append((name, cmd))
            if name.startswith('train'): (a.R / name.split('train-')[1]).mkdir(exist_ok=True); (a.R / name.split('train-')[1] / 'best.pt').write_text('x'); return 0
            return 1  # export fails technically -> candidate ends
        a.run = fake_run; a.do_gen(12)
        by = {n: c for n, c in cmds if n.startswith('train')}; self.assertEqual(sorted(by), ['train-h512-a12c0', 'train-h512-a12v1', 'train-h512-a12v2', 'train-h512-a12v3'])
        v2 = by['train-h512-a12v2']; g = lambda c, flag: c[c.index(flag) + 1]
        self.assertEqual((g(v2, '--epochs'), g(v2, '--lr'), g(v2, '--wdl-lambda'), g(v2, '--seed'), g(v2, '--batch'), g(v2, '--lr-final-ratio')), ('32', '0.0002', '0.0', '6', '16384', '0.1'))
        self.assertTrue(g(v2, '--pack').endswith('pack-auto-12-train-p2')); self.assertIn('--qat', v2); self.assertEqual(g(v2, '--init-checkpoint'), G['start_ckpt'])
        self.assertEqual((g(by['train-h512-a12v1'], '--lr'), g(by['train-h512-a12v3'], '--wdl-lambda'), g(by['train-h512-a12c0'], '--epochs')), ('0.0001', '0.1', '20'))
        self.assertEqual(G['cands']['h512-a12v2']['recipe']['epochs'], 32); self.assertEqual(G['cands']['h512-a12v2']['epochs'], 32)


class SourceChecks(unittest.TestCase):
    def test_queue_scripts_use_leases(self):
        for n, owner in (('n6_lmr_queue.py', 'lmr_queue'), ('n6_queue4.py', 'queue4'), ('n6_queue5.py', 'queue5')):
            t = (TOOLS / n).read_text(encoding='utf-8')
            self.assertNotIn('acquire_ctl', t); self.assertNotIn('release_ctl', t); self.assertIn("from n6_leases import Lease, WaitReporter", t)
            self.assertIn("Lease(R, 'cpu_fixed', units=conc", t); self.assertIn("Lease(R, 'cpu_tc'", t); self.assertIn(f"owner='{owner}'", t); self.assertIn('legacy_ctl=True', t)

    def test_unchanged_files_are_identical_to_live_copies(self):
        live = TOOLS.parents[1] / 'bt-nr' / 'tools'
        if not live.exists(): self.skipTest('live tree not next to this worktree')
        for n in ('n6_gen2_scheduler.py', 'n6_ctl_guard.py'):
            self.assertEqual((TOOLS / n).read_bytes(), (live / n).read_bytes(), n)


if __name__ == '__main__': unittest.main(verbosity=1)
