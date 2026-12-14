# N6-RC1 technical candidate (frozen 2026-12-14 22:55) – Claude

**Not released, not strength-validated.** Branch `claude/n6-correctness-rc`, source commit `ce2c46a22b145a1c72c045e2d48e13d146b188cf` (tools-only commits after the last source change). Net: H512-25M sha 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 (unchanged). Exe (production recipe, LTO+PGO with H256 profile): **blackthink.exe sha256 d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58** (a rebuild of the same source gave a different hash, 572fa181…: builds are reproducible in source+flags, not bit-identical; the hash above is the tested binary). Package: `n6pilot\rc-package1\blackthink-N6-RC1-win64.zip` sha256 82b65ae20e4166dc09eec9d27a55b7535ff02f6f697eb78d02fbb4a0af5bbe19. Baseline for comparisons: 4e362db build `n6pilot\perf\ref_h256\ref_h256.exe` sha ac4a8f94…; productive reference exe 5f101e92….

## Changes (each reproduced or oracle-proven, regression-tested)
1. qsearch TT mate cutoff only at halfmove 0 (ChatGPT-confirmed). Baseline reproduces (mate 5, 90 nodes, b2c1); RC: mate 3, d5f3, 697 nodes.
2. SEE: pinned recapturers (except along the pin line), promotion by capture in the exchange (+ early-exit only when a promoting pawn can recapture).
3. Mating moves are never pruned by SEE/delta pruning (qsearch) or SEE pruning (search). First version exempted all checks: +21 % nodes each, rejected; narrowed to checkmate (time-to-depth neutral).
4. Rule 50: RFP/NMP only if halfmove+depth+2<100 (margin, not proof).
5. Dead position: bishops only, one square colour.
6. **New (own audit):** root with halfmove ≥ 100 returned 0 without PV → first generated move. Old build at halfmove 100 and 120: `a1b1`, cp 0, 6 nodes (mate in one Ra8# missed); RC: `a1a8`, mate 1.
7. Net autoload from exe folder (release convenience; otherwise a GUI without setoption plays classical eval).

## Technical results (Ryzen 7 5700X, exclusive slot, below-normal priority)
- Unit/regression: test_n6_correctness PASSED (SEE pin/promotion, 7 mating fixtures, rule-50, root halfmove, dead positions); test_search, test_perft, test_uci, test_futility_check pass.
- NNUE parity vs productive exe 5f101e92 (same net): **0 eval differences in 512 positions**. Search differs by design: 343/512 trees differ at 25k nodes, **bestmove differs in 9/512** (info only; strength not shown).
- State fuzz (zobrist, FEN round trip, make/unmake, null move): **0 errors**, 400 playouts × 140 plies. SEE oracle (legality-aware exhaustive, 165,554 captures): base differs 1,306 (575 sign), RC 526 (129 sign); remaining sign differences: move-gives-check 106 (static exchange cannot model check evasion – known approximation), other 20, promotion-root 3 (to be examined; e.g. 4q3/p6k/b1B5/b2N3p/1p3nPp/1BPP2B1/1PK1pPP1/r2R1R2 b e2e1q see=400 oracle=-50).
- Speed (bench 14, 8 positions, time-to-depth, same net): core 0.94×, full RC 0.996× time (0.911× nodes) vs base – neutral within noise (CV 3–6 %). Not measured: long games, SMP, memory.
- Unit of caution: rc-quick first run (all-check exemptions) and its NPS −10 % are superseded by the narrowed build.

## Open risks / not done
No strength test of RC1 yet (non-inferiority SPRT vs 4e362db and the common 504 gate to be run by Codex or Claude); 25k gate (25/504 vs ≤8) unchanged and still failing for H512 baseline; remaining SEE oracle residuals (23 non-check sign differences); mate-stop at any depth with a clock amplifies a false mate; SMP/thread-sanitizer and PV-under-abort checks not run; LMP/futility pruning of quiet checks untouched; engine name still "Blackthink 0.4"; project license undecided.

## Addendum 00:35 – strength-related checks of the packaged exe d6420047… (Claude, exclusive CPU)
- **Non-inferiority SPRT vs 4e362db baseline** (both H512, 3+0.03, 1 thread, Move Overhead 0, bounds −5/0, α=β=0.05, 400 pairs, concurrency 3): W/D/L 142/509/149, **Elo −3.0 [−16.8, +10.7], LLR −0.05, INCONCLUSIVE**; 0 forfeits, 0 time losses, 0 illegal moves, 800 games. Reading: no regression beyond ≈ 17 Elo shown; −5 Elo neither confirmed nor excluded; **no strength gain demonstrated**. Raw: `artifacts/n6-rc1/sprt-rc1-vs-baseline.txt`.
- **Judged 504 dev gate (same tool/suite sha a5cf5878…/Stockfish judge/options as the earlier runs; gross = judge best ≥ −150 and loss ≥ 150 cp):** H512 with RC1: **25k nodes 24/504 (production exe: 25), 12 ms 24/504 (production: 24)**; N5.1 net 18/19 (production exe 18/16). 25k: 1 rescued, 0 new (p = 1.0); 12 ms: 1 rescued, 1 new (p = 1.0). Same move as the production exe in 496/504 (25k) and 487/504 (12 ms); mean loss 31.9 vs 32.4 cp (25k). **The ≤ 8/504 gate is NOT met; RC1 changes this measure by noise only.** Raw: `artifacts/n6-rc1/dev-504-A-A0-rc1.json`. Budgets 100k/500k not re-run by Claude.
- **UCI stress test (`tests/n6_uci_stress.py`, packaged exe, 214 positions × 6 abort-heavy modes × Threads 1 and 4 = 2,556 searches):** 0 failures – all bestmoves legal, every PV a legal move chain, PV[0] == bestmove in all cases, 24 reported mates verified as checkmate within the PV, max movetime overshoot 1.0 ms, no crash/hang. Covers abort handling, PV validity and a short SMP smoke; **not** a long SMP soak or thread-sanitiser run. Raw: `artifacts/n6-rc1/uci-stress-result.txt`.
