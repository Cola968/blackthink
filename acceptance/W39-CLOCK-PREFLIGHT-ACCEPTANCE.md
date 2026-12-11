# W39-GamingPC clock-fix acceptance

Engine source pinned at `5edd4b0f962d81f6a1d7a0147e3da46f0edfb441` (includes c320085). The follow-up acceptance commit adds only tools/evidence/docs, not engine source. No access to W39-GamingPC from this Linux session. No Windows measurements, live change, training stop or games executed here.

## Linux repeatability gate (measured on the combined candidate)

`acceptance/n4_clock_ab.py`, own N4 H256, 3 FENs, 10 trials per FEN and budget, alternating engines serially. 240 total timing observations, wall clock includes local UCI pipe latency. Exact same bestmove/score/PV/nodes/depth at depth 8 for all 3 FENs. Raw JSON in `acceptance/results/linux-deep-clock-ab-20261211.json`.

| budget | baseline p95 / max (ms) | candidate p95 / max (ms) |
|---:|---:|---:|
|1|1.363 / 1.440|1.783 / 4.575|
|5|5.732 / 6.445|5.056 / 5.198|
|20|22.899 / 23.505|20.176 / 22.552|
|100|100.462 / 100.743|100.177 / 100.272|

**Caution:** 10 of 30 candidate 1-ms runs had no completed iteration (baseline 0/30); in 7 of those 10, the move matched the depth-8 bestmove for that FEN, but three differed. At 1 ms the combined candidate improved median latency (0.983 to 0.710 ms) but worsened p95 and max in this sample. This is not a real-time guarantee or a tactical correctness result; the shorter deadlines can force a less-informed fallback. The prior 4a1d945 measurements used a different candidate (c320085) and cannot be attributed to this one. Prevent artificially tiny clocks first, and explicitly verify latency and move quality on Windows before rollout.
The Lichess 2000 ms overhead is a clock reserve, not literal elapsed time each turn. The magnitude of its effect on actual losses is unproven.

## Windows sequence (owner agent)
1. Check actual process/load status, N5 checkpoint and training completion, exact active bot exe/config/net hashes (full trusted hashes, do not infer them from filenames). Do not terminate any existing process or interrupt games. Before heavy work wait for *confirmed* training completion, not a predicted wall time. CPU capacity and thermal protections unchanged. Use new isolated paths and a detached worktree at the exact source SHA. `git fetch` only if authenticated; `git worktree add --detach <fresh-path> 5edd4b0f962d81f6a1d7a0147e3da46f0edfb441`; record HEAD. `main` untouched. Put the acceptance script from this branch in an independent directory/worktree so the source SHA remains exact.
2. Build baseline `3810cd85f448fbc923d2931fe1f854218b0bdf6e` and candidate with identical compiler/flags (first isolate effect of combined clock/safety patch). For release build use supported static linking, `-O3 -march=znver3 -flto`, relative PGO profile/output paths via verified local helper. Clang and GCC use different PGO recipes. Do not waive strict coverage warnings; if unavailable, mark PGO pending and keep non-PGO candidate separate. Record compiler version, flags, full hashes and PE imports (only Windows system libraries/UCRT; reject missing third-party DLLs). Launch smoke after static build. Avoid combining a new PGO optimization and combined clock/safety patch in the causal A/B comparison; separately compare proposed PGO artifact against the actual deployed binary.
3. Run UCI, perft, search, NNUE + KB tests, plus `python -m unittest discover -s tests -p test_n4_live_preflight.py` and `python -m unittest discover -s tests -p test_n4_lichess_audit.py`. Run `tools/n4_live_preflight.py` against actual intended N4b-B1 with known hashes (expected H256); test post-build, not only a different binary. Run the new alternating clock probe:

```powershell
python acceptance/n4_clock_ab.py --baseline $base --baseline-sha256 $baseHash --candidate $cand --candidate-sha256 $candHash --net $n4b --net-sha256 $netHash --hidden 256 --repeats 20 --out $newReport
```

All variables are explicit absolute paths/full trusted hashes; execute from the acceptance worktree. Record p95/max and zero-completed-iteration count, per-position parity. No overlapping expensive programs; no hard real-time guarantee.
4. After the N5 run, compare the same exact net, Hash, overhead, threads/ponder and balanced openings, paired colors. `1+0` and `2+0.1` Lichess denote **60+0 and 120+0.1 seconds**, not 1 or 2 seconds. For fastchess verify local version, `-repeat -games 2 -rounds N`, `-each tc=60+0`/`120+0.1`, no `-tb`, no `-draw`, `-resign`, `-maxmoves` or unsupported UCI options. Confirm actual rules regarding claimable draws; disabling score adjudication does not imply `claim_draw=False`. If fastchess cannot prove the required semantics, use the existing audited Python runner (verify `board.outcome(claim_draw=False)` in its exact version), e.g.:

```powershell
python tools/sprt.py --candidate $cand --baseline $base --cand-opt "EvalFile=$n4b" --base-opt "EvalFile=$n4b" --cand-opt "Hash=16" --base-opt "Hash=16" --cand-opt "Move Overhead=0" --base-opt "Move Overhead=0" --tc 60+0 --concurrency 1 --max-pairs 30 --no-sprt-stop --openings $book --pgn $pgn60 --state $state60
```

Repeat with 120+0.1 and new paths; both v5 engines are single-thread and have no SyzygyPath option. Never set unsupported options. If using another version with Threads/Ponder/SyzygyPath, explicitly configure 1/false/empty. Start 30 pairs per TC as a pilot; enlarge only with CPU/temperature headroom, do not call a small pilot a statistically proven Elo gain. Keep fresh state files, hashes for all configs, save each pair; monitor genuine flags separately from crashes and network-related forfeits. Compare completed depth, no-iteration frequency, paired WDL/CI and flags. No release on a failing parity/regression or increased technical forfeits.
5. Independently measure Lichess actual handling + API submission latency, p95/p99/jitter, and confirm active config path (may be `config.yml`, target template alone does not affect live bot). The upstream 2000 ms config is a reserve from the clock sent to UCI, not 2 seconds actually spent per move. Only select 300–500 ms if observed high-percentile latency and safety margin support it; UCI Move Overhead=0 to avoid duplicate reserve, but leave enough total safety margin. Test as a separate A/B from engine change. Do not invent delay measurements. Inspect current source for first-move 10s special case.
6. Production update only if Windows tests and pilot non-regression gate succeed. Back up active config, manifest, executable/net paths; stop accepting new games and let existing games finish via the existing verified drain mechanism; confirm zero active games and one supervisor. Change config to qualified immutable exe/net paths and new measured overhead, run preflight on exact paths, restart one existing supervisor via known operator-controlled script (token stays private). No second instance; if graceful drain unavailable leave bot online and mark blocked. Ponder remains off. A true rules error is not excused by an Elo loss; keep separate safety ablations and eliminate the cost rather than silently ship a known defect. Verify actual engine path/hash/net load, Lichess connectivity and first completed games. Preserve maximum concurrency 4, reserved human slot 1. Roll back at a game boundary if startup fails, forfeits or unexpected fallback. Never change `main`.
7. Report separately for Bullet and Blitz: game IDs/TC, opponent strength, color, WDL, flags, depth, nodes, timing errors, actual concurrency and exact deployment identity. Never report a rating gain based only on short-clock latency. No foreign labels or nets.

References: https://github.com/Disservin/fastchess/blob/master/man.md and https://github.com/lichess-bot-devs/lichess-bot/blob/master/lib/engine_wrapper.py .
