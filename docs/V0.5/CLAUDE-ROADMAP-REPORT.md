# Claude roadmap report (separate from Codex' `STOCKFISH-ROADMAP-PROGRESS.md` to avoid write conflicts)
Updated 2026-12-10. Rules: own code only, `main` untouched, SPRT with `claim_draw=False`, no Syzygy in the engine (nothing to disable), one change per test, no collective merges.
Elo = differences between Blackthink builds with 95 % CI, never absolute.

## Phase 1: priority chain (speed build `claude/movegen-speed`, N3, 10+0.1, `claim_draw=False`)
Order: Futility, SEEPrune (independent openings `balanced_8ply_confirm`), CorrHist, HistGravity, Cont (HistGravity+ContHist), Singular, ProbCut, LmrFrac, Hindsight; tactical regression (`faa6f79` version) after each. Every finished test is published at once to `docs/test-logs/v0.5/sprt-claimdraw-off/` by `tools/chain/publish_results.sh`.
Results: see table below (filled in as tests finish).
| Candidate | Pairs | Elo [95 % CI] | SPRT | Regression | Commit of the log |
|---|---|---|---|---|---|
| Futility (N3, speed build, confirm openings, 10+0.1, claim_draw off) | 140 | +83.5 [+50.1,+118.4] | **H1 accepted** (LLR +2.85) | 5/5 | `2c09d4b` (`sprt-claimdraw-off/`) |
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

### N4 speed release candidate: quiet-machine NPS and parity (7 alternating runs, `docs/test-logs/v0.5/NPS_idle_n4.txt`)
`bench 8` with the verified N4 net, single thread, shared 4-vCPU cloud VM, no SPRT running.
| Build | AVX2 NPS median (min..max) | Scalar NPS median | Nodes |
|---|---|---|---|
| Codex `c3faecf` | 295,256 (257,016..330,450) | 237,207 | 363,165 in all 28 runs |
| `claude/n4-speed-rc` (0a294d9) | 557,001 (535,641..574,628) | 361,718 | 363,165 in all 28 runs |
Ratio of medians: AVX2 x1.89, scalar x1.52. Node counts identical in every run and between scalar and AVX2 (functional parity). The ranges of the two builds do not overlap. The VM is noisy (the old build varies by 28 %), so the ratios are indicative; the Elo at equal time decides.
Parallel N3 evidence for the same speed-up: SPEED3 +88.7 [+52.0,+127.5] (10+0.1, `claim_draw=True`). A `claim_draw=False` N4 strength confirmation of the speed build is not queued separately because its tree is identical; it follows implicitly in every N4 SPRT against the same binary.
N3 Futility confirmation (confirm openings, 10+0.1, `claim_draw=False`), still running at 100 pairs: +86.9 [+46.4,+129.8], LLR +2.03 (bound 2.94).

## N4 campaign order (owner 2026-12-10; N3 experiments stopped)
One test binary for all single-option SPRTs: `claude/n4-test-bed` (cf2a36f) = `claude/lazy-legal` + `claude/time-mgmt` + `claude/search-p2` options + PR #33 post-LMR arms (cherry-picked commit 17a8ef6, only its source changes) + new `QDelta`. All options default off: bench 5/8 = 55,472 / 483,675. It is a test binary, not an adoption; every option is judged on its own SPRT (10+0.1, paired, claim_draw off, N4 H256 net).
Order: LazyLegal (own build `claude/lazy-legal`, running), Futility, CorrHist, Cont (HistGravity+ContHist), QDelta, Singular, ProbCut, PostLMR=1, PostLMR=2, SEEPrune, NodeTM. Then the combination of the winners, CorrExcl / CorrMinor / CorrMajor / CorrCont2 / Cont4 relative to the confirmed correction history, double singular.
- PR #33 (post-LMR deeper/shallow trial): default-off candidate, PostLMR=1 (deeper) and =2 (shallow trial) tested as separate arms. At bench 8 with N4 the node count is unchanged (363,165), the conditions (depth >= 5, reduction >= 2) are rarely met at that depth; the SPRT decides.
- PR #31 (N5 staged protocol, SMP acceptance): doc only. The relevant gates for Lazy SMP: the 64-byte TT cluster change in the N4-Fast line was single-threaded, so my lockless-slot TT (`claude/lazy-smp`) has to be ported and re-verified (TSAN, stop/ponderhit stress, helpers must not overwrite a stronger completed PV) before it is combined. Ryzen scaling stays with Codex.
