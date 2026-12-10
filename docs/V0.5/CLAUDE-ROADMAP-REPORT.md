# Claude roadmap report (separate from Codex' `STOCKFISH-ROADMAP-PROGRESS.md` to avoid write conflicts)
Updated 2026-12-10. Rules: own code only, `main` untouched, SPRT with `claim_draw=False`, no Syzygy in the engine (nothing to disable), one change per test, no collective merges.
Elo = differences between Blackthink builds with 95 % CI, never absolute.

## Phase 1: priority chain (speed build `claude/movegen-speed`, N3, 10+0.1, `claim_draw=False`)
Order: Futility, SEEPrune (independent openings `balanced_8ply_confirm`), CorrHist, HistGravity, Cont (HistGravity+ContHist), Singular, ProbCut, LmrFrac, Hindsight; tactical regression (`faa6f79` version) after each. Every finished test is published at once to `docs/test-logs/v0.5/sprt-claimdraw-off/` by `tools/chain/publish_results.sh`.
Results: see table below (filled in as tests finish).
| Candidate | Pairs | Elo [95 % CI] | SPRT | Regression | Commit of the log |
|---|---|---|---|---|---|
| (running: Futility) | | | | | |
Older data (3+0.03, `claim_draw=True`): `docs/test-logs/v0.5/sprt-claimdraw-on/` (kept separate). Speed build: H1 (+88.7 [+52.0,+127.5] at 10+0.1, tree-identical, quiet-machine NPS x1.49 classical / x2.19 N3).

## Phase 2: correction history (branch `claude/search-p2`, 5da288a)
Audit of the existing code: tables `corr_pawn_`, `corr_nonpawn_`, `corr_cont_` are updated only for quiet or no best move with an informative bound. **Finding:** the update was not guarded against singular-exclusion searches (`has_excl`), whose best move is biased. Each extension has its own UCI option, default off:
`CorrExcl` (guard), `CorrMinor`, `CorrMajor` (tables keyed by minor/major pieces), `CorrCont2` (continuation correction on the last two moves), `Cont4` (continuation history on the move four plies back).
Verification: all off = bench 5/8 55,472 / 483,675 (identical); each option changes the node count; `test_search` has a determinism test for all five; regression set 5/5 with all on. **No strength measurement yet**: these are tested only after the base features (CorrHist, Singular, Cont) are confirmed, one option at a time.
Existing capture history, gravity and malus are not re-implemented (S5/S2 options already in the code).

## Phase 3: staged move generation
Not implemented yet. Current state: `generate_moves(noisy_only)` and `has_legal_move` (speed build) cover the quiescence search. A full MovePicker for the main search must keep: legality check, `NMP_MIN_MOVES` (uses the legal move count), mate/stalemate priority, `searchmoves`, singular exclusion and no duplicates; it changes move order, so it is a tree-changing change (perft/legality parity plus SPRT, no bit parity).

## Phase 4/5
- Lazy SMP thread safety: lockless TT, ThreadSanitizer clean at 4 threads to depth 13 (`LAZY-SMP.md`).
- Double singular extension option exists (`SEDouble`); triple/negative extensions, LMR re-search variants, adaptive NMP verification: not started.
- Regression set has only 5 synthetic positions; real Blackthink blunders must come from the owner's Lichess games.
- Found and fixed: regress.py of `faa6f79` imports `sprt`; the runner copy lives in `/home/user/regress_faa6f79/`.

## N4 reference (2026-12-10)
Net `A2-mat-h256-scratch.bnn` from `codex/n4-verified-net-2026-12-10` (f78d62c): SHA-256 `f2a1afaa...3d1` verified (matches the hand-over). BT-A2, H256, king + material buckets, SCReLU.
Speed release candidate `claude/n4-speed-rc` (0a294d9) = Codex' `c3faecf` line + `claude/movegen-speed`.
Parity with the N4 net (node counts, 1 thread): `bench 6` 93,213 and `bench 8` 363,165 are identical for `c3faecf` and the release candidate; scalar and AVX2 give the same nodes (93,213 for `bench 6`).
NPS under background load (indicative only; quiet-machine run `nps_idle_n4.sh` is queued first in the chain): `bench 8` 310,662 (c3faecf) vs 563,920 (release candidate).
All further search tests run on N4 (`tools/chain/n4_chain.sh`, 10+0.1, claim_draw off, logs in `docs/test-logs/v0.5/sprt-n4/`): Futility, SEEPrune, CorrHist, Cont, Singular, ProbCut, NodeTM, then HistGravity, LmrFrac, Hindsight. N3 results remain as preliminary evidence only.
