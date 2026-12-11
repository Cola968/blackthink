# W39-GamingPC clock-fix acceptance

Source pinned at `c320085bf9c3a7dae2abf99640fa9c3471f23b57`. This acceptance branch only adds tools/evidence; it is not a new engine release. No access to W39-GamingPC from this Linux session. No Windows measurements, live change, training stop or games executed here.

## Linux repeatability gate (measured)
`acceptance/n4_clock_ab.py`, real own N4 H256, 3 FENs, 10 trials each and each budget, alternating engines serially. 240 total timing observations, wall clock includes local UCI pipe latency. Exact same bestmove/score/PV/nodes/depth at depth 8 for all 3 FENs. Raw JSON in `acceptance/results/linux-clock-ab-20261211.json`.

| budget | baseline p95 / max (ms) | candidate p95 / max (ms) |
|---:|---:|---:|
|1|1.333 / 1.713|1.189 / 1.339|
|5|5.833 / 6.326|5.199 / 5.238|
|20|20.792 / 23.160|20.346 / 20.614|
|100|100.655 / 100.849|100.241 / 100.286|

**Caution:** 7 of 30 candidate 1-ms runs had no completed iteration (baseline 0/30); in all seven cases the returned move matched the depth-8 bestmove for that FEN, but this is not guaranteed for arbitrary positions. Report this metric as well as overrun; do not activate solely because latency decreased. Earlier 1.07 vs 4.09 ms result was from a different 10-trial one-FEN run, not a universal bound.

## Windows sequence (owner agent)
1. Check actual process/load status, N5 checkpoint and training completion, exact active bot exe/config/net hashes (full trusted hashes, do not infer them from filenames). Do not terminate any existing process or interrupt games. Before heavy work wait for *confirmed* training completion, not a predicted wall time. CPU capacity and thermal protections unchanged. Use new isolated paths and a detached worktree at the exact source SHA. `git fetch` only if authenticated; `git worktree add --detach <fresh-path> c320085bf9c3a7dae2abf99640fa9c3471f23b57`; record HEAD. `main` untouched. Put the acceptance script from this branch in an independent directory/worktree so the source SHA remains exact.
2. Build baseline `3810cd85f448fbc923d2931fe1f854218b0bdf6e` and candidate with identical compiler/flags (first isolate effect of clock patch). For release build use supported static linking, `-O3 -march=znver3 -flto`, relative PGO profile/output paths via verified local helper. Clang and GCC use different PGO recipes. Do not waive strict coverage warnings; if unavailable, mark PGO pending and keep non-PGO candidate separate. Record compiler version, flags, full hashes and PE imports (only Windows system libraries/UCRT; reject missing third-party DLLs). Launch smoke after static build. Avoid combining a new PGO optimization and clock patch in the causal A/B comparison; separately compare proposed PGO artifact against the actual deployed binary.
3. Run UCI, perft, search, NNUE + KB tests, plus `python -m unittest discover -s tests -p test_n4_live_preflight.py`. Run `tools/n4_live_preflight.py` against actual intended N4b-B1 with known hashes (expected H256); test post-build, not only a different binary. Run the new alternating clock probe:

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
6. Production update only if Windows tests and pilot non-regression gate succeed. Back up active config, manifest, executable/net paths; stop accepting new games and let existing games finish via the existing verified drain mechanism; confirm zero active games and one supervisor. Change config to qualified immutable exe/net paths and new measured overhead, run preflight on exact paths, restart one existing supervisor via known operator-controlled script (token stays private). No second instance; if graceful drain unavailable leave bot online and mark blocked. Verify actual engine path/hash/net load, Lichess connectivity and first completed games. Preserve maximum concurrency 4, reserved human slot 1. Roll back at a game boundary if startup fails, forfeits or unexpected fallback. Never change `main`.
7. Report separately for Bullet and Blitz: game IDs/TC, opponent strength, color, WDL, flags, depth, nodes, timing errors, actual concurrency and exact deployment identity. Never report a rating gain based only on short-clock latency. No foreign labels or nets.

References: https://github.com/Disservin/fastchess/blob/master/man.md and https://github.com/lichess-bot-devs/lichess-bot/blob/master/lib/engine_wrapper.py .
