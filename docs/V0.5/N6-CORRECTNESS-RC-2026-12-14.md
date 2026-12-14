# N6 correctness release candidate – change list and verification status (Claude, night 2026-12-14/15)

Branch `claude/n6-correctness-rc` (base: 4e362db + qsearch TT-mate guard). H512 net frozen. **Status at 22:10: source changes only; nothing built or run (Codex owns the CPU slot). No behaviour, speed or strength claim yet.** Each item is minimal and separately revertible.

| # | Change | Source of finding | Regression |
|---|---|---|---|
| 1 | qsearch: TT mate-score cutoff only at `halfmove == 0` (the TT bucket is shared for halfmove < 64, so a mate proven without a repetition cycle cut off positions where the opponent can repeat) | ChatGPT report (confirmed reproduction) | `tests/regression/n6_mate_repetition.py` (baseline must fail, patched pass) |
| 2 | SEE: absolutely pinned pieces cannot recapture except along the pin line; pawn capturing onto the last rank inside the sequence nets "pawn at risk" (gain queen−pawn, queen at risk) | ChatGPT report (pinned f6 knight, promotion recapture) | `test_n6_correctness` + 6 mating fixtures |
| 3 | Checking captures are never pruned by SEE or delta pruning in qsearch, nor SEE-pruned in negamax (static exchange cannot see that a recapture is illegal when the move gives check, e.g. discovered check Nxe3+) | ChatGPT report; own extension to the main search | fixtures (qsearch must find mate) |
| 4 | Rule 50: RFP and NMP only if `halfmove + depth + 2 < 100` (null move resets the clock; static bounds are invalid near the boundary) | ChatGPT report (guard is a margin, not a proof) | `test_n6_correctness` rule-50 cases |
| 5 | Dead position: bishops only (no knights/pawns/rooks/queens), all on one square colour, on either side | ChatGPT report | `test_n6_correctness` (opposite colours and KNN v K stay not dead) |
| 6 | **New, found by reading:** `negamax` returned 0 at the ROOT when `halfmove >= 100` (draw claimable but not enforced): no PV, depth 0, the engine played the first generated legal move. Now only for `ply > 0` | own audit | `test_n6_correctness` (halfmove 100/120, mate in one must be played) |

Not taken: broader negamax TT-mate patch (regresses the mate-in-16 zugzwang test), blanket disabling of pruning, any retraining.

Tools: `tests/n6_oracle_fuzz.cpp` (zobrist/FEN/make/unmake/null state fuzz + legality-aware exhaustive SEE oracle, to be run on the base and on this source), `tools/n6_rc_acceptance.py quick|sprt`.
Audit status (read, not yet fuzzed): make/unmake/null-move state restoration, zobrist (ep relevance, castling), repetition rules, TT xor-protected slots (lock-free, torn pairs = miss), mate-score conversion, singular exclusion/TT store, PVS re-search windows, aspiration; no further defect shown by reading. Not covered: Syzygy (not part of this source), SMP races beyond the TT (needs a thread sanitiser run), PV validity under stop.
Open risks: the mate-stop `abs(score) >= MATE_BOUND` at any depth with a clock (amplifies any false mate); LMP/futility-style pruning of quiet checking moves is unchanged.
Acceptance (all needed before adoption): oracle/fuzz clean or all differences explained; regression positive on RC and negative on base; test_search/perft/uci/futility pass; NPS ≥ −1 %; 504 fixed-node diff listed; non-inferiority SPRT vs 4e362db build; Windows package smoke.
