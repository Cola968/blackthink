#!/usr/bin/env python3
"""Owner priority 1 (2026-12-22): technical acceptance of LazyAccumulator and StagedPicker, each separately on MAX-A2 (build-OD source + A2).
PRE-REGISTERED per feature: (1) ctest perft/search/uci/nnue_kb/nnue_mirror/tt_halfmove/n6_correctness (+ nnue for lazy) all pass;
(2) PGO build, option OFF identical to build-OD and option ON identical to OFF at 200k nodes on 20 positions (bm, nodes, score, pv), A2 options;
(3) exclusive NPS, option off/on alternating, same binary; (4) only if (1)+(2) pass: TC SPRT option on vs off appended to the night queue.
A failure is reported, nothing is fixed on Codex branches. No strength claim from parity or NPS."""
import json, random, shutil, statistics as st, subprocess, sys, time
from pathlib import Path
import chess
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; F = R / 'fastcheck'; O = R / 'n7/max-features'; O.mkdir(exist_ok=True)
sys.path.insert(0, str(F)); sys.path.insert(0, str(W / 'bt-nr/tools'))
from build_variant import env, CM
from n6_leases import Lease
import n7_max_run as m
NOWIN, BELOW = 0x08000000, 0x4000
CXX = W / 'llvm-mingw-20261202-ucrt-x86_64/bin/clang++.exe'; NINJA = W / 'pytorch-v05-cu132/Scripts/ninja.exe'; PY = W / 'pytorch-v05-cu132/Scripts/python.exe'
FEATURES = {'lazy': ('bt-max-lazy', 'LazyAccumulator', 'true', 'perft|search|uci|nnue_kb|nnue_mirror|tt_halfmove|n6_correctness|nnue'),
            'staged': ('bt-max-staged', 'StagedPicker', '1', 'perft|search|uci|nnue_kb|nnue_mirror|tt_halfmove|n6_correctness')}
def L(x): open(O / 'run.log', 'a', encoding='utf-8').write(time.strftime('%F %T ') + x + '\n')
def sh(name, cmd, timeout=1800):
    with open(O / f'{name}.log', 'a', encoding='utf-8', errors='replace') as f: rc = subprocess.run(list(map(str, cmd)), stdout=f, stderr=subprocess.STDOUT, env=env, cwd=str(O), timeout=timeout, creationflags=BELOW | NOWIN).returncode
    L(f'{name} rc={rc}'); return rc
def configure(src, B, cxx='', ld=''):
    return [CM / 'cmake.exe', '-S', W / src, '-B', B, '-G', 'Ninja', '-DCMAKE_BUILD_TYPE=Release', f'-DCMAKE_CXX_COMPILER={CXX}', f'-DCMAKE_MAKE_PROGRAM={NINJA}', f'-DPython3_EXECUTABLE={PY}', f'-DBT_PYTHON={PY}',
            f'-DCMAKE_CXX_FLAGS_RELEASE=-O3 -DNDEBUG {cxx}', f'-DCMAKE_EXE_LINKER_FLAGS=-static -Wl,--stack,67108864 {ld}']
def profile_roots(n):
    rnd = random.Random(777); out = []
    while len(out) < n:
        b = chess.Board()
        for _ in range(rnd.randint(10, 40)):
            moves = list(b.legal_moves)
            if not moves: break
            b.push(rnd.choice(moves))
        if not b.is_game_over(): out.append(b.fen())
    return out
def pgo(name, src, option, value):
    prof = F / f'pgo/prof-{name}'; shutil.rmtree(prof, ignore_errors=True); prof.mkdir(parents=True); Bi, Bf = F / f'build-{name}-inst', F / f'build-{name}'
    if sh(f'{name}-cfg-inst', configure(src, Bi, f'-fprofile-instr-generate={prof}/p%p.profraw', '-fprofile-instr-generate')) or sh(f'{name}-build-inst', [CM / 'cmake.exe', '--build', Bi, '-j', '2', '--target', 'blackthink']): return None
    roots = profile_roots(120)
    for i, fen in enumerate(roots):   # not the parity positions; half with the feature on
        m.search(str(Bi / 'blackthink.exe'), m.A2 + ([f'{option}={value}'] if i % 2 else []), fen, 'nodes 100000')
    raws = list(prof.glob('*.profraw')); L(f'{name}: {len(roots)} profile positions, {len(raws)} profraw files')
    if not raws or sh(f'{name}-profdata', [CXX.parent / 'llvm-profdata.exe', 'merge', '-o', prof / 'merged.profdata', *raws]): return None
    if sh(f'{name}-cfg', configure(src, Bf, f'-fprofile-instr-use={prof}/merged.profdata -Wno-profile-instr-unprofiled -Wno-profile-instr-out-of-date')) or sh(f'{name}-build', [CM / 'cmake.exe', '--build', Bf, '-j', '2', '--target', 'blackthink']): return None
    return str(Bf / 'blackthink.exe')
def differences(a, b):
    key = lambda x: (x['bm'], x['nodes'], x['score'], x['pv'])
    return sum(key(m.search(a[0], a[1], f, 'nodes 200000')) != key(m.search(b[0], b[1], f, 'nodes 200000')) for f in m.fens()[:20])
def main():
    res = {}
    with Lease(R, 'cpu_fixed', units=2, owner='claude-max-features', note='Lazy/StagedPicker acceptance on MAX-A2', max_hold=3600, timeout=24 * 3600):
        for n, (src, option, value, tests) in FEATURES.items():
            r = res[n] = {'head': subprocess.run(['git', '-C', str(W / src), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip(), 'passed': False}
            try:
                T = F / f'build-max-{n}-test'
                if sh(f'{n}-cfg-test', configure(src, T) + ['-DBT_ENABLE_RESOURCE_TESTS=ON']) or sh(f'{n}-build-test', [CM / 'cmake.exe', '--build', T, '-j', '2']): r['failed'] = 'build'; continue
                if sh(f'{n}-ctest', [CM / 'ctest.exe', '--test-dir', T, '--output-on-failure', '-j', '1', '-R', f'^({tests})$']): r['failed'] = 'ctest'; continue
                exe = pgo('MAX' + n, src, option, value)
                if not exe: r['failed'] = 'pgo build'; continue
                on = m.A2 + [f'{option}={value}']
                r.update(exe=exe, diff_off_vs_od=differences((m.CAND, m.A2), (exe, m.A2)), diff_on_vs_off=differences((exe, m.A2), (exe, on)))
                r['passed'] = r['diff_off_vs_od'] == 0 and r['diff_on_vs_off'] == 0
                if not r['passed']: r['failed'] = 'parity'
            except Exception as e: r['failed'] = repr(e)[:300]
            finally: (O / 'results.json').write_text(json.dumps(res, indent=1)); L(f'{n}: {r}')
    good = [n for n in res if res[n]['passed']]
    if good:
        with Lease(R, 'cpu_tc', owner='claude-max-features-nps', note='Lazy/StagedPicker NPS (exclusive)', max_hold=1200, timeout=24 * 3600):
            for n in good:
                option, value = FEATURES[n][1], FEATURES[n][2]; x = {'off': [], 'on': []}
                for rnd in range(4):
                    for mode in (('off', 'on') if rnd % 2 == 0 else ('on', 'off')):
                        x[mode].append(st.mean(m.search(res[n]['exe'], m.A2 + ([f'{option}={value}'] if mode == 'on' else []), f, 'movetime 500')['nps'] for f in m.fens()[:12]))
                res[n]['nps'] = {k: st.median(v) for k, v in x.items()}; res[n]['nps_gain_pct'] = round(100 * (res[n]['nps']['on'] / res[n]['nps']['off'] - 1), 2); L(f"{n} nps {res[n]['nps_gain_pct']} %")
                (O / 'results.json').write_text(json.dumps(res, indent=1))
        q = R / 'pipeline/night.jsonl'; lines = [l for l in q.read_text(encoding='utf-8').splitlines() if l.strip()]
        new = [json.dumps(dict(id=f'max-a2-{n}-tc', cand=res[n]['exe'], base=res[n]['exe'], cand_opts=m.A2 + [f'{FEATURES[n][1]}={FEATURES[n][2]}'], base_opts=m.A2, net=m.NET, tc='10+0.1', max_pairs=3000, elo0=0, elo1=5,
                               why=f'{n} on MAX-A2, parity passed, NPS {res[n]["nps_gain_pct"]} %')) for n in good if not any(f'"max-a2-{n}-tc"' in l for l in lines)]
        q.write_text('\n'.join(lines[:1] + new + lines[1:]) + '\n', encoding='utf-8')   # directly after the MAX-A2 long-TC confirmation
    L('done'); return 0
if __name__ == '__main__': sys.exit(main())
