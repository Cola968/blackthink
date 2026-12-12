# N5 tactical quality review, 2026-12-12

## Scope and pinned inputs

- Source: `bb33250e94dbb794621753098b80a133ef0cef53`, branch `codex/n5-acceptance-w39`.
- N5 executable: `build/n5/n5.exe`, SHA-256 `694076e667baa2789d6d9b23a6947d1bd777a626183d79d8e7ca419e105af09e`.
- N5 net: WDL15, SHA-256 `62d46835cd935d89960fbf58a2490d967483f38a3ad76f0128b1fbb92ec0ea19`.
- N4b executable: SHA-256 `3140311fe04f69dc06d307ea93eaf0735984a55d3817d84a36e63a15a3c6bf73`; B1 net SHA-256 `0f7ad3eade462c1653f29bdbb3442bb36fdb9da8e8f82446bbc65d668702de2f`.
- Independent reference: Stockfish 19, local executable SHA-256 `45BC8E4969147DB9C2EB533810637994619BFF0EACC81CCFD9854394901BCBD0`.

The engine binary and WDL15 network were not modified. The supplied Lichess PGNs for TroutBot, Ray-bot, SoloBot, and McDonalds1955 identify older deployed binaries, mostly the N4b SHA above; they are diagnostic examples, not games played by `bb33250`.

## Position findings

| Case | Independent result | N5/N4b behavior | Diagnosis |
|---|---|---|---|
| TroutBot, `f7f5` | At 3M Stockfish nodes, best `e8g8` scores -66 cp; forced `f7f5` scores -307 cp. | N5+WDL15 chooses `f7f5` at 1.5M and `a8d8` at 5M. N4b+B1 and N5+B1 also choose `f7f5` at the smaller budget. | Real tactical miss at the smaller budget. It is shared across network baselines and disappears with more N5/WDL15 search. No single tested pruning ablation changed the move. This is a search-horizon/evaluation robustness target, not a reproduced implementation defect. Original PGN: `YIAo5NGz`, Blackthink actually played `f7f5` and lost. |
| Ray-bot, `b6a5` | At 2M Stockfish nodes, `b6d8` scores +202 cp, `b6c7` +105 cp, and `b6a5` +32 cp; the forced `b6a5` line scores +13 cp. | N4b+B1 and N5+WDL15 select `b6a5` at 1.5M/5M. Forced `b6d8` is only +9 cp in N4b and -6 cp in N5+WDL15 at those budgets. Removing NMP, LMR, Futility, SEE, or history individually did not change the root choice in the existing ablation. | Approximately 1.9-pawn disagreement with Stockfish, shared by both networks and not isolated to one pruning toggle. Likely evaluation/search interaction; not evidence of a coding defect. The named PGN `n6dYQXEp` is a Blackthink win, so the historical avoid-move label is not itself proof of a game-losing blunder. |
| COS8ys26-43, `d2d4` | At 3M Stockfish nodes, `h2h4` scores -851 cp versus -980 cp for forced `d2d4` (129 cp difference). | N5+WDL15 repeats `d2d4` at 1.5M; its quick-gate score is -740 cp and forced-move score -955 cp. N4b+B1 selects `h2h4`. N5+B1 also selects `d2d4` at 5M. | The regression remains **FAIL** by the historical-move criterion, but the independent reference sees a smaller gap than the original ~184 cp label. Network alone is not the cause. Search ablations make the choice sensitive to Futility/LMR/history; no single general implementation error was reproduced. Keep as a search/eval robustness case, not a forced-move rule. |
| SoloBot, `CX322g2c` | Original PGN ply 34, `...a5`: Stockfish at 3M nodes prefers `...b4-b3` (-656 cp from Black) to forced `...a5` (-1367 cp), a 711 cp difference. At the later `...Ke8` position, Stockfish, N4b and N5 all choose `...Ke8` and prove mate in two. | N4b+B1 and N5+WDL15 both choose `...b4-b3` at 1.5M and 5M on the earlier FEN. All three choose `...Ke8` at the later FEN. | The historical `...a5` is a real tactical error in the recorded older game, but the current N4b and N5 do not reproduce it. The later flagged `...Ke8` is not a blunder: the position is already forced mate. |
| McDonalds1955 | A 20k-node Stockfish screen of the N4b PGNs found no isolated >100 cp swing in `gg7nLbm2`. In `rbVBPFzk`, the flagged `...Rf8` is Stockfish's best move at 3M nodes, while the position is already forced mate in seven; N4b and N5 also choose `...Rf8` at 1.5M. | N5+WDL15 finds a different losing move at 5M but still sees a forced mate in eight. | These samples do not establish an avoidable one-move error. The screen is not a full game audit; no candidate is assigned `PASS` from it. |

Stockfish depths and node counts are finite search results, not tablebase truth. The `b6a5` and `d2d4` gaps remain evaluation comparisons, not proof of an incorrect legal-search result. No position-specific move rules or hardcodes were introduced.

## Matched blunder-suite comparison

Using the shared 10-position avoid-move set, 1.5M nodes, Hash 128, one engine search at a time:

- N4b+B1: 10/10 development positions and 1/1 holdout passed.
- N5+WDL15: 9/10 development positions and 1/1 holdout passed; COS8ys26-43 is the failure.

This suite does **not** show the requested 50% reduction over N4b. It is also too small and its binary avoid-move outcome is too coarse to estimate a population rate of gross blunders. No claim of meeting that quality target is made.

## Technical gates run

- TT/Rule-50: 42/42 wrong-clock probes passed across halfmove clocks 0, 90, 95, 96, 97, 99 and 100; EXACT/LOWER/UPPER bounds; main search and QSearch. Pawn/capture reset, repetition, mate-over-draw and TT collision-slot tests passed.
- Perft/legal: 14 perft cases passed, including start position depth 5, Kiwipete depth 4, en passant, pins, promotions and mirrored positions.
- Search: zugzwang, mate distance, stalemate, threefold/twofold handling, aspiration, PV legality, node limits and deterministic fixed-depth checks passed.
- Futility mate gate: baseline and Futility-on both found the required mate; passed.
- UCI: handshake/options, legal bestmove, stop, concurrent `go`, clocks, node limits and ponder passed; immediate ponderhit was 10/10.
- SEE differential: 632 captures in 400 random legal positions, 0 mismatches.
- NNUE: refresh/incremental parity was 0 mismatches across 927,972 perft nodes per H16/H128 mode (SIMD on/off), 46,704 randomized plies, and 48 complete/aborted network searches. Scalar/AVX2 parity had 0 mismatches over 3,200 accumulator pairs; BT-A2 king-bucket checks passed.
- SMP: the pre-existing paired Stage B logs show 2T vs 1T +81.3 Elo [95% CI +37.6,+127.6], 4T vs 1T +125.9 [+68.3,+191.0], with no forfeits. These are internal fixed-opening STC results, not CCRL calibration.
- A first locally compiled test runner used the Windows default stack and overflowed (`0xC00000FD`). Relinking test runners with an 8 MiB stack resolved it; the production N5 binary's hash stayed unchanged.

The existing NNUE test had stale assumptions: it attempted to assign compile-time-disabled S2 fields and pinned the old 55,472-node V0.4 bench. The frozen N5 binary reports 34,018 nodes for `bench 5`; the test was updated to reflect the candidate's actual default search and remains a test-only change.

The diagnostic wrapper now filters only Python-chess's exact warning about the valid `info string EvalFile loaded: hidden N` setup line, including the shared regression subprocess. The engine's UCI output is untouched. End-to-end verification of that final wrapper filter was deferred after a protected `blackthink` process appeared; it was not inspected further or stopped.

## Changes and remaining gates

Test-only changes: `src/search.hpp` bench comment, `tests/test_nnue.cpp` compile-time option/bench expectation, and `tools/n5_regression_suite.py` warning handling. No search/evaluation engine behavior changed, so the candidate remains the pinned `bb33250` binary. No new Elo match versus itself was run; identity is established by its unchanged SHA-256, not by a statistical estimate.

No new general search, TT, NNUE-accumulator, illegal-move, or UCI bestmove bug was reproduced. The tactical failures above remain unresolved as quality risks and should inform N6 evaluation/search robustness work using only authorized data. Native Syzygy remains `DEFERRED_TO_N6`.

**Acceptance: NOT PASSED.** The COS8ys26 N5 gate still fails, the measured avoid-move suite does not meet the 50% reduction target, the McDonalds scan is only a screening pass, and no external 3000–3400 CCRL calibration was run. The reference binary and network remain unchanged. No release tag, live deployment, SED10, or data generation was performed.
