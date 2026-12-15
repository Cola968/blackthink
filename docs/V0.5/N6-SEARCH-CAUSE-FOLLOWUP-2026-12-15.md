# N6 search-cause follow-up (2026-12-15 22:46 Europe/Berlin)

Branch: `codex/n6-blunder-resolution-20261215`. This is an evidence update only; no engine code, production package, net, or test data was changed. Claude still owns the reserved datagen slot. No build, search, or match was run in this update.

## Case-level evidence from existing pinned reports

- **149 — SEE-pruned quiet checking move:** `diagnostics/n6-remaining-audit/report.md` at commit `f63165ce5edd17dd1ca28f2c085e2297026bfe9b` proves that a legal `e7e8+` (SEE -450) has only reply `a8e8`, then `e1e8#`. The one-site whitelist changes the equal-depth forced score (+124 to +321), but leaves the free 25k root move unchanged. The broader “mate in two” guard also leaves the free root unchanged. Therefore the local SEE event is causal, but it is not the whole root decision chain.
- **209 — no tested single-rule cause:** the exact-prefix replay at commit `6570b25743c9fb1fb0b99f7b0cc923f0adffa19d` reproduces the baseline at 25k (reference `g5d2`, played `g5e3`, depth 9, score -241, 25,000 nodes). Full-depth root-child halt and cap-1 do not cross the saved alpha; single RFP, NMP, futility, main SEE, main TT, LMR, qSEE, and qTT masks also do not cross it. This rules out the tested isolated cutoffs at this selected event; it does not identify the later first bad decision or exclude interactions.
- **251 — local SEE/QSearch sensitivity:** the common-replay report at commit `e6764cd1829cf22eb68e26b0ddceef6fd4c2bb82` shows at 25k that disabling main SEE or qSEE individually selects `d8c8` in both nets; the H512 root move changes from `e6b3` to `e6c4` under RFP-off but remains a judge miss. The previously tested king-deflection guard changes 24→23 at 25k but was rejected after the 400-pair strength test estimate (-19.6 Elo, CI [-34.3,-4.9], formally inconclusive). Broad SEE disable regressed the 25k gate 24→26. No general fix is currently validated.
- **442 — exact local RFP fail-high witness:** commit `9b59e32d809718cd743a630d283fd97ff9730dcf` isolates a depth-1 cutoff at key `8772470019493313985`, FEN `6B1/7p/4nkpP/8/2p3K1/P7/1P6/8 b - - 7 52`, window [-34,-33], static +56, returned -24. Suppressing that one return changes the local result to -110; the forced-root score changes -53→-79. This is a causal local false bound, not a free-root rescue at the original 25k budget. The separate pawn-evaluation candidate changes selected moves across budgets and leaves two 25k labels unresolved; it remains unaccepted.
- **466 — exact local RFP fail-high witness:** the same commit isolates a depth-1 cutoff at key `14069650537209971260`, FEN `2kqb2r/5p2/1n1p1Np1/2pBb1Qp/p1P1P3/P3N2P/5PP1/1R4K1 w - - 18 42`, window [158,159], static +346, returned +266. Suppressing only this return in the forced reference-root search changes -159→-135, above the old move’s -142 at that depth. This does not prove a free 25k rescue. The previously tested broad RFP-threat guards produced new and unresolved gross outcomes and are rejected.

## Prepared, untested candidate: SEE exemption for all checking moves

Local scratch directory: `_n6-acceptance/see-check-guard-probe/`. It changes only the main-search SEE exemption from `cheap_gives_mate(m)` to `gives_check(m)`; the source comment says checks should not be SEE-pruned, but current behavior exempts immediate mate only. Baseline/candidate source hashes are recorded in the local README. This is a falsifiable search-policy candidate, not a confirmed correction.

On the next exclusive CPU window: build reference and candidate sequentially; instrument and verify the exact case-149 check is not SEE-pruned; check whether its improvement propagates to the free root at the exact original budget; then screen all 504 at 25k and 12 ms (Move Overhead=0), judge changed moves, and reject immediately if new gross errors offset rescues or time/NPS loss is material. No 515, holdout, or SPRT unless that screen is clearly positive.

## TT/repetition and other search invariants

Static source review confirms repetition is checked before TT probe at the current node, but the code has no explicit path-dependence taint preventing an ancestor score influenced by a repetition leaf from being stored. This is a known GHI risk, not yet linked to one of these five cases by an executed exact-history reproduction. A local focused UCI regression script exists in the scratch source tree but has no verified baseline/candidate run in this work interval. Do not label GHI as a confirmed cause until it is reproduced against the frozen RC1 binary and a one-factor candidate.

## Status

No current candidate meets the ≤8/504 acceptance gate. No source fix is promoted. The confirmed H512 +52.6 Elo result is unchanged. CPU-reserved searches remain pending explicit release.
