# N3: Verified endgame conversion failure (2026-12-09)

Source: direct 5+0.05 calibration, Supernova 2.4, opening pair 10, Blackthink White, PGN `n3-endgame-regression.pgn` (exact game from the published calibration). V11 frozen source and verified N3 network identities as in manifest. Actual draw under the 50-move rule, no clock forfeit.

## Independent oracle

The Lichess standard tablebase endpoint `https://tablebase.lichess.ovh/standard` was queried with the original FENs including the halfmove counter. The response fields from seven positions are preserved in `n3-endgame-tablebase.json`. API contract: https://github.com/lichess-org/lila-tablebase/blob/main/README.md. DTZ/DTM are halfmoves, categories refer to the side to move; absolute DTM ignores the practical 50-move limit, whereas the win/cursed-win category reflects it. No oracle labels were incorporated into training.

- Ply 139: `5Q2/4k1K1/8/8/3n4/8/8/8 b - - 0 70`. Black to move, `loss`, DTM -34, DTZ -30. White can force mate in 17 moves with optimal play.
- Ply 199: Black to move, halfmove clock 60, still `loss`, DTM -34, DTZ -30. The win was still available.
- Ply 219: Black to move, clock 80, `blessed-loss` (50-move rule draw with optimal defense).
- Ply 238: White to move, clock 99, `cursed-win` (draw with 50-move rule). No conversion since promotion. Final result 1/2-1/2.

This confirms deficient conversion in this exact N3 game. It does not isolate a particular search heuristic or imply that every repeated-position draw was avoidable. The earlier 29 draws included 25 threefold repetitions and 4 50-move claims; 11 draws involved a nominal material advantage of >=3 pawn units for at least 8 consecutive plies (not a proof of theoretical win).

## Recommended acceptance protocol

1. Preserve original position as a holdout; run from promotion at both sides' normal clock settings and at fixed node budgets, against an optimal tablebase defense. Require a legal move, a retained WDL win and conversion/reset within 100 halfmoves, no repetition or timeout. Use the exact FEN including halfmove count.
2. Add independent four-piece families KQK, KRK, KQKN, KQKB and KQKR, including draws, fork/stalemate traps, and nonzero halfmove counters. Freeze them before any tuning; use an independent sample for final testing. Verify no training contamination.
3. Evaluate local Syzygy WDL+DTZ integration as an optional component, offline only at runtime, with missing-table fallback, correct side-to-move sign, castling/en-passant eligibility, 50-move rule support, and no global search cost outside eligible positions. Check code and table licenses before vendoring. Use legal DTZ-aware root moves, not an arbitrary winning WDL move which may fail the clock. Do not rely on a remote service in rated play. This is a proposed remedy, not an implemented or validated change.
4. Compare identical V11+N3 binaries with the feature off/on; require legal/perft/hash checks, endgame regression pass and no time-strength regression. Repeat against N4 without changing the underlying production bot or current training run.

The full direct calibration is independent of Lichess ratings. No source, production state, or network was modified for this audit.
