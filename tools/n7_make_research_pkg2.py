#!/usr/bin/env python3
"""Part 2: README, NETWORKS.md, tests, MANIFEST, SHA256SUMS, ZIP to Desktop, integrity check. Waits for parity output (or START_FINAL)."""
import json, hashlib, zipfile, time, shutil, os, re
from pathlib import Path
W = Path(r'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work'); R = W / 'gen2-run'; P = R / 'pkg-chatgpt/Blackthink-ChatGPT-Research'
t0 = time.time()
while not (P / 'parity/mirror-asymmetry-cpp.json').exists() and not (P / 'parity/START_FINAL').exists() and time.time() - t0 < 5400: time.sleep(30)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
nets = json.load(open(P / 'parity/_nets_header.json')); part = json.load(open(P / 'MANIFEST.partial.json')) if (P / 'MANIFEST.partial.json').exists() else json.load(open(P / 'MANIFEST.json'))['files']
npos = sum(1 for _ in open(P / 'reference-positions/audit-positions-50k.jsonl')); ncrit = sum(1 for l in open(P / 'reference-positions/critical-moves-5M-recheck.jsonl') if json.loads(l)['loss_recheck_5M'] >= 100)
ngames = sum(f.read_text(encoding='utf-8', errors='ignore').count('[Event ') for f in (P / 'games').rglob('*.pgn'))
par = (P / 'parity/mirror-asymmetry-cpp.json'); parity_ok = par.exists()
net_info = {'gen13-c0.bnn': 'champion; teacher A12c0; recipe c0 (20 epochs, lr 2e-4 -> x0.1, QAT, batch 16384, seed 6, wdl-lambda 0, warm start from A12c0 best, pack-auto-13-train-p4); fixed-node H1 vs A12c0 +13.5 [+2.5,+24.5]; vs A11W 3+0.03: +34.2 [+12.5,+56.1] (418 games); R0 vs A8F +79.5 [+59.1,+100.6]; external quick calibration 10+0.1: 3332 (95 % 3310-3355, NOT a CCRL rating)',
            'n7a-mirror-seed1.bnn': 'N7-A: same data/recipe/init as Gen13 c0 but feature set 3 (BT-A3, horizontal king mirroring), seed 6, val_loss 0.002995 (c0 0.002970); fixed-node 25k vs Gen13 c0 (n7.exe both sides): +31.3 [+9.5,+53.3], 195 pairs, H1. ONE seed, node-limited only: NO time-control/NPS result yet. Seed 2 is being trained.',
            'a12-c0.bnn': 'Gen12 c0; teacher A11W; see GENERATION-LEDGER', 'a11w.bnn': 'release fallback; confirmed baseline; night calibration joint ML 3318.65 (~+-14.5), 2100 games 10+0.1, preliminary; see ledger',
            'a10w.bnn': 'Gen10 W candidate; see ledger', 'a8f.bnn': 'frozen fallback champion A8F; see ledger', 'h512-c4.bnn': 'H512 C4 pilot net; see ledger/N6 docs', 'h512-scratch-25m.bnn': 'H512 scratch net trained on the 25M pack; see ledger/N6 docs',
            'n51-c_r2.bnn': 'N5.1 (C_R2 calibrated), hidden 256, bucket scheme 1'}
L = ['# Networks (BTNN files, original format)\n', 'Engine pairing: all feature_set 2 nets (Gen13 c0, A12c0, A11W, A10W, A8F, C4, 25M, N5.1) run on the 0.6.0 release exe `197abac0aa24a06c533e0bd2cbaf4c6dd0a08f6129b496b570978d4555b1f197` (source commit 81a32c7, `source-stable/`) and also on the N7 build `n7.exe` (sha256 `bc3755f5011c4f99…`, built from branch `claude/n7-mirror`, `source-experimental/`). The feature_set 3 net (N7-A) loads ONLY with the mirror-capable build (`source-experimental/`); the 0.6.0 exe rejects it.\n',
     '| file | arch_id | feature_set | hidden | output buckets | bucket scheme | size | sha256 | notes |', '|---|---|---|---|---|---|---|---|---|']
for n in nets['nets']:
    h = n['header']; L.append(f"| {n['file']} | {h['arch_id']} | {h['feature_set']} | {h['hidden']} | {h['output_buckets']} | {h['flags(bucket scheme, v2)']} | {h['payload_bytes']+64} B payload+hdr | `{n['sha256']}` | {net_info.get(n['file'], '')} |")
L += ['', '## Architecture facts (from source, see `source-*/src/nnue.cpp`, `nnue.hpp`, `docs/V0.5/N4-ARCH.md`, `Q3-CONTRACT.md`)',
      '- Input -> (features x H) accumulators for both perspectives -> SCReLU (clamp to [0,QA], square) -> concat(stm, nstm) -> one output weight vector per OUTPUT BUCKET (8 buckets) -> scale. Quantisation: int16 weights/accumulators, QAT-trained, overflow bound verified at load.',
      '- Feature index (training/engine): `king_bucket*768 + rel*384 + piece_type*64 + oriented_square`, `rel` = own/opponent relative to the perspective; padding row = zero.',
      '- Output bucket scheme 1 (all nets here): non-pawn material of both sides (N,B = 3, R = 5, Q = 9; pawns ignored) divided by 8, clamped to 0..7. Scheme 0 (piece count) exists only in the BT-A1 format.',
      '- **feature_set 2 (BT-A2, all production nets incl. Gen13 c0): 8 king buckets = 4 rank pairs x 2 board halves (king on files a-d / e-h). NO mirroring: the board is never flipped, left and right half are separate buckets with independent weights.** => horizontal-mirror asymmetries in endgame evaluations (e.g. in the KXK probes) are EXPECTED for these nets by construction; they are not evidence of an engine bug.',
      '- **feature_set 3 (BT-A3 = N7-A): horizontal king mirroring.** For each perspective: if the perspective\'s king is on files e-h the whole board is mirrored (`square ^ 7`, `KingState.mirror`), then bucket = rank_pair*2 + file_pair(a-b | c-d) of the mirrored king (`king_state(perspective, ksq, mirrored)` in `source-experimental/src/nnue.cpp`). Same file size as A2; weights of left/right halves are shared through the mirror. Warm start from an A2 net: `mirror_init_from_a2` in `tools/nnue_train.py` (averages the two A2 half-buckets).',
      '- File header (little endian): magic, version, arch_id@8, feature_set@12, hidden@20, output_buckets@24, flags(bucket scheme)@44, payload_bytes@48 (see `_nets_header.json` in parity/).',
      '- The C++ engine prints only the FINAL integer eval (UCI `eval`: side-to-move cp, plus the classical eval); raw NNUE outputs, feature indices and bucket numbers are not printed by any current command.']
(P / 'networks/NETWORKS.md').write_text('\n'.join(L), encoding='utf-8')
engine_opts = 'Champion UCI settings (Gen13 c0 tests): Threads 1, Hash 64 (calibration)/128-256 (others), EvalFile = blackthink.bnn (the package exe auto-loads the sibling blackthink.bnn), all search options at defaults (Singular=1 is the package default). Full option list: run `uci`.'
(P / 'README.md').write_text(f"""# Blackthink research package for ChatGPT (2026-12-20)

Copy of existing material only. No new Stockfish analyses; sealed holdouts (504/515/sealed 600/512-study) are NOT included; no credentials, no git dirs, no build artefacts.
**Targets (3400/3500/3600 Elo) are goals, not projections. Measured vs planned is stated per item.**

## Layout
- `source-stable/` : Blackthink 0.6.0 source at commit **81a32c7** (exe sha256 `197abac0aa24a06c533e0bd2cbaf4c6dd0a08f6129b496b570978d4555b1f197`), matches Gen13 c0 (`networks/gen13-c0.bnn`, sha `134fc41c…`).
- `source-experimental/` : branch `claude/n7-mirror` (head 955ff5a2; 0.6.0 + BT-A3 horizontal-mirror loader + `tests/test_nnue_mirror.cpp`). Codex's 0.7.0 search branches (`codex/n7-*`) and ChatGPT's `codex/see-promotion-guard-20261220` are NOT included here (not touched); the SEE-promotion fix is treated as a research candidate and is not integrated.
- `networks/` : 9 BTNN nets + `NETWORKS.md` (architecture, mirroring, bucket schemes, engine pairing, results, sha256).
- `reference-positions/` : `audit-positions-50k.jsonl` ({npos} positions from our own 400 audit games with Stockfish 19 refs at 300k nodes, 1 thread, perspective = side to move; depth not stored) and `critical-moves-5M-recheck.jsonl` ({ncrit} confirmed critical moves with 5M-node recheck). Both DIAGNOSTIC ONLY - never training data. Missing: per-position search depth, tactical/quiet labels (derive from fields), independent non-game positions.
- `parity/` : `cpp-eval-reference.jsonl` (final C++ evals of Gen13 c0 and N7-A seed 1 for 300 audit positions + KXK pairs with their horizontal mirrors), `mirror-asymmetry-cpp.json` (summary measured by the ORIGINAL C++ engine), `_nets_header.json`. {'Parity data present.' if parity_ok else 'PARITY FILES MISSING (run did not finish).'}
- `games/` : {ngames} games (PGN): Gen13 c0 vs 6 references (10+0.1), vs A11W (3+0.03 confirm), vs A12c0 (fixed-node and 3+0.03), N7-A vs Gen13 c0 (25k nodes), R0 vs A8F, A11W calibration samples, 4+ Lichess games. NOT a curated set of losses: complete test runs. No per-move engine annotations stored in the PGNs.
- `research/` : GENERATION-LEDGER, NNUE-SCALING-CAMPAIGN, STRENGTH-HYPOTHESES, calibration evaluation, audit analysis (400 games), error patterns, cause analysis, N4-ARCH/CONTRACT/Q3 contracts, roadmap, search audit, licences, CCRL readiness. SEARCH-SCALING-CAMPAIGN: not present on this machine (listed as missing).
- `tools/` : training/export/feature reference code (Python) and SPRT driver. `tests/`: C++/Python regression tests are in `source-*/tests`.

## Build (Linux, no downloads)
```
cmake -S source-stable -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS="-O3 -DNDEBUG -pthread"   # GCC >= 11 or Clang >= 14, C++20
cmake --build build -j2 --target blackthink
```
CMake asks for a Python3 interpreter (tests only). The champion release was built with clang 23.1.7: `-std=c++20 -O3 -DNDEBUG -static -pthread`, generic x86-64 (no `-march`, no LTO/PGO). NNUE has runtime AVX2 dispatch plus scalar fallback (`src/nnue.cpp`). {engine_opts}

## Known state (measured unless marked)
- Gen13 c0 external quick calibration (600 games, 10+0.1, 6 CCRL-Blitz-scale references): 3332 (95 % CI 3310-3355) - quick-test performance, not a CCRL rating. Paired vs A11W (same opening indices, 300 pairs): +29 +-31 Elo (approximate).
- R0 PASS (+79.5 Elo [+59.1,+100.6]); R3 pending at packaging time.
- 400-game audit: 361 confirmed critical moves; weak pattern signal for passed pawns and queens-on middlegames; no king-safety or sacrifice excess (see `research/error-patterns.md`; crude FEN features, multiple comparisons).

## ChatGPT's mirror hypothesis (4,800 KXK endgames, medians 56-74 cp, 28.6 % >= 100 cp)
Treated as hypothesis. **Important for the interpretation:** Gen13 c0 is feature_set 2 (no mirroring, separate left/right king buckets), so horizontal asymmetry is expected by construction; the question is its size and whether N7-A (feature_set 3) removes it. `parity/mirror-asymmetry-cpp.json` gives the same measurement from the original C++ engines on 52 constructed positions per piece type (13 pairs; small sample, no castling rights).
""", encoding='utf-8')
shutil.copy2(W / 'bt-nr/tools/n7_parity_ref.py', P / 'tools/n7_parity_ref.py')
(P / 'tests/README.md').write_text('C++ and Python regression tests live in `source-stable/tests` and `source-experimental/tests` (CTest, `enable_testing` in CMakeLists.txt). Parity reference generator: `tools/n7_parity_ref.py` (needs the original exes; produced `parity/`).\n')
# manifest
man = [m for m in part]
for f in sorted(P.rglob('*')):
    if f.is_file() and f.name not in ('MANIFEST.json', 'SHA256SUMS.txt', 'MANIFEST.partial.json') and not any(m['file'] == str(f.relative_to(P)).replace('\\', '/') for m in man):
        man.append({'file': str(f.relative_to(P)).replace('\\', '/'), 'sha256': sha(f), 'bytes': f.stat().st_size, 'origin': 'generated for this package', 'version': '', 'purpose': 'documentation / parity data'})
(P / 'MANIFEST.partial.json').unlink(missing_ok=True)
missing = nets.get('missing', []) + ['SEARCH-SCALING-CAMPAIGN (not present)', 'N7-A seed 2 net (training queued/running)', 'raw NNUE output / feature indices from C++ (engine does not print them)', 'search depth per audit position']
json.dump({'package': 'Blackthink-ChatGPT-Research', 'created': time.strftime('%F %T'), 'missing': missing, 'files': man}, open(P / 'MANIFEST.json', 'w'), indent=1)
with open(P / 'SHA256SUMS.txt', 'w') as f:
    for x in sorted(P.rglob('*')):
        if x.is_file() and x.name != 'SHA256SUMS.txt': f.write(f"{sha(x)}  {str(x.relative_to(P.parent)).replace(chr(92), '/')}\n")
# secret scan (names/patterns only)
bad = [str(x) for x in P.rglob('*') if x.is_file() and (x.suffix in ('.env', '.pem') or x.name in ('config.yml', '.env', 'id_rsa') or '.git' in x.parts)]
for x in P.rglob('*'):
    if x.is_file() and x.suffix in ('.md', '.json', '.jsonl', '.pgn', '.py', '.txt', '.cpp', '.hpp', '.cmake', '') and x.stat().st_size < 5_000_000:
        t = x.read_text(encoding='utf-8', errors='ignore')
        if re.search(r'\blip_[A-Za-z0-9]{8,}|\bghp_[A-Za-z0-9]{20,}|\bsk-[A-Za-z0-9]{20,}|Protonfleisch|password\s*[:=]', t): bad.append('PATTERN ' + str(x))
print('secret/forbidden findings:', bad)
if bad: raise SystemExit('stop: findings, not zipping')
desk = Path(os.path.expandvars(r'C:\Users\astad\OneDrive\Desktop')); out = desk / 'Blackthink-ChatGPT-Research.zip'
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for x in sorted(P.rglob('*')):
        if x.is_file(): z.write(x, str(x.relative_to(P.parent)))
with zipfile.ZipFile(out) as z: bad2 = z.testzip(); names = z.namelist()
print('zip', out, out.stat().st_size, 'testzip', bad2, 'files', len(names), 'sha256', sha(out))
print('positions', npos, 'critical', ncrit, 'games', ngames, 'nets', [n['file'] for n in nets['nets']])
