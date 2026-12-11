# Search correctness audit — 2026-12-11

Scope: production source at `ec6316c` with N4b-B1; work performed on `codex/n4-v5-deep-quality-windows`. No deployment, network, `main`, active config, or training artifacts were changed.

## Confirmed TT / 50-move context bug

Blackthink's position Zobrist key tracks pieces, side, castling rights and legally usable en-passant state, but not the halfmove clock. Search checked the automatic 50-move boundary at 100 halfmoves, then allowed TT score cutoffs and stored scores for the same key at high clocks. An exact/lower/upper score from a position with a different halfmove history could therefore bypass the search that reaches the draw boundary. Quiescence had the same score-cutoff risk.

Reproduction FEN: `7k/8/8/8/8/8/P7/K5Q1 w - - 98 80`; constrain the root to `g1g2`. This reaches the same child placement/hash at halfmove 99 as the corresponding halfmove-0 position. A test seeded that child key with an exact TT score of -5000 cp to model an incompatible prior search. Before the fix, the one-ply root result was `cp 5000`; a clean table returned `cp 1086`. This is a focused stale-entry reproducer, not a claim that this exact manufactured score occurred in a live game.

Correction: at `halfmove >= 96`, retain TT moves for ordering but ignore TT scores and skip TT stores in both main search and quiescence. The margin follows the defensive threshold used by current Stockfish search code; it keeps near-boundary scores from crossing clock contexts without changing normal-position TT use. This is a correctness safeguard; no strength or speed gain is claimed.

## Regression evidence

- The targeted Windows harness against the corrected source now reports clean and poisoned searches identically: best `g1g2`, `cp 1086`.
- At the same FEN, the high-clock search stores neither the root nor halfmove-99 child in the clock-agnostic TT (2 search nodes).
- Added permanent regression coverage to `tests/test_search.cpp`; its syntax check passes under Clang 23.1.7 with `-std=c++20 -Wall -Wextra`.
- The complete `test_search` binary was not run because active Lichess engines and BelowNormal datagen workers were present. Existing baseline Perft/UCI/NNUE suites passed in the previous Windows audit; they have not been rerun on this patch yet.

## Cross-engine failure-pattern review

| Documented upstream behavior | Blackthink comparison |
|---|---|
| Stockfish guards TT cutoffs when the rule-50 count is high in `search.cpp`; its key also needs history safeguards. | Blackthink had no such high-clock TT guard. The case above reproduced a stale-score override; now guarded at 96 in main search and qsearch. |
| Stockfish fixed empty PV output after immediate stop (`7924889`, Dec 8, 2026). | Blackthink initializes a legal fallback before iteration one and retains only completed PVs; its existing tests cover immediate stop/partial search. No matching empty-bestmove defect was reproduced. Full repeated-stop stress remains deferred. |
| Stockfish continues to adjust null-move behavior after near-miss fail-low results. | Blackthink uses material/legal-move guards and verification from depth 10. Existing mate-in-16 and rook zugzwang FENs cover two known cases; no parameter change is justified without controlled strength tests. More minor-piece/low-mobility FENs remain candidates. |
| Lc0 changelog records PV/selected-move consistency and search-stop fixes (including smart pruning in infinite search). | Blackthink's UCI worker emits `SearchResult.best`, uses only completed iterations, and waits correctly for stop/ponder completion by design. Existing UCI coverage passed in the prior audit; no analogous defect confirmed in this review. |

References: [Stockfish search.cpp](https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp), [Stockfish immediate-stop PV fix](https://github.com/official-stockfish/Stockfish/commit/7924889), [Stockfish near-miss null-move change](https://github.com/official-stockfish/Stockfish/commit/96b1f64), [Lc0 changelog](https://github.com/LeelaChessZero/lc0/blob/master/changelog.txt).

## Other code paths reviewed

- **Null move:** refuses check/PV/near-mate nodes, requires at least four legal moves and non-pawn material for the side to move, forbids consecutive nulls and verifies cutoffs at depth 10+. These are useful guards. The existing mate-in-16-in-zugzwang test remains a targeted case; no broad tuning was run.
- **LMR / futility:** only late quiet, non-check, non-killer moves are reduced; unexpected alpha improvements are re-searched at full depth. Reverse futility is shallow, non-PV and out of check. There is no separate late-move futility pruning path. No defect was confirmed by source review.
- **Quiescence / SEE:** all evasions are searched in check; otherwise captures passing SEE and all promotions are considered. SEE explicitly approximates legality (pins) for ordering/pruning, so it remains a candidate for differential testing rather than a proven bug. Existing scalar/AVX2 and NNUE tests are relevant but are not a full pinned/x-ray tactical corpus.
- **Mate, draws, repetitions:** TT mate scores are normalized by ply and covered by an existing round-trip test. Repetition and insufficient material are checked before TT scores; mate/stalemate and the 50-move boundary are handled before ordinary TT cutoffs. The new guard covers the missing clock context. `claim_draw=False` was not changed.
- **NNUE:** accumulator perspective selection and Finny refresh paths have independent scalar-refresh parity coverage for H256/H32 and prior randomized playout tests. No mismatch was reproduced; those tests were not repeated after the search-only patch.
- **Early stop / partial iterations:** bestmove has a legal fallback, interrupted nodes return without TT storage, and the root keeps completed iteration state. Further high-volume immediate-stop/ponder stress is deferred until resources are free.

## Audit coordination and performance work

Claude's existing `n5_blunder_audit.py` and `n5_blunder_regress.py` were located in the N4 rapid-iteration workspace. They were left untouched and not rerun, avoiding duplicate N5 PGN work. This correction was added to the existing C++ search regression suite rather than creating a parallel game-audit pipeline. Actual-Lichess-game replay and the stored N5 blunder corpus still need Claude's build/network identity and should be used once that audit has stable outputs.

No Lazy SMP, PGO, or new vector path was started. AVX2/LTO build and NNUE scalar/SIMD parity evidence from the prior audit are retained, but do not qualify PGO or strength. Current telemetry previously showed elevated graphics utilization and ongoing background datagen plus active games; no compute-heavy test or performance claim was added here. Revisit SMP, PGO, SEE differential, and larger null-move suites only under the constant, idle test window specified in the project policy.
