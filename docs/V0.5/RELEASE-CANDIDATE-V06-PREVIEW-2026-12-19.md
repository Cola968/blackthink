# Release candidate v0.6 preview (A10W net + Singular on) - 2026-12-19

Status: LOCAL PREPARATION ONLY. Nothing was published, tagged, merged, submitted or sent to Lichess/CCRL. No absolute Elo is claimed anywhere.
Package: `work/release-candidate-v06/package/` (outside the repo; files below).

## 1. Measured facts
- Source: branch `claude/n6-v06-rc`, commit `b0711943f88eb18cf196bc84f3a7a0a0cfe9676e` (parent `4d00a04` = RC1 + default-off search options). Only change: Singular default 0 -> 1 in `src/uci.cpp` (option table) and `src/search.hpp` (`SearchParams::singular`).
- Net: `h512-a10w.bnn` copied from `gen2-run/champions/`, sha256 `7bba17ce3bacee802fc81a84745efeb7240405ad581ce93fbb2245603938dcc3` (verified after copy). Loaded automatically from the exe folder (existing logic in `src/uci.cpp`); autoload equals explicit `EvalFile` on 8 positions (0 differences).
- Binary `blackthink.exe` sha256 `881f101b81c06fcb6fd30da595a5ea88307e64d10388474951edd578289c0447`.
- Compiler: clang 23.1.7 (llvm-mingw 20261202 ucrt x86_64), target x86_64-w64-windows-gnu.
- Earlier measurement (not for this exact binary): Singular=1 on this net, +36 Elo [+15.5, +56.8] at 10+0.1, 150 pairs (relative to Singular=0, same net).
- Night calibration 2026-12-18/19 (net A10W + Singular=1 set via UCI, build with identical default-off code, 2500 games): Blackthink between Stash 33 and Stash 37 locally. Local gauntlet only, NOT an official rating.

## 2. Reproduction
```
git checkout claude/n6-v06-rc   # commit b071194...
clang++ -std=c++20 -O3 -DNDEBUG -static -pthread -Isrc src/eval.cpp src/evaluator.cpp src/main.cpp src/movegen.cpp src/nnue.cpp src/position.cpp src/search.cpp src/see.cpp src/sha256.cpp src/tt.cpp src/uci.cpp -Wl,--stack,67108864 -Wl,--no-insert-timestamp -o blackthink.exe
```
- Bit-reproducibility: built twice, identical SHA-256 (`881f101b...`) WITH `-Wl,--no-insert-timestamp`. Without it two builds differed in exactly 2 bytes (PE header timestamp, debug-directory timestamp), i.e. hashes differ only by build time.
- Build differs from RC1's recipe (RC1: `-march=znver3 -mavx2 -flto` + PGO, 32 MiB stack). This preview has no -march/LTO/PGO, so it is generic x86-64 and probably slower in NPS than RC1; NPS was not measured here (machine busy).
- `--stack,67108864` works around the known bench stack overflow; the source fix in `docs/V0.5/patches/` of `claude/n6-qa-perf` was only referenced, not applied.
- Package files: blackthink.exe, blackthink.bnn, BUILD.txt, CHANGES.txt, LICENSE-NOTICE.txt, README.txt, SHA256SUMS.txt, package-manifest.json, uci-handshake.txt (`sha256sum -c SHA256SUMS.txt` passes). Default UCI options: see `uci-handshake.txt` (Hash 16, Threads 1, Move Overhead 30, Singular default 1; all other options unchanged vs RC1).

## 3. Test results (harness `tools/n6_qa.py` from `claude/n6-qa-perf`, read-only use, 1 thread, A = RC1 exe, B = this exe, same net via EvalFile)
- `--only perft,proto,options`: OVERALL PASS (58 options / 122 option-value runs x 5 FENs at depth 6 legal, no crash/hang; perft startpos d5, kiwipete d4, pos3 d5, pos4 d4, pos5 d4 correct; UCI protocol sanity ok).
- `--only equality` (RC1 vs this exe at defaults, depth 8, 23 FENs, bestmove/score/nodes): FAIL as expected, 5 of 23 positions differ (all nodes/score level; 0 bestmove differences). This is the expected effect of Singular on.
- Same 23 FENs with `setoption name Singular value 0` on the new exe: 0 of 23 differ from RC1 (bestmove/score/nodes identical). So the only behavioural change is Singular.
- Raw outputs and scripts: `work/release-candidate-v06/qa/` (qa-*.txt, eq_count.py/.json, autoload_check.py/.txt). Note: the autoload script's "classical-SAME" lines are invalid (the harness skips empty EvalFile); only the autoload-equals-explicit result is meaningful.

## 4. Still MISSING before any publication (open items, not facts)
- 504/515 blunder gate never run for this exact build.
- Mate / draw / bullet regression not run for this build.
- External calibration of this exact binary (calibration above used a different build with identical default-off code and Singular set via UCI); results are local only.
- NPS/time-to-depth comparison vs RC1 for this build recipe; multi-thread behaviour not tested.
- Lichess owner approval; CCRL owner approval.
- Licence review: project licence undecided; third-party/runtime (llvm-mingw static libs) and net provenance UNVERIFIED (see `LICENSE-NOTICE.txt`).
- Owner decision on whether to use RC1's PGO/znver3 recipe (would change the binary and require re-verification).
