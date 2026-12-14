# N6 independent search verification — 2026-12-14

Status: **diagnostic corrections proposed; no production search candidate accepted.** No use of the owner's CPU slot. None of the 515 confirmation positions were opened, no training or change to main, live configuration, release network or Lichess.

Reference: frozen commit `4e362dbc7bc46daf894ace680e2f42e33888a8b1`. Exact H512 SHA256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`. Local Linux x86-64, GCC 14, one thread per search, 128 MB hash, Move Overhead=0 for fixed-node suite. No transfer of the owner's production Windows binary or compiler profile.

## Confirmed diagnostic defects
- `DiagNoTTCut=1` was not honored by qsearch. Focused regression injected an EXACT TT entry of 1234: TT enabled returned 1234, disabled returned the uncached result 0. Added CTest.
- `DiagNoLMR=1` was only applied in integer LMR in the frozen code. Moved the gate after both branches. This must not be interpreted as a production search-strength fix; some later Codex branches already fix this. The focused CTest compares both disabled variants at depth 8: 80,375/80,375 nodes on startpos and 268,709/268,709 on the second FEN, with identical moves/scores/PVs. With fractional LMR enabled, the node counts are 25,715 and 84,270.
- In Claude's `n6_miss_analyze.py`, an unjudged 500k move was treated as loss zero in the depth-resolved hint. Replaying all available 28 raw diagnosis records removed six such hints (169 A/A0/B0, 212 A, 295 B0, 467 A). No additional draw or win is inferred from unknown scores.
- The opt-in changes tested locally left the reference move unchanged in all 504 development positions with default settings. The actual engine search is unchanged by these two diagnostic C++ fixes when all diagnostic switches are off.

## Search screen (4,536 fixed-node searches; all 504 positions per arm)
Reference score cache is the prior production judge, not a new complete judge. Unknown entries cannot count as successes; every lower bound already exceeds the 8/504 gate. The supplemental judge was Stockfish 11 classical, tag sf_11, built locally, 200k nodes for unrestricted and individually forced selected moves. The common best score is the maximum of the unrestricted score and all tested move scores. Gross criterion: best >= -150 cp and loss >= 150 cp. Its scores are **not comparable to the existing current Stockfish judge**. No inference of official gate passage or Elo.

| Variant | Known official gross (lower bound) | Unjudged | SF11 gross |
|---|---:|---:|---:|
| Unchanged H512 | 25 | 0 | 15 |
| NNUE quiet root prior | 20 | 35 | 16 |
| Prior-iteration root score ordering | 21 | 34 | 16 |
| Combined quiet prior | 21 | 35 | 20 |
| Quiet root relief | 23 | 19 | 15 |
| Prior + relief | 19 | 38 | 15 |
| Iteration + relief | 23 | 36 | 16 |
| Existing BadCaptOrder=2 | 19 | 29 | 12 |
| Existing LmrHist=1 | 25 | 0 | 15 |

The existing BadCaptOrder=2 delays SEE-negative captures behind quiet moves. It is the only promising directional result in this screen: SF11 4 rescued/1 new gross, paired exact two-sided p=0.375; mean loss 32.55 -> 30.80 cp. Not statistically established, not a release candidate. Reject new root-ordering/relief variants from production promotion. Continue only on a fresh rationale and common current judge; no blind re-testing of refuted ideas.

## Independent verification of Claude's existing NNUE performance work

Used the five prepared files (evaluator.cpp/.hpp, nnue.cpp, main.cpp, uci.cpp) from `claude/n6-nnue-perf`, restored exact frozen search.cpp/.hpp. This is Claude's implementation, not a new independent algorithm. Built reference and perf with matching GCC flags `-std=c++20 -O3 -march=znver3 -mavx2 -pthread`, without PGO/LTO. Confirmed 504/504 exact bestmove, completed depth, score, node count and PV for eager and lazy relative to reference (25k). Identity test passed 35,225 evaluations across artificial arch1/arch2 nets; search regression and futility check also passed on initial perf build. The legacy n5_search_context test fails to compile against frozen nonstatic SearchParams; not claimed green. Full CTest and Windows parity not done.

Five randomized serial bench depth-12 trials each, identical 1,861,942 nodes:

| Arm | median wall-clock NPS |
|---|---:|
| Frozen reference | 1,421,329 |
| Perf eager | 1,329,009 |
| Perf lazy | 1,441,131 |

Lazy is +1.39% vs reference on this cloud host. Initial less controlled bench suggested +12%, but a pinned matched-flags control on a diagnostic source variant showed no reliable speed advantage. Cloud CPU variability is high; **no robust speedup claimed**. Do not activate globally before Ryzen/Windows PGO A/B with exact source and identity tests. 

Full per-position screen records: [CSV](artifacts/N6-independent-screen-25k-2026-12-14.csv). Missing authoritative scores are intentionally empty.

## Release recommendation
Keep confirmed +52.6 Elo H512 reference unchanged. Official 25k gate remains failed; no alternate judge or 1+0 smoke can waive it. Existing 500k results show a budget-dependent weakness but do not prove one common bug. Prioritize the currently scheduled independent regular-clock TM07 test at equal average time, authoritative current Stockfish scores, and time control/engine crash checks. Only the owner's exact Windows package can qualify the Windows release. CCRL testing is separate from Lichess and its testers choose which engines to test; a rating cannot be promised on a particular date.

## Completed real-clock 1+0 smoke

Six games, three opening pairs, frozen search and net vs same search/net with Claude's lazy opt-in build (one thread/32 MB Hash, Move Overhead=30, regular UCI wtime/btime, no increments, 3 concurrent games on cloud Linux). Actual elapsed wall time deducted per move. Six draws by threefold repetition, 985 engine moves, **0 time losses, 0 illegal bestmoves, 0 crashes**. Lowest observed remaining clock 570.55 ms. This tiny set is only a smoke test, not a strength or Windows release qualification. No evidence that it removes the official 25k misses. Raw games and elapsed per move: [JSONL](artifacts/N6-1plus0-smoke-2026-12-14.jsonl). CCRL Blitz uses 2+1; 1+0 is an additional owner-requested stress test.