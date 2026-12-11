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

1. The frozen N4 network was subsequently located at the user-supplied path and hash-verified; the curated 50k/100k comparison is recorded below. A broad, replay-based quality audit remains unavailable because the sampled v5a export had no completed v5a game at capture time.
2. No per-game v5a completions exist yet in the sampled export. Replay analysis needs completed games with exact engine/network/time-control identity and contemporaneous PV/eval logs.
3. There is no safe live supervisor drain verified while games are active. Keep current live values until a game boundary; then remove duplicate 30 ms UCI reserve only after observing the effective client behavior.
4. The local direct build differs from the deployed image despite matching intended compiler family/options. Reproduce the original object/build procedure before claiming binary parity or using it for deployment.
5. External calibration PR #40 is still a draft at updated commit `7269c4ad8a815b0eba0d80fcacac0118b1090a42`. It is not started: active Lichess and datagen workloads mean resources are not free. No external engines were downloaded or run.

No evaluation/search parameter was changed based on unverified loss anecdotes. No paid resources, foreign labels, or foreign weights were used.

## Follow-up: exact N4 artifact and fixed-node-cap comparison

The supplied path was checked in place (the source/training directory was not modified). Its SHA-256 is `f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1`, exactly matching the frozen N4 hash cited above. This unblocks a paired Windows snapshot.

Reusable runner: `tools/n4_fixednodes_compare.py`. It ran serially, one thread, on one pinned logical CPU at `BelowNormal`, using the same local build (SHA `734708f...`) and fresh process per net. Both `EvalFile loaded` and NNUE eval output were required. N4b was the verified deployment network SHA listed above. The identical UCI `go nodes` caps were 50,000 and 100,000 across seven positions. The engine's standard `info` output gives node count at the last completed iteration; it does not expose final `SearchResult.nodes` through UCI. Therefore the counts below are labeled completed-iteration counts; they are not claims of exact total nodes consumed. The equal node caps, position, hash size (64 MB), and thread count were held constant.

| Position | Cap | N4 best / score (completed-iteration nodes) | N4b-B1 best / score (completed-iteration nodes) |
|---|---:|---|---|
| Start | 50k | e2e4 / +6 (25,469) | d2d4 / +7 (32,562) |
| Start | 100k | e2e4 / +10 (90,673) | d2d4 / +10 (50,511) |
| Kiwipete | 50k | e2a6 / -17 (23,059) | e2a6 / -25 (25,608) |
| Kiwipete | 100k | e2a6 / -47 (54,549) | e2a6 / -55 (61,306) |
| Fine #70 | 50k | a1b1 / +157 (42,969) | a1b2 / +221 (21,397) |
| Fine #70 | 100k | a1b1 / +170 (54,277) | a1b1 / +452 (66,372) |
| Mate-in-16 zugzwang | 50k | f2e1 / 0 (45,707) | f2e1 / 0 (43,667) |
| Mate-in-16 zugzwang | 100k | f2e1 / 0 (98,527) | f2e1 / 0 (87,070) |
| Null-move zugzwang | 50k | e1e5 / -592 (17,470) | e1e5 / -716 (39,927) |
| Null-move zugzwang | 100k | e1e3 / -640 (91,192) | e1e5 / -722 (71,341) |
| Tactical queen threat | 50k | f3h4 / +928 (26,537) | f3h4 / +917 (21,482) |
| Tactical queen threat | 100k | f3h4 / +923 (52,921) | f3h4 / +932 (92,246) |
| Rook mate-in-1 | 50k | d1d8 / mate 1 (270) | d1d8 / mate 1 (268) |
| Rook mate-in-1 | 100k | d1d8 / mate 1 (270) | d1d8 / mate 1 (268) |

The forced mate-in-16 first move agrees at both caps; both report score 0, so neither proves the mate at these budgets. The null-move zugzwang selects different moves at 100k; Fine #70 changes its N4b move between caps and shows a 282 cp score gap at 100k. These are concrete candidates for deeper tactical/tablebase review, not confirmed engine or NNUE bugs. The local binary differs from the deployed image, and these are only 7 curated positions; do not generalize them into a strength or deployment conclusion. Full PVs and run metadata are in ignored `build/w39-quality/fixednodes-n4-vs-n4b.json`; rerun command and hashes are reproducible from the script and report.

## Resource recheck after comparison

At 12:21 UTC, a two-second process CPU-time estimate was 32.1% over 16 logical processors. GPU samples were 77–78%, 103–107 W of 200 W, and 72–73 °C. `nvidia-smi` listed Windows UI/desktop processes and no CUDA compute application; no unknown process was stopped, and GPU power/fan controls were not changed. The high graphics utilization is not attributable to Blackthink or the completed CPU-only comparison from the available process evidence. Audible noise cannot be measured from these telemetry tools. The comparison ended before this GPU sample.
