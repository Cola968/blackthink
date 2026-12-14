# N6 targeted qsearch TT-mate guard – integration branch and acceptance plan (Claude, 2026-12-14)

Source of finding: independent verification by ChatGPT (`chatgpt/n6-independent-verification-20261214`, `N6-CONFIRMED-TT-MATE-REPETITION-BUG-2026-12-14.md`). **Status: patch integrated on this branch (base 4e362db), compiles (`-fsyntax-only`); NOT yet built, reproduced, tested or measured here – the exclusive CPU slot belongs to Codex.** H512 net frozen, no training, `main` untouched, fix not adopted.

Patch (2 lines, `src/search.cpp` qsearch TT probe): a TT cutoff whose score is a mate score (|score| ≥ VALUE_MATE_BOUND) is accepted only if `halfmove == 0`; TT move ordering is kept. Reason (from the report): the TT key contains board and halfmove bucket but no repetition context, so a mate proven without an earlier repetition cycle cut off a position where the opponent has a drawing repetition. The broader negamax patch is NOT taken (reported to break the existing mate-in-16 zugzwang test).
Regression: `tests/regression/n6_mate_repetition.py <engine> <net>` (from the report; baseline must exit 1, patched exit 0: depth 2, mate 3, bestmove d5f3).

Acceptance (all required before adoption; `tools/n6_qmate_acceptance.py`):
1. `quick` (≈10 min exclusive): reproduce on the baseline build (4e362db, production recipe) and show the patched build passes; test_search (incl. mate-in-16 zugzwang), test_perft, test_uci, test_futility_check on the patched source; NPS A/B bench 14 ×9 (accept if no loss beyond noise, ≥ −1 %); fixed-node 504 dev comparison (differences allowed only in positions with mate-score cutoffs; every difference listed and judged; 515 holdout not used).
2. `sprt` (≈30–40 min, separate window): pre-registered non-inferiority SPRT vs baseline, both H512, 3+0.03, 1 thread, Move Overhead 0, elo0 −5 / elo1 0, α=β=0.05, ≤400 pairs. A bug that triggers rarely cannot show a positive Elo here; the test only protects against regressions. INCONCLUSIVE ⇒ no regression shown, none excluded ⇒ owner decides.
3. Not claimed: that this is a complete graph-history-interaction solution (the report states it is not), or any strength gain.
