# V11 N3 endgame diagnosis (2026-12-09)

Frozen source commit c75c056f94544a8334d0f404c9c61b213e127593; source manifest 24/24 verified, network SHA ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e unchanged. No production modification.

## Code audit
- `Search::is_repetition()` detects one previous occurrence on the current search path (root included), two previous occurrences in prior game history. Both qsearch and non-root negamax check it before TT cutoff. Actual halfmove>=100 is checked after legality/mate before TT cutoff. No missing repetition check found.
- Static eval does not scale with the halfmove clock. TT board key omits the halfmove clock; reusing scores over different clocks can be problematic if adding a rule50-dependent score. Null move resets reversible counter intentionally to avoid scanning across a synthetic move, so rule50-aware search also deserves separate scrutiny.
- 120 independently sampled legal winning White-to-move KQKN positions, DTZ>1. N3 raw evaluation min/median/max +643/+768/+894 cp. Pearson correlations: score vs DTZ -0.142, edge distance -0.207, king distance -0.010. These are descriptive, not causal proof. Engine loaded unchanged N3.

## Rule50 and targeted geometry
Rule50 branch adds exact halfmove-count TT key (repetition keys unchanged), then separately scales static eval by `(200-h)/200`. All use N3, one thread, Hash16, 20k nodes per move, same 12 frozen FENs and offline DTZ defense, actual third repetition/100 halfmoves. Blackthink has no tablebase access, only the opponent. Original diagnostic position at 100k is a separate 13th game.

| Variant | wins/12 | Original 100k fixture |
|---|---:|---|
| Baseline | 1 | draw |
| Clock TT key only | 0 | draw |
| Clock TT key + rule50 scale | 0 | draw |
| Narrow geometry gradient | 12 | mate in 36 halfmoves |

Geometry uses original NNUE plus a signed progress bonus only in KQK/KQKN: 100 cp per square distance toward the rim and 40 cp per square closer to the enemy king. No theoretical WDL assumption; search must still find legal winning moves. Constants are diagnostic, not tuned. New independent random seed 20261211, 44 FENs frozen before games, covers both colors and sides to move:

| Family | baseline | geometry |
|---|---|---|
| 24 KQKN theoretical wins (DTZ 11–40) | 1 win, 23 draws | 24 wins |
| 8 KQK theoretical wins (DTZ 11–40) | 2 wins, 6 draws | 8 wins |
| 12 KQKN theoretical draws | 12 draws | 12 draws |

Median KQKN plies 100 vs 33; KQK 100 vs 16.5. This confirms a narrow independently replicated conversion improvement, not a general NNUE fix for larger endgames or global Elo gain. The experimental `EndgameGeometry` UCI option defaults to 0; changing it clears stale search/TT state. Disabled bench 55472, perft4 197281. Enabled UCI binary exactly reproduced all 13 geometry prototype games (identical PGNs). Rule50 variants not recommended for adoption based on this test. N4 training and live bot unchanged.

Reproduce using the frozen V11 binary and N3 artifact, Python chess, the same six Syzygy files and corrected offline defense from `research/n3-direct-calibration:artifacts/n3-direct-calibration-20261209/endgame`. The candidate only uses NNUE and original geometry; tables are test oracles. Build commands use GCC C++20 O3 DNDEBUG AVX2 FMA BMI2 pthread. The UCI candidate branch `research/v11-endgame-geometry` is isolated. Global strength screening separate, no default activation.

## Global screening (not accepted)
80 fresh games (40 color pairs, 3+0.03, corrected actual-draw runner), same candidate binary and N3 net, option on vs off, seed/opening set from corrected calibration first 40, one thread/16 MB, 4 workers. Concurrent independent time screen with 4 workers, no user PC involvement. W/D/L 18/31/31, -57.0 Elo [-106.9,-9.2], LLR -1.06, SPRT inconclusive; zero forfeits. All 80 PGNs replayed legally and actual outcomes verified. This is a negative screen despite excellent targeted conversion. Do NOT activate by default. Need investigate time/performance interaction and confirm at longer time and independent openings before any adoption. Binary SHA 56dd46af72e4c916db5851651dd5ae3202e22956779a2172159ff236503ed72a. State SHA a0ad92575d551bb75fa0775d8112cb80d04e7cd6b633c58695fa6fd6f8e69622.
