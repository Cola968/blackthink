# Blackthink Lichess root cause review — 2026-12-11

## Scope and safety

Review was performed against the running Lichess deployment and a read-only snapshot of up to 100 PGNs. The bot, active games, N5 training, and Claude worktrees were left running and unchanged. No second bot, game-strength test, or training job was started. The isolated Codex feature worktree is based on `research/n5-training-quality-probe`; `main` was not changed.

## Running engine and network

The live worker process inventory showed three `blackthink.exe` processes, all at the configured deployment path `lichess/engines/n4b-v5/blackthink.exe`. The active bot configuration resolves to that engine directory and `N4b-B1.bnn`, with Hash 128, engine `Move Overhead=100`, Lichess-bot `move_overhead=2000`, local Syzygy up to four pieces, and challenge concurrency four with one slot reserved for humans.

| Artifact | SHA-256 | Verification |
|---|---|---|
| `blackthink.exe` | `2916de5631ae0afcc22820a833991623956d153afb06a48a54f14ea987cada25` | Matches deployment manifest |
| `N4b-B1.bnn` | `0f7ad3eade462c1653f29bdbb3442bb36fdb9da8e8f82446bbc65d668702de2f` | Matches deployment manifest |

The supervisor log at `2026-12-11 07:44:59` reports `EvalFile loaded: hidden 256`, followed by successful engine configuration and bot startup. The configured path and hashes identify the N4b-B1 deployment, and there is no evidence of a classical-evaluation fallback. The supervisor log does not provide a fresh per-child load confirmation for each of the three currently running workers, so in-memory NNUE loading for every current PID cannot be independently proven from available logs. The exact source commit named by the manifest (`3810cd85f448fbc923d2931fe1f854218b0bdf6e`) was not available locally, so this binary cannot be rebuilt byte-for-byte from the checked-out source here.

## Completed-game sample

The analysis selected 100 recent PGN files: 96 complete games, four unfinished files, zero parse errors, covering 2026-12-09 through 2026-12-11. Snapshot digest: `8f99233124b956e7f40d15cf305c5dc07d7b6052555599e11c256c661f5c37a4`.

| Blackthink outcome | Count |
|---|---:|
| Wins | 41 |
| Losses | 47 |
| Draws | 8 |

Termination tags report 47 losses by checkmate, 34 wins by checkmate, four wins when the opponent flagged, one draw by insufficient material, and ten results tagged `Normal` (seven draws, three wins). There is no Blackthink loss tagged as a time forfeit and no explicit engine crash in this sample. `Normal` is too vague to distinguish resignation from disconnect or administrative completion. Checkmate losses establish the terminal outcome but do not show whether an earlier winning position was thrown away.

The games span ten time controls, from 30+1 to 1800+0. Across 5,641 Blackthink clock observations, remaining time had median 122 seconds and p95 822 seconds; consumed time per move had median four seconds, p95 25 seconds, maximum 122 seconds. These mixed controls and clock annotations do not isolate engine time from wrapper, network, or server delay.

Only four games contained evaluation annotations (66 positions); their source and perspective are unverified. No annotated adverse swing of 300 cp or more was detected. This is not sufficient coverage to conclude that tactical blunders or evaluation errors are absent. PGNs do not provide the search PV and position-by-position engine evaluation needed to diagnose missed wins or score errors reliably.

## Engine logs and network delay

From N4b startup through `2026-12-11 10:47:17`, logs contained 2,092 search starts and 2,128 depth/NPS/node updates. Reported depth: median 17, p95 25, max 31. Reported NPS: median 2.0M, p95 2.7M, max 3.6M. These are aggregate engine log values; concurrent log records cannot reliably be assigned to a specific game. Current-session logs had no network or engine error events. Older Dec 8–10 logs contain rate-limit and timeout events, predating this N4b startup; an old `process_exited` message was a Python logging stack, not evidence of an engine crash.

No per-request RTT or clean per-game engine-time series was available. Therefore the measured clock consumption cannot be used to tune overhead. The 2,000 ms bot overhead remains unchanged; changing it without a matched comparison could worsen flagging risk.

## Rules, tablebases, and candidate changes

The active Syzygy directory exists and contains WDL/DTZ files for three- and four-piece endings. The current source test suite includes coverage for repetition, 50-move handling, stalemate, mate distance, zugzwang, SEE, and perft/rules paths. No current defect was demonstrated in this review, and the full C++ suite was not run while live games and training were using the machine.

The `research/n5-training-quality-probe` notes identify an N4 mate-in-16 position and a screenshot-derived pawn-grab example; the latter is not a verified Lichess PGN and is not treated as a training label. The actual N4 reference executable/network (recorded network hash beginning `f2a1...`) was not found on the machine, preventing an identical-condition N4/N4b comparison. N4b and N4 therefore remain un-compared for concrete problem positions.

The existing LazyLegal candidate branch has depth-two legal-set equality on ten positions including castling, en passant, pins, stalemate, and check, with an N4 microbenchmark increase from 493k to 776k NPS that is described as noisy; its SPRT is pending. It has not been qualified on V5 with N4b-B1. The existing Lazy SMP candidate exposes `Threads` (default one), with TSan reported clean but playing strength unmeasured. Neither candidate has been enabled in the live bot.

## Calibration and next evidence needed

No official Elo calibration was started because the active N5 GPU training and live Lichess service make machine performance variable, violating the requested constant and reproducible conditions. A defensible external calibration still needs a pinned N4/N4b binary+network pair, fixed CPU and GPU settings, a frozen book/opening set, fixed hash/time control/thread count, a sufficiently strong licensed reference engine, and recorded W/D/L plus uncertainty. The local calibration scripts can be prepared, but no Elo claim follows from this PGN sample.

The diagnosis utility is `tools/lichess_diagnosis.py`; its four-case unit suite passed with the bot's existing Python environment (`4 tests, 0.087s`). It deliberately treats adverse annotated evaluation swings as triage signals only and does not infer a cause from PGN clocks.

## Resource mode at recheck

The host power plan had reverted to 100% AC processor maximum at a later check. It was reapplied with administrator permission and verified at 75% AC / 100% DC. The GPU measured 1%, 5.68 W and 49.29 °C at that check, with its original 200 W power limit. Earlier CPU samples after the first throttle operation were 59–66%; no post-reapply CPU sample or sound-level measurement was available. Acoustic reduction therefore remains unverified. No fan or thermal settings were changed.
