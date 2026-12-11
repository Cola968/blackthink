# W39 Windows execution record — 2026-12-11

Branch `codex/n4-v5-deep-quality-windows`, based on `ec6316c65bc8d2b25eab9dceaf7e1378418cce68` (`research/n4-v5-deep-quality-audit`). This record is a local Windows qualification snapshot, not an Elo claim. No source was changed in `main` or in the active bot/configuration.

## Resource and live-service state

- AC and DC `PROCTHROTTLEMAX` read back as `0x00000064` (100%). CPU maximum performance remains 100%; no fan or thermal settings were changed.
- Three observed Blackthink engine processes point to the deployed `lichess/engines/n4b-v5a/blackthink.exe`; their priority is `Normal`. Background datagen workers were already `BelowNormal`; they were left running and not modified or terminated. The N5 training chain reported `train rc=0` and `export rc=0`; it was not restarted.
- Latest GPU sample during this audit: 1% utilization, 5.36 W of 200 W, 46.87 °C, 1555 MiB. No GPU work or power limit was changed.
- The active file is `work/lichess-bot/config.yml`: engine `Move Overhead: 30`, `ponder: false`, top-level `move_overhead: 350`, concurrency 4, one reserved human slot. The separate `lichess/config.n4b.yml` template is stale and was not used. Total configured reserve is therefore 380 ms. The bot supervisor's stop path closes the child process tree; with games live there is no verified graceful-drain operation. I left the live config untouched. Removing the 30 ms UCI reserve remains a pending safe game-boundary change.
- A sequential public status endpoint probe (20 requests, 2 s spacing) returned HTTP 200 throughout: median RTT 39 ms, p95 93.7 ms, max 114.4 ms. This is not authenticated move-submission latency. No request was made to modify the service.

## Identity and NNUE

Live deployment binary SHA-256: `3140311fe04f69dc06d307ea93eaf0735984a55d3817d84a36e63a15a3c6bf73`.

Live N4b-B1 network SHA-256: `0f7ad3eade462c1653f29bdbb3442bb36fdb9da8e8f82446bbc65d668702de2f` (BT-A2 H256).

The deployment manifest identifies source `ec6316c...`, Clang 23.1.7, `-O3 -march=znver3 -flto -static`, and UCRT/KERNEL32 imports. Existing supervisor logs confirm `EvalFile loaded: hidden 256`; the exact deployed binary passed `tools/n4_live_preflight.py`, emitted `info string eval 18 (side to move, NNUE)`, completed a depth-3 search, and returned legal `e2e4`. This excludes a silent classical-only fallback in that preflight.

## Windows build and checks

No CMake or Ninja executable is installed. A direct static Clang 23.1.7 build was made under ignored `build/w39-quality` with C++20, Zen 3/AVX2, LTO and static linking. Release SHA-256: `734708F82598080C745540FC5A2ABDD9F7C09856272CA94E0FCF8B7505FA3306`; non-`NDEBUG` SHA-256: `FB92039323D167250526B36D02B3212F7F098250A2A5CB441C04E8BED6E43B6A`. Both are 1,641,472 bytes and import only Windows UCRT shims and KERNEL32. They do not match the deployed raw hash or section contents, so this is not a reproducible binary match; build parity remains unresolved. The build emitted existing unused-constant warnings in movegen.

Completed successfully on the Windows build:

- `test_perft`, including start position depth 5 = 4,865,609 and Kiwipete depth 4 = 4,085,603.
- `test_search`: tactics, mate-in-16, zugzwang, repetition, 50-move, stalemate, mate distance, time limits and legal fallback cases.
- `test_uci`: UCI handshake, timed searches, stop/infinite, legal bestmove and 10/10 immediate ponderhit cases.
- `test_nnue` and `test_nnue_kb`: scalar/AVX2 parity, incremental-vs-refresh, random playouts, load/corruption handling and search parity.
- Python unit suites `tests.test_n4_live_preflight` (7) and `tests.test_n4_lichess_audit` (9).
- The exact deployed binary/net passed `n4_live_preflight.py`. A single-repeat clock smoke comparison against the local non-`NDEBUG` build passed exact depth-8 bestmove/score/PV/nodes parity on three positions. This smoke run does not support a speed or strength conclusion.

Full PGO qualification, LazyLegal-on-V5 qualification, SMP scaling, and statistical performance/strength tests were not run while Lichess engines and a separate CPU-heavy datagen job were active. The Lichess processes were prioritized to `Normal`; the datagen job remained `BelowNormal` and untouched.

## Lichess evidence

- Existing PGN diagnostic selected 100 records (96 complete, 4 unfinished; parse errors 0), mixed controls and versions. Outcome counts: 42 wins, 46 losses, 8 draws. Terminations included 46 checkmate losses, 36 checkmate wins, 3 opponent time-forfeit wins, 1 insufficient-material draw and 10 normal/unspecified endings. This sample predates the v5a startup and cannot be attributed to v5a.
- The PGN clocks provide remaining-time observations, not engine-only think time. Only four games had evaluation annotations (66 positions); their POV/source was unverified, so they do not establish tactical or evaluation errors.
- From v5a startup through the inspected log window, 72 search starts and 70 depth/node/NPS updates were found. Reported depth median 18, p95/max 20; NPS median 2.1M, p95 2.5M, max 2.6M. Concurrent records lack per-game IDs, and this is not a per-game latency measurement.
- Public NDJSON export contained 100 recent records. The old v5 window had 43 rated finished games (W19/D3/L21), with no flag/timeout losses; the v5a window had no completed rated game in that export at capture time. This does not classify the full active history.

These observations support no claim about the root cause of individual losses, missed wins, or rating. No game was stopped, and no second bot instance was started.

## Remaining blockers and next safe steps

1. The frozen N4 network with expected SHA-256 `f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1` is absent from the inspected local production/network directories. N4-vs-N4b fixed-node comparisons at 50k/100k and the separate mate-in-16 comparison cannot be run until that exact artifact is available.
2. No per-game v5a completions exist yet in the sampled export. Replay analysis needs completed games with exact engine/network/time-control identity and contemporaneous PV/eval logs.
3. There is no safe live supervisor drain verified while games are active. Keep current live values until a game boundary; then remove duplicate 30 ms UCI reserve only after observing the effective client behavior.
4. The local direct build differs from the deployed image despite matching intended compiler family/options. Reproduce the original object/build procedure before claiming binary parity or using it for deployment.
5. External calibration PR #40 is still a draft at updated commit `7269c4ad8a815b0eba0d80fcacac0118b1090a42`. It is not started: active Lichess and datagen workloads mean resources are not free. No external engines were downloaded or run.

No evaluation/search parameter was changed based on unverified loss anecdotes. No paid resources, foreign labels, or foreign weights were used.
