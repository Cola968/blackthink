"""Gen-2 fully automatic campaign: selfplay -> QC -> pack -> train -> export -> SPRT (fixed-node, STC)
-> champion selection -> next generation.  Resumable state machine (state.json), quarantine only:
never touches main / Lichess / release.  Watchdog: tools/n6_gen2_watchdog.py.
Usage: python n6_gen2_auto.py --root <gen2-run> [--w <work dir>]   (detached, below-normal priority)
Control files in <root>/auto: PAUSE (no new stage starts, running child continues), STOP (halt after current stage).
"""
FIXED_LIMIT = 3000   # s wall limit fixed-node SPRT (typ. ~1100 s)
STC_LIMIT = 3600     # s wall limit STC SPRT (typ. ~700-1500 s)
EXT_PAIRS = 100; EXT_LIMIT = 4800; SPSA_ITERS = 50; SPSA_LIMIT = 9000
import argparse, ctypes, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

BELOW = 0x00004000; NEWGRP = 0x00000200; NOWIN = 0x08000000


def now(): return time.strftime('%Y-%m-%d %H:%M:%S')


class Blocked(Exception): pass


class Auto:
    def __init__(s, a):
        s.W = Path(a.w); s.R = Path(a.root); s.A = s.R / 'auto'; s.A.mkdir(exist_ok=True)
        s.py = str(s.W / 'pytorch-v05-cu132/Scripts/python.exe')
        s.tools = s.W / 'bt-nr/tools'; s.native = s.W / 'gen2-native'
        s.sp_engine = str(s.native / 'build/bt_selfplay.exe')
        s.rc1 = str(s.W / 'n51-night-2026-12-12/n6pilot/rc-package1/package/blackthink.exe')
        s.sprt = str(s.W / 'blackthink-n4-rapid-iteration/tools/sprt.py')
        s.openings = str(s.W / 'blackthink-n4-rapid-iteration/tools/openings/balanced_8ply.txt')
        s.excl = str(s.R / 'exclude-keys.hex')
        s.sf = s.A / 'state.json'; s.log = s.A / 'auto.log'
        s.st = json.loads(s.sf.read_text()) if s.sf.exists() else None

    # ---- infrastructure
    def L(s, m):
        with s.log.open('a', encoding='utf-8') as f: f.write(f'{now()} {m}\n')

    def save(s):
        s.st['heartbeat'] = time.time(); s.st['orch_pid'] = os.getpid()
        t = s.sf.with_suffix('.tmp'); t.write_text(json.dumps(s.st, indent=1)); os.replace(t, s.sf)

    def kill_tree(s, pid):
        if pid: subprocess.run(['taskkill', '/T', '/F', '/PID', str(pid)], capture_output=True)

    def kill_selfplay_for(s, out):
        # only bt_selfplay workers whose command line points into OUR out dir
        ps = ("Get-CimInstance Win32_Process -Filter \"name='bt_selfplay.exe'\" | Where-Object { $_.CommandLine -like '*"
              + str(out).replace('\\', '\\\\').replace("'", "''") + "*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
        subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True)

    def run(s, name, cmd, logf, env=None, cwd=None, limit=None):
        e = dict(os.environ); e.update(env or {})
        with open(logf, 'ab') as lf:
            p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=e, cwd=cwd, creationflags=BELOW | NEWGRP | NOWIN)
        s.st['child'] = {'pid': p.pid, 'stage': name, 'log': str(logf), 'start': time.time()}; s.save()
        t0 = time.time()
        while p.poll() is None:
            time.sleep(10); s.save(); s.ensure_watchdog()
            if limit and time.time() - t0 > limit:
                s.L(f'{name} TIME LIMIT {limit}s reached -> killing own child tree'); s.kill_tree(p.pid); time.sleep(3)
                s.st['child'] = None; s.save(); return -999
        s.st['child'] = None; s.save()
        s.L(f'{name} exit {p.returncode}'); return p.returncode

    def codex_active(s):
        # Codex counts as active if the coordination branch has a commit within 3 h that is not an automatic status/Claude commit
        try:
            r = subprocess.run(['git', '-C', str(s.W / 'bt-n51'), 'fetch', '-q', 'origin', 'claude/n51-night'], capture_output=True, timeout=60)
            o = subprocess.run(['git', '-C', str(s.W / 'bt-n51'), 'log', '-40', '--format=%ct|%s', 'origin/claude/n51-night'], capture_output=True, text=True).stdout
            for ln in o.splitlines():
                ts, sub = ln.split('|', 1)
                if time.time() - int(ts) < 3 * 3600 and not sub.startswith(('N6 status', 'Claude')): return True
        except Exception as e: s.L(f'codex_active check failed: {e}'); return True  # unknown -> do not take over
        return False

    def side_stages(s, k):
        s.gate()
        if s.st.get('promos_since_ext', 0) >= 2 or (s.A / 'EXTERNAL_NOW').exists():
            s.external(k); (s.A / 'EXTERNAL_NOW').unlink(missing_ok=True)
        if s.st['rejects'] >= 2 and not s.st.get('spsa_done') and not s.codex_active():
            s.spsa(k)

    def external(s, k):
        ch = s.st['champion']; res = {'time': now(), 'champion': ch['name'], 'sha256': ch['sha256'], 'tc': '10+0.1', 'threads': 1, 'hash_mb': 64, 'vs': {}}
        s.L(f'external measurement of {ch["name"]} (after {s.st.get("promos_since_ext")} promotions)')
        # opponents only (never teachers): Stash 30/33/37 (self-built from official source) + the three 24-hour LLM engines (final/*.exe)
        opps = [(f'stash-{v}', s.W / f'ext-engines/stash-{v}.exe') for v in (30, 33, 37)] + \
               [(n, s.W / f'ext-engines/llm/{n}.exe') for n in ('fable-5.2', 'opus-5.5', 'sonnet-5.5')]
        for oname, opp in opps:
            if not opp.exists(): res['vs'][oname] = 'binary missing'; continue
            v = oname; s.gate(); st = s.R / 'sprt' / f'ext-{ch["name"]}-{oname}'
            cmd = [s.py, '-u', s.sprt, '--candidate', s.rc1, '--baseline', str(opp), '--cand-opt', f'EvalFile={ch["bnn"]}', '--cand-opt', 'Hash=64',
                   '--cand-opt', 'Threads=1', '--base-opt', 'Hash=64', '--base-opt', 'Threads=1', '--openings', s.openings, '--tc', '10+0.1',
                   '--concurrency', '8', '--max-pairs', str(EXT_PAIRS), '--min-pairs', str(EXT_PAIRS), '--no-sprt-stop', '--elo0', '0', '--elo1', '15',
                   '--alpha', '.05', '--beta', '.05', '--state', str(st) + '.jsonl', '--pgn', str(st) + '.pgn']
            for kv in s.st.get('search_opts', []): cmd += ['--cand-opt', kv]
            s.run(f'external-{oname}', cmd, str(st) + '.log', limit=EXT_LIMIT)
            res['vs'][oname] = s.verdict(str(st) + '.log')[2]
        with (s.A / 'external.jsonl').open('a', encoding='utf-8') as f: f.write(json.dumps(res) + '\n')
        s.st['promos_since_ext'] = 0; s.save(); s.result(k, 'EXTERNAL', ch['name'], res['vs'])

    def spsa(s, k):
        # Compact SPSA over UCI search options (no engine code change): theta+ vs theta- with the champion net on both sides, 3+0.03.
        P = {'RFPMargin': (80, 0, 400, 20), 'RFPDepth': (6, 0, 12, 1), 'NMPBase': (3, 1, 8, 1), 'NMPDiv': (6, 1, 32, 2),
             'NMPMinDepth': (3, 2, 12, 1), 'LMRBase': (75, 0, 300, 20), 'LMRDiv': (225, 50, 600, 40), 'AspDelta': (25, 5, 200, 8)}
        import random
        rnd = random.Random(20261216 + k); ch = s.st['champion']; th = {n: float(v[0]) for n, v in P.items()}
        for kv in s.st.get('search_opts', []): n, v = kv.split('='); th[n] = float(v)
        start = dict(th); t0 = time.time(); s.L(f'SPSA start (rejects={s.st["rejects"]}, Codex inactive): {start}')
        for it in range(SPSA_ITERS):
            if time.time() - t0 > SPSA_LIMIT: break
            s.gate(); eta = 1.0 / (1 + it / 20.0); d = {n: rnd.choice((-1, 1)) for n in P}
            def opts(sign): return [f'{n}={int(round(min(P[n][2], max(P[n][1], th[n] + sign * d[n] * P[n][3]))))}' for n in P]
            st = s.R / 'sprt' / f'spsa-{k}-{it}'
            cmd = [s.py, '-u', s.sprt, '--candidate', s.rc1, '--baseline', s.rc1, '--cand-opt', f'EvalFile={ch["bnn"]}', '--cand-opt', 'Hash=64',
                   '--base-opt', f'EvalFile={ch["bnn"]}', '--base-opt', 'Hash=64', '--openings', s.openings, '--tc', '3+0.03', '--concurrency', '8',
                   '--max-pairs', '32', '--min-pairs', '32', '--no-sprt-stop', '--elo0', '0', '--elo1', '15', '--alpha', '.05', '--beta', '.05',
                   '--state', str(st) + '.jsonl', '--pgn', str(st) + '.pgn']
            for kv in opts(1): cmd += ['--cand-opt', kv]
            for kv in opts(-1): cmd += ['--base-opt', kv]
            s.run(f'spsa-{k}-{it}', cmd, str(st) + '.log', limit=900)
            num = s.verdict(str(st) + '.log')[2]
            if not num: continue
            g = max(-1.0, min(1.0, num['elo'] / 30.0))
            for n in P: th[n] = min(P[n][2], max(P[n][1], th[n] + eta * g * d[n] * P[n][3]))
            s.L(f'SPSA it {it}: d_elo {num["elo"]:+.1f} theta {({n: round(v, 1) for n, v in th.items()})}')
        final = [f'{n}={int(round(v))}' for n, v in th.items()]
        base = [f'{n}={int(round(v))}' for n, v in start.items()]
        # validation: tuned vs previous options with the same net, STC; adopt only on SPRT H1
        st = s.R / 'sprt' / f'spsa-{k}-validate'
        cmd = [s.py, '-u', s.sprt, '--candidate', s.rc1, '--baseline', s.rc1, '--cand-opt', f'EvalFile={ch["bnn"]}', '--cand-opt', 'Hash=128',
               '--base-opt', f'EvalFile={ch["bnn"]}', '--base-opt', 'Hash=128', '--openings', s.openings, '--tc', '3+0.03', '--concurrency', '8',
               '--max-pairs', '400', '--min-pairs', '100', '--elo0', '0', '--elo1', '15', '--alpha', '.05', '--beta', '.05',
               '--state', str(st) + '.jsonl', '--pgn', str(st) + '.pgn']
        for kv in final: cmd += ['--cand-opt', kv]
        for kv in base: cmd += ['--base-opt', kv]
        s.run(f'spsa-{k}-validate', cmd, str(st) + '.log', limit=STC_LIMIT)
        v = s.verdict(str(st) + '.log'); ok = v[0] == 'H1'
        if ok: s.st['search_opts'] = final
        s.st['spsa_done'] = True; s.save()
        s.result(k, 'SPSA-ADOPTED' if ok else 'SPSA-NOT-ADOPTED', ch['name'], {'start': base, 'final': final, 'validation': v})

    def ensure_watchdog(s):
        hb = s.A / 'watchdog.hb'
        if hb.exists() and time.time() - hb.stat().st_mtime < 180: return
        wd = str(s.tools / 'n6_gen2_watchdog.py')
        try: spawn_detached(s.py, ['-u', wd, '--root', str(s.R), '--w', str(s.W)], str(s.A / 'watchdog'))
        except Exception as e: s.L(f'watchdog spawn failed: {e}')
        hb.write_text('starting'); s.L('watchdog (re)started by orchestrator')

    def gate(s):  # honours PAUSE/STOP between stages
        while (s.A / 'PAUSE').exists():
            s.st['paused'] = True; s.save(); time.sleep(20)
        s.st['paused'] = False
        if (s.A / 'STOP').exists():
            s.L('STOP file found, halting'); s.st['halted'] = True; s.save(); sys.exit(0)

    # ---- champion registry
    def promote(s, g, cand, evidence):
        cd = s.R / 'champions'; cd.mkdir(exist_ok=True)
        dst = cd / f'{cand["name"]}.bnn'; shutil.copy2(cand['bnn'], dst)
        for ext in ('best.pt', 'checkpoint.pt', 'config.json'):
            src = Path(cand['run']) / ext
            if src.exists(): shutil.copy2(src, cd / f'{cand["name"]}-{ext}')
        ch = {'name': cand['name'], 'bnn': str(dst), 'sha256': sha(dst), 'promoted': now(), 'gen': g, 'evidence': evidence,
              'previous': s.st['champion']['name']}
        s.st['champion'] = ch; s.st.setdefault('history', []).append(ch)
        (cd / 'champion.json').write_text(json.dumps(ch, indent=1))

    # ---- stage helpers
    def verdict(s, logf):
        t = Path(logf).read_bytes().decode('utf-16', 'ignore') if Path(logf).read_bytes()[:2] in (b'\xff\xfe', b'\xfe\xff') \
            else Path(logf).read_bytes().decode('utf-8', 'ignore')
        t = t.replace('\x00', '')
        m = re.findall(r'verdict:\s*(H[01]) accepted', t)
        el = [x.strip()[:160] for x in t.splitlines() if 'Elo' in x or 'ordered-replay' in x]
        n = re.findall(r'pairs\s+(\d+)\s+games\s+\d+.*?Elo\s+([+-]?\d+\.\d+)\s+\[\s*([+-]?\d+\.\d+)\s*,\s*([+-]?\d+\.\d+)\s*\]', t)
        num = {'pairs': int(n[-1][0]), 'elo': float(n[-1][1]), 'lo': float(n[-1][2]), 'hi': float(n[-1][3])} if n else None
        return (m[-1] if m else 'NONE'), el[-2:], num

    def sprt_cmd(s, cand, base, mode, state, pgn, max_pairs, min_pairs, conc=8):
        c = [s.py, '-u', s.sprt, '--candidate', s.rc1, '--baseline', s.rc1,
             '--cand-opt', f'EvalFile={cand}', '--cand-opt', 'Hash=128', '--base-opt', f'EvalFile={base}', '--base-opt', 'Hash=128']
        for kv in s.st.get('search_opts', []):  # adopted SPSA parameters apply to BOTH sides (fair net comparison)
            c += ['--cand-opt', kv, '--base-opt', kv]
        c += [
             '--openings', s.openings, '--concurrency', str(conc), '--max-pairs', str(max_pairs), '--min-pairs', str(min_pairs),
             '--elo0', '0', '--elo1', '15', '--alpha', '.05', '--beta', '.05', '--state', str(state), '--pgn', str(pgn)]
        return c + (['--nodes', '25000'] if mode == 'fixed' else ['--tc', '3+0.03'])

    # ---- main loop
    def init_state(s):
        if s.st: return
        c4 = s.R / 'h512-c4.bnn'
        s.st = {'created': now(), 'gen': 5,
                'champion': {'name': 'h512-c4', 'bnn': str(c4), 'sha256': sha(c4), 'promoted': 'pre-automation', 'gen': 4,
                             'evidence': 'fixed-node SPRT chain c->c3->c4 (H1 each) + STC c4 vs H512-25M +65 on 200 games; no independent confirmation'},
                'history': [], 'gens': {}, 'rejects': 0}
        # generation 5: self-play (teacher h512-c, seed 20261219) + QC + pack already finished before automation
        s.st['gens']['5'] = {'teacher': str(s.R / 'h512-c.bnn'), 'teacher_name': 'h512-c', 'seed': 20261219,
                             'pack': str(s.R / 'pack-g21'), 'done': ['selfplay', 'qc', 'mkpack'], 'train_packs': [str(s.R / 'pack-g21')],
                             'variant': 0}
        s.save()

    VARIANTS = [  # escalation after consecutive rejected candidates (no repetition of a refuted setup)
        {'epochs': 12, 'lr': 0.0003, 'prev': 1, 'games': 200000, 'nodes': 2500},
        {'epochs': 16, 'lr': 0.0003, 'prev': 3, 'games': 200000, 'nodes': 2500},
        {'epochs': 16, 'lr': 0.0005, 'prev': 3, 'games': 120000, 'nodes': 5000},
        {'epochs': 20, 'lr': 0.0002, 'prev': 4, 'games': 200000, 'nodes': 2500},
    ]

    def new_gen(s, k):
        v = s.st['rejects'] % len(s.VARIANTS); ch = s.st['champion']
        s.st['gens'][str(k)] = {'teacher': ch['bnn'], 'teacher_name': ch['name'], 'seed': 20261220 + k, 'variant': v, 'done': [],
                                'pack': str(s.R / f'pack-auto-{k}')}
        s.L(f'gen {k}: teacher {ch["name"]} variant {v} {s.VARIANTS[v]}'); s.save()

    def stage_ok(s, G, name):
        return name in G['done']

    def mark(s, G, name):
        G['done'].append(name); s.save()

    def do_gen(s, k):
        G = s.st['gens'][str(k)]; V = s.VARIANTS[G['variant']]; R = s.R
        out = R / f'sp-auto-{k}'; qout = R / f'pack-auto-{k}-q'; name = f'h512-a{k}'; run = R / name
        env = {'PYTHONPATH': str(s.native / 'tools')}
        # 1 selfplay (resumable; a stale lock may only exist after OUR processes were killed -> clean those first)
        if not s.stage_ok(G, 'selfplay'):
            for attempt in range(5):
                s.gate()
                lock = out / 'owner.lock'
                if lock.exists():
                    s.kill_selfplay_for(out); time.sleep(3)
                    pidf = lock / 'pid.txt'; old = int(pidf.read_text()) if pidf.exists() and pidf.read_text().strip().isdigit() else 0
                    s.kill_tree(old); time.sleep(2)
                    shutil.rmtree(lock, ignore_errors=True); s.L(f'removed stale lock of own killed supervisor {out.name}')
                cmd = [s.py, '-u', str(s.native / 'tools/n6_native_supervisor.py'), '--engine', s.sp_engine, '--eval-file', G['teacher'],
                       '--out', str(out), '--workers', '8', '--games', str(V['games']), '--nodes', str(V['nodes']),
                       '--fast-nodes', str(V['nodes']), '--sample-every', '1', '--block-games', '500', '--seed', str(G['seed'])]
                if s.run(f'selfplay-{k}', cmd, R / f'auto-sp-{k}.log', env) == 0: break
                s.kill_selfplay_for(out); time.sleep(30)
            else:
                return s.block(f'selfplay gen {k} failed 5x')
            s.mark(G, 'selfplay')
        # 2 QC (same seed as selfplay; exclusion keys include all holdouts/suites)
        if not s.stage_ok(G, 'qc'):
            s.gate()
            if qout.exists(): shutil.rmtree(qout)
            roots = []
            for d in sorted(out.glob('worker-*')): roots += ['--root', str(d)]
            cmd = [s.py, '-u', str(s.native / 'tools/n6_native_qc.py')] + roots + ['--out', str(qout), '--exclude-keys', s.excl, '--seed', str(G['seed'])]
            if s.run(f'qc-{k}', cmd, R / f'auto-qc-{k}.log', env) != 0: return s.block(f'qc gen {k} failed')
            s.mark(G, 'qc')
        # 3 trainer-format pack (hash-verified hardlinks)
        if not s.stage_ok(G, 'mkpack'):
            pk = Path(G['pack']); r = subprocess.run([s.py, str(R / 'mkpack.py'), str(qout), str(pk)], capture_output=True, text=True)
            if r.returncode != 0 or 'ok' not in r.stdout: return s.block(f'mkpack gen {k}: {r.stderr[-300:]}')
            s.mark(G, 'mkpack')
        # 4 training pack list: this generation + previous fresh packs (more data, as measured: fresh data in fine-tune role helps)
        if 'train_packs' not in G:
            packs = [G['pack']]
            for j in range(k - 1, 4, -1):
                if len(packs) > V['prev']: break
                pj = s.st['gens'].get(str(j), {}).get('pack')
                if pj and Path(pj, 'manifest.json').exists(): packs.append(pj)
            G['train_packs'] = packs; s.save()
        tp = R / f'pack-auto-{k}-train'
        if not s.stage_ok(G, 'trainpack'):
            tp.mkdir(exist_ok=True); files = []
            for i, p in enumerate(G['train_packs']):
                m = json.loads(Path(p, 'manifest.json').read_text())
                for f in m['files']:
                    if f['split'] == 'train' or (f['split'] == 'validation' and i == 0):
                        dn = f'p{i}-{f["file"]}'; d = tp / dn
                        if not d.exists(): os.link(Path(p) / f['file'], d)
                        files.append({'file': dn, 'rows': f['rows'], 'sha256': f['sha256'], 'split': f['split']})
            (tp / 'manifest.json').write_text(json.dumps({'format': 'BTDATA1', 'record_bytes': 32, 'files': files,
                                                          'release_approved': False, 'status': 'quarantine-own-selfplay'}, indent=1))
            s.mark(G, 'trainpack')
        # 5 train (recipe C: pretrain h512-p16 on clean old data -> fine-tune on fresh data)
        if not s.stage_ok(G, 'train'):
            s.gate()
            cmd = [s.py, '-u', str(s.tools / 'nnue_train.py'), '--pack', str(tp), '--out', str(run), '--hidden', '512', '--arch', '2',
                   '--bucket-scheme', '1', '--qat', '--epochs', str(V['epochs']), '--batch', '16384', '--lr', str(V['lr']),
                   '--lr-final-ratio', '0.1', '--wdl-lambda', '0.25', '--save-best', '--seed', '6', '--device', 'cuda',
                   '--owner-approved-gpu', '--stream-chunk-rows', '262144', '--init-checkpoint', str(R / 'h512-p16/best.pt')]
            if run.exists(): shutil.rmtree(run)
            if s.run(f'train-{k}', cmd, R / f'auto-train-{k}.log', limit=7200) != 0 or not (run / 'best.pt').exists(): return s.block(f'train gen {k} failed')
            s.mark(G, 'train')
        # 6 export + Q3 gates + engine cross-check
        bnn = R / f'{name}.bnn'; q3 = R / f'{name}-q3.json'
        if not s.stage_ok(G, 'export'):
            s.gate()
            cmd = [s.py, '-u', str(s.tools / 'nnue_export.py'), '--run', str(run), '--pack', str(tp), '--checkpoint', 'best.pt', '--out', str(bnn),
                   '--report', str(q3), '--engine', s.rc1, '--fast-validation']
            rc = s.run(f'export-{k}', cmd, R / f'auto-export-{k}.log', limit=3600)
            ok = False
            if rc == 0 and q3.exists():
                d = json.loads(q3.read_text()); g = d.get('q3_gates', {})
                ok = d['engine_cross_check']['mismatches'] == 0 and all(v for k2, v in g.items() if isinstance(v, bool) and 'binding only without QAT' not in k2)  # PTQ gate is not binding for QAT runs (same flag was False for the c4 champion)
            if not ok: return s.reject(k, G, name, 'export/Q3 gate failed', {}, count=False)
            G['sha256'] = sha(bnn); s.mark(G, 'export')
        cand = {'name': name, 'bnn': str(bnn), 'run': str(run)}
        champ = s.st['champion']
        # 7 fixed-node SPRT vs champion
        sd = R / 'sprt'; sd.mkdir(exist_ok=True)
        if not s.stage_ok(G, 'sprt_fixed'):
            s.gate(); lg = sd / f'{name}-vs-{champ["name"]}.log'
            cmd = s.sprt_cmd(bnn, champ['bnn'], 'fixed', sd / f'{name}-vs-{champ["name"]}.jsonl', sd / f'{name}-vs-{champ["name"]}.pgn', 1500, 100)  # max 1500 pairs AND FIXED_LIMIT wall seconds: undecided -> rejected
            rc = s.run(f'sprt-fixed-{k}', cmd, lg, limit=FIXED_LIMIT); G['fixed_timeout'] = rc == -999
            G['fixed'] = s.verdict(lg); G['fixed_vs'] = champ['name']; s.mark(G, 'sprt_fixed')
        if G['fixed'][0] != 'H1': return s.reject(k, G, name, f'fixed-node SPRT {G["fixed"]}', {}, count=not G.get('fixed_timeout'))
        # 8 STC confirmation (time-based -> run alone; this orchestrator is the only CPU load of ours)
        if not s.stage_ok(G, 'sprt_stc'):
            s.gate(); lg = sd / f'{name}-vs-{champ["name"]}-stc.log'
            cmd = s.sprt_cmd(bnn, champ['bnn'], 'stc', sd / f'{name}-vs-{champ["name"]}-stc.jsonl', sd / f'{name}-vs-{champ["name"]}-stc.pgn', 300, 60)
            rc = s.run(f'sprt-stc-{k}', cmd, lg, limit=STC_LIMIT); G['stc_timeout'] = rc == -999
            G['stc'] = s.verdict(lg); s.mark(G, 'sprt_stc')
        if G['stc'][0] == 'H0': return s.reject(k, G, name, f'STC SPRT rejected {G["stc"]}', {})
        if G['stc'][0] != 'H1' and not (G['stc'][2] and G['stc'][2]['elo'] > 0):  # undecided at pair/time limit: need positive point estimate
            return s.reject(k, G, name, f'STC undecided without positive estimate {G["stc"]}', {}, count=not G.get('stc_timeout'))
        # 9 promote
        ev = {'fixed_node': G['fixed'], 'stc_3+0.03': G['stc'], 'vs': champ['name'], 'q3': str(q3)}
        s.promote(k, cand, ev); s.st['rejects'] = 0; s.st['spsa_done'] = False; s.st['promos_since_ext'] = s.st.get('promos_since_ext', 0) + 1
        s.result(k, 'PROMOTED', name, ev); s.L(f'gen {k}: PROMOTED {name} over {champ["name"]}')

    def reject(s, k, G, name, why, ev, count=True):
        # count=False: technical failure (export gate, test time-out/kill) - NOT a sporting result, does not feed the SPSA trigger
        if count: s.st['rejects'] += 1
        s.result(k, 'REJECTED' if count else 'TECHNICAL-NOT-COUNTED', name, {'why': why, 'fixed': G.get('fixed'), 'stc': G.get('stc')})
        s.L(f'gen {k}: REJECTED {name}: {why}; champion stays {s.st["champion"]["name"]}'); s.save()

    def block(s, why):
        raise Blocked(why)

    def result(s, k, status, name, ev):
        rec = {'time': now(), 'gen': k, 'candidate': name, 'status': status, 'evidence': ev, 'champion_after': s.st['champion']['name']}
        with (s.A / 'results.jsonl').open('a', encoding='utf-8') as f: f.write(json.dumps(rec) + '\n')
        try:
            doc = s.W / 'bt-nr/docs/V0.5/N6-GEN2-AUTO-LOG-2026-12-16.md'
            lines = [json.loads(x) for x in (s.A / 'results.jsonl').read_text(encoding='utf-8').splitlines()]
            t = ['# N6 Gen-2 automatic campaign log (quarantine; no release, no Lichess, no main)', '',
                 'Automatically generated by `tools/n6_gen2_auto.py`. Each row: candidate vs the champion at that time; fixed-node 25k SPRT [0,15] then STC 3+0.03 SPRT [0,15] (gate: not H0).', '',
                 '| time | gen | candidate | status | evidence | champion after |', '|---|---|---|---|---|---|']
            for r in lines: t.append(f'| {r["time"]} | {r["gen"]} | {r["candidate"]} | {r["status"]} | `{json.dumps(r["evidence"])[:300]}` | {r["champion_after"]} |')
            doc.write_text('\n'.join(t) + '\n', encoding='utf-8')
            g = ['git', '-C', str(s.W / 'bt-nr')]
            subprocess.run(g + ['add', str(doc)], capture_output=True)
            subprocess.run(g + ['commit', '-m', f'N6 Gen-2 auto: gen {k} {name} {status}\n\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\nClaude-Session: https://claude.ai/code/session_0114tTx2JU6CRNBsoruZ41dc'], capture_output=True)
            subprocess.run(g + ['push', '-q', 'origin', 'claude/n6-nnue-repair'], capture_output=True, timeout=120)
        except Exception as e: s.L(f'result doc/push failed (non fatal): {e}')

    def main(s):
        s.init_state()
        if not take_lock(s.A / 'orch.lock'):
            print('another orchestrator holds orch.lock'); return
        import atexit; atexit.register(lambda: release_lock(s.A / 'orch.lock'))
        # adopt: a child recorded by a previous (dead) orchestrator belongs to us -> kill before resuming
        ch = s.st.get('child')
        if ch: s.kill_tree(ch['pid']); s.st['child'] = None
        s.st.pop('blocked', None); s.st.pop('halted', None); s.save(); s.L(f'orchestrator start pid {os.getpid()}')
        while True:
            k = s.st['gen']
            s.side_stages(k)
            if str(k) not in s.st['gens']: s.new_gen(k)
            try: s.do_gen(k)
            except Blocked as e:  # technical failure: retry the resumable stages (3 x, 5 min apart); then skip the generation, NOT counted as sporting rejection
                G = s.st['gens'][str(k)]; G['tech_retries'] = G.get('tech_retries', 0) + 1; s.L(f'TECHNICAL failure gen {k}: {e} (retry {G["tech_retries"]}/3)'); s.save()
                if G['tech_retries'] < 3: time.sleep(300); continue
                s.result(k, 'TECHNICAL-NOT-COUNTED', f'h512-a{k}', {'why': str(e)})
            s.st['gen'] = k + 1; s.save()


def spawn_detached(py, args, out):
    """Start a process that is NOT in our process tree (taskkill /T of the orchestrator must not kill the watchdog and vice versa):
    powershell Start-Process exits right away, so the child's parent is gone."""
    a = ' '.join('"%s"' % x for x in args)
    ps = (f"$p = Start-Process -FilePath '{py}' -ArgumentList '{a}' -RedirectStandardOutput '{out}.out' -RedirectStandardError '{out}.err' "
          "-WindowStyle Hidden -PassThru; $p.PriorityClass = 'BelowNormal'")
    subprocess.run(['powershell', '-NoProfile', '-Command', ps], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


def take_lock(d):
    # atomic: mkdir succeeds for exactly one process; a stale lock (owner pid dead) is renamed away atomically before retry
    d = Path(d)
    for _ in range(3):
        try:
            d.mkdir(); (d / 'pid.txt').write_text(str(os.getpid())); return True
        except FileExistsError:
            try: pid = int((d / 'pid.txt').read_text().strip())
            except Exception: time.sleep(1); pid = -1  # being created right now
            if pid > 0 and pid_alive(pid): return False
            try: os.rename(d, str(d) + f'.stale-{os.getpid()}-{int(time.time())}')
            except OSError: pass
    return False


def release_lock(d):
    try:
        if int((Path(d) / 'pid.txt').read_text()) == os.getpid(): shutil.rmtree(d, ignore_errors=True)
    except Exception: pass


def pid_alive(pid):
    import ctypes
    k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h: return False
    code = ctypes.c_ulong(); k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
    return code.value == 259  # STILL_ACTIVE


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--w', required=True)
    Auto(ap.parse_args()).main()
