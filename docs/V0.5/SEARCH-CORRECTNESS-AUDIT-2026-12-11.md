# Search correctness audit — 2026-12-11

Scope: production source at `ec6316c` with N4b-B1; work performed on `codex/n4-v5-deep-quality-windows`. No deployment, network, `main`, active config, or training artifacts were changed.

## Confirmed TT / 50-move context bug

Blackthink's position Zobrist key tracks pieces, side, castling rights and legally usable en-passant state, but not the halfmove clock. Search checked the automatic 50-move boundary at 100 halfmoves, then allowed TT score cutoffs and stored scores for the same key at high clocks. An exact/lower/upper score from a position with a different halfmove history could therefore bypass the search that reaches the draw boundary. Quiescence had the same score-cutoff risk.

Reproduction FEN: `7k/8/8/8/8/8/P7/K5Q1 w - - 98 80`; constrain the root to `g1g2`. This reaches the same child placement/hash at halfmove 99 as the corresponding halfmove-0 position. A test seeded that child key with an exact TT score of -5000 cp to model an incompatible prior search. Before the fix, the one-ply root result was `cp 5000`; a clean table returned `cp 1086`. This is a focused stale-entry reproducer, not a claim that this exact manufactured score occurred in a live game.

Initial correction in `f235ec8`: at `halfmove >= 96`, retain TT moves for ordering but ignore TT scores and skip TT stores in both main search and quiescence. Follow-up testing found that threshold was incomplete: a deeper search can reach the same placement at halfmove 90 or 95 and consume a score calculated at a different clock before the threshold is reached.

Follow-up correction: the TT entry now carries the halfmove clock as part of its search identity. Probe accepts a score only when both the full Zobrist key and clock match; replacement treats another clock as a different entry. The field uses existing structure padding, so `sizeof(TTEntry)` remains 16 bytes. All main-search, quiescence and root-fallback probes/stores provide the current clock. This preserves valid TT reuse at lower clocks while preventing score transfer across rule-50 contexts. The automatic draw check still occurs before TT use. No strength or speed gain is claimed.

## Regression evidence

- The original focused reproducer at clock 99 established the first defect (`cp 5000` with an incompatible exact entry versus clean `cp 1086`).
- A follow-up reproducer against the `f235ec8` guard found another concrete failure at child clocks 90 and 95: stale exact data changed the selected move from `a2a3` to `a1b1` and score from `cp 132` to `cp 5000`. The >=96 guard correctly blocked the same poison at 96/97/99, confirming the boundary gap.
- The revised tiny harness compared clean versus mismatched-clock seeded searches for all 7 requested clocks, EXACT/LOWER/UPPER bounds, and main/qsearch paths (42 cases). Every case matched best move, score and node count. Clock 100 is drawn before TT score use. Harness and source are local in ignored build output; no permanent binary was added.
- Permanent coverage now includes the 7-clock/bound/path matrix, TT clock-context rejection/replacement, and halfmove reset on pawn and capture moves. `clang++ -std=c++20 -Wall -Wextra -I src -fsyntax-only tests/test_search.cpp` passed. The full search test executable and SPRTs were not run while active Lichess engines and BelowNormal datagen workers were present.
- The complete `test_search` binary was not run because active Lichess engines and BelowNormal datagen workers were present. Existing baseline Perft/UCI/NNUE suites passed in the previous Windows audit; they have not been rerun on this patch yet.

## Cross-engine failure-pattern review

| Documented upstream behavior | Blackthink comparison |
|---|---|
| Stockfish guards TT cutoffs when the rule-50 count is high in `search.cpp`; its key also needs history safeguards. | The original case reproduced a stale-score override. A mere >=96 guard missed reachable 90/95 contexts; Blackthink now requires a matching halfmove clock on every TT probe. |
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

No Lazy SMP, PGO, or new vector path was started. AVX2/LTO build and NNUE scalar/SIMD parity evidence from the prior audit are retained, but do not qualify PGO or strength. Current telemetry previously showed ongoing background datagen plus active games; no compute-heavy test or performance claim was added here. Revisit SMP, PGO, SEE differential, broader null-move suites, fixed-node SPRT and time SPRT only under constant, idle test conditions. The local Claude audit directory currently contains an 11-entry `n5_blunder_db.json` (8 tagged as older-net/search disagreements, 3 as evaluation disagreements with zero accumulator mismatches) and an 8-entry legacy regression list; the user-referenced 94-candidate artifact was not present in the inspected location. The existing diagnostic scripts/data were not modified or duplicated. Reconcile against Claude's live 94-case results when they are materialized locally.

## Release status and open risks

The follow-up is a candidate correctness fix on the development branch only. It has not been activated in the Lichess bot, and no N4b release binary/configuration was changed. A consolidated N4b Quality Release should retain the N4b-B1 network contract and expose a compatible load path for later N5, but release assembly/acceptance is pending. Before release, run the complete regression suite, verify UCI and network identity, then conduct paired fixed-node and time SPRTs at constant hardware settings. Keep `claim_draw=False`; do not switch binaries mid-game.

Other inspected classes (NNUE perspective, NMP guards, LMR re-search, SEE approximations, mate normalization, repetition, early-stop fallback) have no newly reproduced defect in this continuation. They are source-reviewed, not exhaustively certified. Main/qsearch same-clock bound behavior, deliberate full-key collision stress, randomized NNUE incremental parity, and UCI stop stress remain for the idle test window.
