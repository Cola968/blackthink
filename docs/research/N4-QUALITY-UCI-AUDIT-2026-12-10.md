# N4 quality audit — UCI and evaluation-state correctness (2026-12-10)

Base: integration/n4-evening-safety at 342069080bb62b065af3cc2195d9da33d5a66c74. This is an independent candidate; no changes to main, live bot, calibration, training, or active branches. Port by review onto the final accepted N4-Fast source rather than bulk-merging divergent histories.

## Reproduced defects

1. An immediate `ponderhit` after `go ponder` could be overwritten by the worker setting `pondering = limits.ponder` in Search::run. Five of five external UCI reproductions hung until stopped; the new in-process test initially passed 0/10 and now passes 10/10. The UCI thread waits for initialization of the search clock and pondering state using a promise/future; no search-parameter changes.
2. Loading, unloading, or changing the NNUE evaluator left TT scores and learned correction history from the previous evaluator intact. Three new deterministic tests initially failed and now pass. Search::clear invalidates those caches when the evaluation mode or file changes (including reload/rejected file fallback). With the real N4 network at startpos, a prior classical depth-5 search formerly changed the subsequent N4 depth-1 result from cp 7/e2e4 to cp 26/b1c3; after the fix both fresh and warmed results are cp 7/e2e4. These are reproducible stale-score examples, not proof either opening move is intrinsically bad.

## Verification

- Linux GCC 14.2, C++20, -O2 -pthread; source retrieved from GitHub at the base ref. No owner-PC or Windows claims.
- Search: 76 assertions passed. UCI: 31 passed. Perft: 14 passed. NNUE king-bucket suite passed (incremental/refresh and scalar/AVX2 mismatch counts zero).
- Exact N4 artifact SHA-256 f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1 independently retrieved and checked; all 6 existing N4 safety checks passed.
- N4 bench 5 identical all eight move/score/node traces, 50,226 nodes before/after. Classical bench 5 remains 55,472 nodes. No Elo or speed gain asserted.
- Targeted NNUE UCI tests: 9/9 passed; full NNUE test suite exceeded the 180-second local timeout (exit 124) after the UCI and node-limit checks; 69 output lines, no reported assertion failure before timeout. The remaining exhaustive random-network search/accumulator checks are not certified. Full CTest/Python gates not run here (CMake and python-chess unavailable). No production promotion until final Windows build, full gates and actual Lichess smoke game.

## Follow-up release quality gates

Use a frozen, hash-identified N4-Fast executable/network and test the single actual bot configuration: real clock including overhead and endgame, both colours, legal PV/bestmove, actual network-load acknowledgment; do not infer safety from a config or PID. Test fixed-node and time-control paired matches independently and record crashes, forfeits and rule errors separately from losses. For user-reported blunders, archive PGNs with per-move clock, binary/net hashes and UCI info; reconstruct the exact FEN/history and reproduce at both original and increased search budgets before changing search heuristics. Separate legitimate finite-search mistakes from engine implementation bugs; zero blunders cannot be guaranteed. Preserve all active jobs and bot settings until the release is approved.
