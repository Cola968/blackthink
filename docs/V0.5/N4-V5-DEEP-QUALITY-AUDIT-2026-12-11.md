# N4/v5: quality audit, 2026-12-11

Base: c320085bf9c3a7dae2abf99640fa9c3471f23b57 (clock/preflight).
Research only; no main, Windows deployment, live process, foreign network or label changes.

## Reproduced defects fixed here

1. A ponderhit arriving immediately after go ponder could be lost: the worker
   reset the pondering state after the command thread had cleared it. The
   baseline reproduced this with a depth-1 ponder and no bestmove within one
   second. Clock initialization now precedes worker creation, and the worker
   does not overwrite that state. Spurious ponderhit is ignored. This is not a
   diagnosis of live losses with Ponder=false.
2. If a timed search cannot complete depth one, the fallback was the first
   generated legal move. Prefer a legal cached TT move when available and
   within searchmoves restrictions. Ignore illegal or excluded hash moves.
   Without a valid cached move the fallback remains a legal move, not a
   claim of tactical quality. Timing now includes worker startup.

Linux checks: test_search, test_uci (10/10 immediate ponderhit cases),
test_perft, test_nnue_kb and test_nnue passed. With the own N4 H256 network
(SHA256 f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1),
both binaries give 363165 nodes on bench 8, all eight moves and scores equal.
This is deterministic parity, not a speed or rating measurement.
The offline NDJSON audit has 9 passing unit tests.

## Remaining investigation, in priority order

| Area | Evidence / risk | Required independent test |
|---|---|---|
| Actual live process | Config and preflight are not per-game attestation | Record executable and net hashes, EvalMode, options, engine launch, actual UCI net-load output and first search per game. Abort launch instead of classical fallback. |
| Clock budgeting | reported bot move_overhead=2000 ms; separate engine reserve; c320085 not Windows-qualified | Inspect installed client, log received and sent clocks, roundtrip latency, go-to-bestmove and send-to-ack; A/B 300–500 ms based on measured latency, avoid double reserve. Compare identical book/time controls and separate clock losses. |
| CPU contention | four slots, background jobs; 100% CPU power state restored | Compare single game vs 3 concurrent single-thread games, isolate training and SPRT; record wall-time NPS, depth, timeouts, p95/p99 latency. |
| Search quality | known tactical weaknesses and limited search options | Replay actual losing PGNs at original clock budgets and at fixed nodes; capture PV/score/actual bestmove; compare N4 and N4b at equal nodes and at equal time. Reduce reproducible bad positions to tests. Prioritize QSearch/SEE, null move, LMR, correction and continuation history separately. |
| Safety | prior quality ports had a time-SPRT cost; fixed-node result almost neutral | Verify each real rules/TT issue separately; do not treat a small speed loss as a reason to knowingly allow illegal moves or invalid draw/mate scores. Regressions for repetition, 50/75-move, mate, searchmoves, en passant, promotion and accumulator parity. |
| Evaluation | N4b gains internally; teacher and deep reference share same net | independent held-out whole games and tactical/endgame positions; stratified results, inspect WDL and phase coverage. No foreign labels. Audit filtered high-score rows and color/side-to-move convention. |
| Endgame | N4b finds correct mate-in-16 move before reporting exact mate distance; no engine-side TB on live v5 | Test WDL and DTZ with complete local tablebases, clock and conversion; distinguish actual incorrect move from later proof of mate. |
| Network architecture | first H512 used wrong pack per local report | compare H256/H512 on identical frozen split and search, separate A3 features from width; require STC and LTC and safe checkpoint selection. |
| Weak calibration | N4 point 2920.4 with lower 2770.7 and no finite upper limit; N4b relative +125.3 not an absolute rating | Use stronger verified diverse local anchor pool, balanced opening pairs, report finite CI and per-opponent score; no Lichess-to-CCRL conversion. |
| Live performance | reported 4/15 wins against mean 2619, small mixed sample | Split by exact control and deployed hash, inspect normal losses vs outoftime vs timeout, record sample size and uncertainty. |
| SMP | live v5 lacks Threads; earlier SMP measurements under load invalid | Separate search quality, isolated aggregate wall-time throughput and fixed-time Elo; no oversubscription. |
| Reliability | prior DLL and process failures | static runtime dependency smoke, process supervision, one instance, rollback after game boundary, no token exposure. |

## Offline evidence extraction

`python tools/n4_lichess_audit.py games.ndjson --user Blackthink --since-ms DEPLOYMENT_TIMESTAMP`

Use an existing local export with moves and clocks. Report separates exact
time controls, flags, timeout and normal losses. Clock samples are after-move
remaining time, not measured thinking time. An export alone cannot attest
binary or model identity, search depth, net quality or network latency.
This tool has not yet been run on real Blackthink games in this environment.
No PGNs or real local bot logs were available here. No claim that all live
loss causes have been found or that this branch performs at 3000.
