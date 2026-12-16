# N6 time-management and SPSA readiness

Status: preparation only. No engine build or match was started while Claude's exclusive external-calibration stage is active.

## Live baseline and resource ownership

- Live orchestrator state: `work\gen2-run\auto\state.json`.
- At 2026-12-16 20:52 MEZ, `cpu_window.json` named Claude as owner for `external-stash-30`, with `next_owner=claude`, `paused=false`, and an active child PID recorded by the orchestrator. I did not signal, pause, or stop it.
- Champion promoted at 20:37 MEZ: H512-A5, SHA-256 `9d1bf0e58a224f9d66883c68adb0df523a7f3b4c6f2f39495f49e2d3488d5b67`.
- A5 versus C4: fixed-node H1 at pair 334, +29.7 Elo [9.0, 50.6], LLR +3.00; STC 3+0.03 H1 at pair 300, +30.2 [9.1, 51.5], LLR +2.95; 0 forfeits. These are campaign results, not an independent Codex confirmation.
- The live state at 20:52 MEZ was A5 external calibration versus Stash 30. The current stage is owned by Claude; Codex does not duplicate it.

The current local coordination surface is `gen2-run\auto\cpu_window.json` plus the orchestrator's `PAUSE` / `CODEX_WINDOW` protocol documented in `docs/V0.5/N6-H512-SEARCH-COORDINATION-2026-12-14.md` on `claude/n51-night`. The policy says Claude owns scheduling. A PAUSE request does not release the active child; do not start a match until state and process evidence show that child has exited and Claude has handed off the slot.

## Concrete time-management finding

In RC1 `src/search.cpp`, the regular clock-search stop is:

```cpp
if (timed && !pondering && limits.movetime < 0 && double(ms) >= double(soft_ms_) / 2.0 * tm_scale) break;
```

`soft_ms_` is first set to `min(time / moves_to_go + 0.75 * increment, hard_ms_)` (30 moves by default, capped at 40). Thus the default stop target is half that soft allocation when `NodeTM` and `TM07` are off. `NodeTM` multiplies this half-budget by best-root-node-share and move-stability factors; `TM07` may extend that scaled target. The hard limit is separate and remains authoritative.

Reference-source comparison (read-only):

- Fable 5.2 computes an optimum soft time from clock, increment, moves-to-go and overhead, then compares elapsed time against `softTime * nodeScale * stabScale * fallScale`; its code has no fixed `/2` factor. Source: [Fable search.cpp](https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/main/source/src/search.cpp#L110-L123) and [root stopping logic](https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/main/source/src/search.cpp#L768-L780).
- Opus 5.5 computes a usable-clock soft limit with increment and repeated communication-overhead reservation, then separately caps hard time. Source: [Opus search.cpp](https://github.com/stevemaughan/opus-5.5-chess-24hrs/blob/main/source/src/search.cpp#L790-L820).
- Sonnet 5.5 uses a tunable stop fraction (default 70%) multiplied by stability / score-drop scaling. Source: [Sonnet search.h](https://github.com/stevemaughan/sonnet-5.5-chess-24hrs/blob/main/source/src/search.h#L780-L837).

These are architectural differences, not evidence that copying a reference value will improve Blackthink. The hypothesis to test is only that Blackthink's half-soft stop may underuse the intended per-move allocation and lose depth/quality in practical time controls.

## Isolated candidate prepared on `codex/n6-time-soft-budget-20261216`

The proposed UCI parameter is `SoftTimePct`, default 50, bounds 25–125. The stop check becomes `elapsed >= soft_ms * SoftTimePct / 100 * tm_scale`. At the default 50, behavior remains equivalent to the current `/2`; `go movetime` stays unchanged because the existing check excludes `limits.movetime >= 0`; hard-limit, stop, ponder and mate handling remain unchanged. No candidate is promoted by the option being exposed.

After the CPU handoff:

1. Build once from frozen RC1 source plus this patch, and verify UCI advertises `SoftTimePct` with default 50. Confirm default-vs-50 fixed-node bench/search parity and regular-clock hard-limit behavior.
2. With A5 and the same binary on both sides, screen `SoftTimePct=75` and `100` separately against 50 at 3+0.03, 1 thread, 128 MB hash, Move Overhead 0, Ponder false, book/Syzygy disabled, `claim_draw=false`; maximum 3 concurrent pairs. Stop a candidate on a valid pre-registered SPRT boundary; otherwise report INCONCLUSIVE. Preserve PGNs and per-move clock data.
3. Only a positive screen proceeds to a fresh-opening 10+0.1 confirmation. Track time losses, actual move time, completed depth, score/PV stability, and effective NPS. A higher move time or depth is not sufficient without game evidence.
4. Evaluate `NodeTM=1` separately against NodeTM=0, then `TM07=1` only if a new A5-specific signal justifies it. Do not bundle them with SoftTimePct.

## Eight-parameter search SPSA prepared

The pilot vector is exactly `RFPMargin`, `RFPDepth`, `NMPBase`, `NMPDiv`, `NMPMinDepth`, `LMRBase`, `LMRDiv`, and `AspDelta`, initialized at current UCI defaults. Proposed bounds are in `tools/n6_search_spsa.py`; keep all other search switches explicitly pinned. Pilot screening remains fixed-node (10k, 1 thread, 128 MB) with paired colors and restart-safe manifests; it cannot judge time management. Any frozen finalist requires a separate timed SPRT and an independent opening set. Do not run this alongside the external calibration.

## State and limits

- The local shared `RESOURCE-POLICY.md` is read-only for this session; it calls for BelowNormal jobs and no concurrent CPU work. No active run, lock, or file was modified.
- The available shared protocol documents how Claude can read a `PAUSE` / `CODEX_WINDOW` reservation. No read acknowledgement of a Codex request has yet been obtained; GitHub issue comments alone do not prove that Claude saw it.
- No C++ build, test match, SPSA iteration, or engine search was started in this sprint. The later host-side Python unit-test run is recorded below.

The existing search queue also had a silent-invalid-option risk: its `Cont4` candidate sends `ContHist4=1`, while the frozen RC1 UCI tunable list has no `ContHist4` declaration (only `ContHist`). The engine ignores unknown `setoption` names, which could make a nominal Cont4 run a mislabeled no-op. The queue now probes UCI and validates every pinned/candidate option and value before any real match; tests cover missing ContHist4 and out-of-range values. The queue preflight is skipped for `--dry-run` to avoid starting an engine in a preparation-only check. The candidate itself has not been run.

The SPSA runner's UCI preflight checks uciok, all pinned and tuned options, each tuned option's declared default, and that SPSA bounds fit the binary's actual range. It runs only for a real campaign, not --dry-run. The exact RC1 baseline does not declare ContHist4, so the script deliberately does not send that option.

### Host-side unit-test verification — 2026-12-16 21:09 MEZ

- Both documented Python 3.12.16 interpreters were readable and executable with `--version`; the tests ran with `work/python/cpython-3.12.16-windows-x86_64-none/python.exe`.
- On an isolated snapshot of this branch's two tools and two test files, `python -m unittest discover -s tests -p test_*.py -v` completed **12 tests in 0.020 s, OK**. The process ran at BelowNormal priority and exited; it launched no engine, match, or training work.
- Read-only scans of `docs/`, `work/`, the local `gen2-run/sprt/` logs, `_n6-acceptance/`, `_n5-check/`, and existing worktrees found no earlier log/record that names `ContHist4` or `Cont4`. Therefore no prior SPRT can be declared invalid from available evidence. The queue definition was unsafe, and future real runs now fail closed when the engine does not advertise an option.
- At the same timestamp, the live CPU slot still named Claude / `external-opus-5.5`; no Codex engine process is active. No C++ build, UCI launch, match, or SPSA has been run.
- The shared coordination request is recorded on `claude/n51-night`; it remains unacknowledged, so no CPU slot has been reserved or assumed.
