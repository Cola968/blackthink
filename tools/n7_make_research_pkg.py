#!/usr/bin/env python3
"""Build Blackthink-ChatGPT-Research (copy/compress only). Part 1: everything except parity (needs engine runs, done after the exclusive window)."""
import json, hashlib, shutil, subprocess, struct, random, re, io, tarfile, sys
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); NR = W / 'bt-nr'; R = W / 'gen2-run'
P = R / 'pkg-chatgpt' / 'Blackthink-ChatGPT-Research'
if P.exists(): shutil.rmtree(P)
for d in 'source-stable source-experimental networks reference-positions parity games research tests tools'.split(): (P / d).mkdir(parents=True)
man = []; missing = []
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def add(dst, origin, purpose, version=''): man.append({'file': str(dst.relative_to(P)).replace('\\', '/'), 'sha256': sha(dst), 'bytes': dst.stat().st_size, 'origin': origin, 'version': version, 'purpose': purpose})
def cp(src, dst, origin, purpose, version=''):
    src = Path(src)
    if not src.exists(): missing.append(str(src)); return
    dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst); add(dst, origin, purpose, version)
def gitdir(ref, paths, dst):
    data = subprocess.check_output(['git', '-C', str(NR), 'archive', ref, '--'] + paths); tarfile.open(fileobj=io.BytesIO(data)).extractall(dst)
    for f in Path(dst).rglob('*'):
        if f.is_file(): add(f, f'bt-nr git {ref}', 'source', ref)
SRC = ['CMakeLists.txt', 'src', 'tests', 'README.md', 'docs/NNUE_INTERFACE.md', 'docs/V0.5/CONTRACT.md', 'docs/V0.5/Q3-CONTRACT.md', 'docs/V0.5/N4-ARCH.md']
for ref, d in (('81a32c7', 'source-stable'), ('claude/n7-mirror', 'source-experimental')):
    try: gitdir(ref, SRC, P / d)
    except Exception as e: missing.append(f'{ref}: {e}')
for d in ('source-stable', 'source-experimental'):  # drop large test data if any
    for f in (P / d).rglob('*'):
        if f.is_file() and f.stat().st_size > 1_500_000: missing.append(f'omitted large source file {f.relative_to(P)}'); f.unlink(); man[:] = [m for m in man if m['file'] != str(f.relative_to(P)).replace('\\', '/')]
# networks
NETS = [('gen13-c0.bnn', 'gen2-run/champions/h512-a13c0.bnn', 'Gen13 c0 (champion, reference)'), ('n7a-mirror-seed1.bnn', 'gen2-run/n7/h512-n7a-g13.bnn', 'N7-A king mirroring, seed 6'),
        ('a12-c0.bnn', 'gen2-run/champions/h512-a12c0.bnn', 'A12 c0'), ('a11w.bnn', 'gen2-run/champions/h512-a11w.bnn', 'A11W (release fallback)'), ('a10w.bnn', 'gen2-run/champions/h512-a10w.bnn', 'A10W'),
        ('a8f.bnn', 'gen2-run/champions/h512-a8f.bnn', 'A8F (frozen fallback)'), ('h512-c4.bnn', 'gen2-run/h512-c4.bnn', 'H512-C4'), ('h512-scratch-25m.bnn', 'gen2-native/h512-scratch-25m.bnn', 'H512-25M (scratch 25M)'),
        ('n51-c_r2.bnn', 'blackthink-publish/_references/N5.1-C_R2-449H1-2026-12-13/C_R2-calibrated.bnn', 'N5.1 (C_R2 calibrated)')]
rows = []
for n, s, desc in NETS:
    s = W / s
    if not s.exists(): missing.append(str(s)); continue
    b = s.read_bytes(); u = lambda o: struct.unpack_from('<I', b, o)[0]
    hdr = {'magic': b[:4].decode('latin1'), 'file_version': u(4), 'arch_id': u(8), 'feature_set': u(12), 'hidden': u(20), 'output_buckets': u(24), 'flags(bucket scheme, v2)': u(44), 'payload_bytes': struct.unpack_from('<Q', b, 48)[0]}
    cp(s, P / 'networks' / n, str(s.relative_to(W)), desc); rows.append((n, desc, hdr, sha(s)))
for n, d, h, sh in [r for r in rows]: pass
cp(R / 'champions/champion.json', P / 'networks/champion.json', 'gen2-run/champions/champion.json', 'champion record (paths are local)')
# reference positions: s300 audit (SF 300k nodes/position; recheck 5M for critical)
S = R / 'blunder-audit/s300'; mv = [json.loads(l) for l in open(S / 'moves.jsonl', encoding='utf-8')]
random.seed(20261220); samp = random.sample(mv, 50000)
with open(P / 'reference-positions/audit-positions-50k.jsonl', 'w', encoding='utf-8') as f:
    for m in samp: f.write(json.dumps({'fen': m['fen'], 'side_to_move': m['stm'], 'cp_before_stm_perspective': m['cp_before'], 'wp_before': m['wp_before'], 'played_uci': m['played'], 'played_san': m['san'], 'sf_best_uci': m['best'], 'loss_cp_vs_best': m['loss_cp'], 'sf_nodes': 300000, 'sf': 'Stockfish 19 (diagnostic), 1 thread, Hash 64', 'mover_is_blackthink': m['bt'], 'phase': m['phase'], 'material_class': m['mat'], 'already_lost': m['already_lost'], 'already_won': m['already_won'], 'source_engine': m['engine'], 'source_round': m['round']}) + '\n')
add(P / 'reference-positions/audit-positions-50k.jsonl', 'gen2-run/blunder-audit/s300/moves.jsonl (random 50,000 of 66,366, seed 20261220)', 'diagnostic positions with SF references; NOT sealed holdouts; diagnostic only, never training data')
crit = []
for line in (S / 'analysis.md').read_text(encoding='utf-8').splitlines():
    if line.startswith('| ') and '`' in line:
        c = [x.strip() for x in line.strip().strip('|').split('|')]
        try: crit.append({'game': c[0], 'move': int(c[1]), 'stm': c[2], 'played': c[3], 'sf_best_recheck': c[4], 'loss_base_300k': int(c[5]), 'loss_recheck_5M': int(c[6]), 'wdl_before': c[7], 'wdl_after': c[8], 'fen': c[-1].strip('`')})
        except Exception: pass
with open(P / 'reference-positions/critical-moves-5M-recheck.jsonl', 'w', encoding='utf-8') as f:
    for c in crit: f.write(json.dumps(c) + '\n')
add(P / 'reference-positions/critical-moves-5M-recheck.jsonl', 'parsed from blunder-audit/s300/analysis.md (all rows incl. recheck below 100 cp; filter loss_recheck_5M>=100 for the 361 confirmed)', 'critical Blackthink moves with SF recheck')
for src, nm in ((S / 'analysis.md', 'audit-analysis-400-games.md'), (S / 'patterns.md', 'error-patterns.md'), (R / 'blunder-audit/cause/cause-analysis.md', 'cause-analysis-33-pilot.md')): cp(src, P / 'research' / nm, str(src.relative_to(W)), 'audit result')
# games
for src in [R / 'calib-gen13c0' / f'{e}.pgn' for e in ('stash-33', 'zangdar-2.30', 'drofa-4.1.0', 'cadie-2.1', 'blackmarlin-5.0', 'princhess-0.19.0')]: cp(src, P / 'games' / f'calib-gen13c0-{src.name}', str(src.relative_to(W)), 'Gen13 c0 vs reference, 10+0.1, 100 games each')
for a, b in (('sprt/confirm-h512-a13c0-vs-h512-a11w.pgn', 'gen13c0-vs-a11w-3p003-confirm.pgn'), ('sprt/h512-a13c0-vs-h512-a12c0.pgn', 'gen13c0-vs-a12c0-fixednode25k.pgn'), ('sprt/h512-a13c0-vs-h512-a12c0-stc.pgn', 'gen13c0-vs-a12c0-3p003.pgn'),
             ('n7/fixed-n7a-vs-a13c0.pgn', 'n7a-vs-gen13c0-fixednode25k.pgn'), ('queue-gen13-rtests/r0-gen13-vs-a8f.pgn', 'R0-gen13-package-vs-a8f.pgn')): cp(R / a, P / 'games' / b, 'gen2-run/' + a, 'test games')
for f in sorted((W / 'blackthink-publish/lichess/archive-gen13c0-20261220').glob('*')): cp(f, P / 'games/lichess' / f.name, 'lichess archive 2026-12-20 (Gen13 c0, Threads 2, Hash 256)', 'online games')
for e in ('stash-33', 'zangdar-2.30', 'princhess-0.19.0'):
    p = R / 'calib-night-b' / f'{e}.pgn'
    if p.exists(): cp(p, P / 'games' / f'calib-a11w-{e}.pgn', str(p.relative_to(W)), 'A11W vs reference (night calibration)')
# research docs
for rel in ('docs/V0.7/NNUE-SCALING-CAMPAIGN.md', 'docs/V0.7/STRENGTH-HYPOTHESES-2026-12-20.md', 'docs/research/GENERATION-LEDGER.md', 'docs/research/generation-ledger.json', 'docs/V0.5/calib-gen13c0-eval.md', 'docs/V0.5/error-patterns-s300.md',
            'docs/V0.5/CCRL-READINESS.md', 'docs/V0.5/N4-ARCH.md', 'docs/V0.5/CONTRACT.md', 'docs/V0.5/Q3-CONTRACT.md', 'docs/V0.5/N6-RESEARCH-ROADMAP-GEN10-20-2026-12-17.md', 'docs/V0.5/N6-SEARCH-V3.md', 'docs/V0.5/SEARCH-CORRECTNESS-AUDIT-2026-12-11.md', 'docs/V0.5/GEN13-DATA-PACKAGE-2026-12-19.md', 'docs/V0.5/LICENSES.md'):
    cp(NR / rel, P / 'research' / Path(rel).name, 'bt-nr/' + rel, 'research document')
for rel in ('tools/nnue_export.py', 'tools/nnue_features.py', 'tools/nnue_train.py', 'tools/sprt.py', 'tools/n7_error_patterns.py', 'tools/n7_cause_analysis.py'): cp(NR / rel, P / 'tools' / Path(rel).name, 'bt-nr/' + rel, 'tool (reference for format/training; not required to build)')
json.dump({'nets': [{'file': n, 'desc': d, 'header': h, 'sha256': s} for n, d, h, s in rows], 'missing': missing}, open(P / 'parity/_nets_header.json', 'w'), indent=1)
json.dump(man, open(P / 'MANIFEST.partial.json', 'w'), indent=1)
print('files', len(man), 'missing', missing); print(json.dumps([(r[0], r[2]['arch_id'], r[2]['feature_set'], r[2]['hidden'], r[2]['flags(bucket scheme, v2)']) for r in rows]))
