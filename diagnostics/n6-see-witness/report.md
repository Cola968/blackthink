# N6: single-cutoff causal proof and strict king-deflection guard — 2026-12-15

## Concrete defect, not parameter speculation

Base RC1 ce2c46a22b145a1c72c045e2d48e13d146b188cf. Parent diagnostics e6764cd1829cf22eb68e26b0ddceef6fd4c2bb82. Both exact networks listed in parent report; same 1-thread, 128 MB hash, frozen 504 suite. No release defaults changed.

In original case 251, after the path leading to FEN
```
r5k1/1p2pp1p/1p2b1p1/8/4P3/1Nr2PP1/RKP3BP/7R b - - 0 20
```
(64-bit key 17926692225489040579), Black's Rc2+ (c3c2, raw move 17042) is rejected by qsearch's SEE = -400. This is the intended same-square material exchange calculation but is an unsound move-pruning decision: Rc2+ Kxc2 Rxa2 (and potentially Rxg2), a king deflection across two different target squares. There are three legal evasions Kxc2, Kb1, Ka1. The normal qsearch with only Rc2 retained gives the same score as all-SEE-off, not merely a different PV.

| H512 isolated qsearch, exact reached FEN | Normal | Only Rc2 admitted | All qSEE disabled |
|---|---:|---:|---:|
| Original window [-40,154] | -271 (false fail-low) | +437 (fail-high) | +437 |
| Wide window | -271 | +462 | +462 |

The 733 cp difference in wide window is dramatic; these are selective engine scores, not true exact minimax. Stand pat at original traced cut is -279. The actual original node is reached at ply 4 during early iterative deepening; repeated root progress propagates its value into the iteration history.

Independent SF11 1M/5M: unrestricted selects c3c2 (+238/+272 cp); forced c3c2 +219/+270, forced c3b3 -728/-734. See raw logs. Same supplemental judge as parent, NOT official SF19.

## Necessary and sufficient intervention for case 251

Forced d8c8 depth7, cap 2M: 149 runs, including 59 distinct baseline negative checking-capture sites and 88 sites from qchecks. Baseline -251; all qchecks -3. Exactly one single-site inclusion (key 17926692225489040579, move c3c2) reaches -3; excluding this site alone from all-qchecks restores -251. Other single-site inclusions did not reach -3.

Free 25k root: 1206 runs, 407 unique baseline sites and 797 qchecks sites. Baseline e6b3 depth7 -177; all qchecks d8c8 depth8 -51. The **only** single-site inclusion that changes bestmove is c3c2 at that key; it exactly reproduces the all-qchecks result. The **only** single-site exclusion that restores the wrong root decision is that same key/move. This is a causal proof for one specific gross error; not a claim about all other N6 errors.

## General guard, no position-specific logic

The broad diagnostic qchecks admits every SEE-negative check, causing a known regression (62). A narrower guard only considers a legal checking capture, tests direct legal king recapture, then tests a separate profitable capture that compensates the material sacrifice. The **strict** guard additionally requires the secondary victim to have been adjacent to the king before the recapture and no longer adjacent afterwards — actual deflection of a king defender. Normal qsearch still searches all evasions; guard never assigns a speculative score or prunes anything extra. Uses existing movegen/SEE, no third-party code.

Implemented opt-in UCI option `GuardQSEEKingDeflection` (0 default, 1 strict). Diagnostic switches remain default-disabled. Exact test with the public parameter on both nets:
- H512 RED -271 vs STRICT +437 for original window; full-window -271 vs +462 (same as no qSEE); root e6b3 -> d8c8, depth7 ->8 at 25k.
- H256 RED -148 vs STRICT +347 for original window; full-window -148 vs +349 (same as no qSEE); root e6c4 -> d8c8, depth7 ->9 at 25k.

## Frozen 504 quality screen

1008 searches for broad two-target deflection (mode 1), 1008 for strict (mode 2). Strict results:
- H256 baseline 18 gross; exactly two moves changed (251 and 356); 17 known gross, 1 unknown; no new known gross.
- H512 baseline 24 gross; exactly two moves changed (8 and 251); 23 known gross, 1 unknown; no new known gross. Case 62 is unchanged (the broad guard's regression is removed).
- Only ONE distinct pending official judge pair: case 251 d8c8 for BOTH nets (strict-504-pending.jsonl). Supplemental SF11 confirms no gross at both 1M/5M. Official SF19 must judge it. Until that is done the official totals are 17–18 and 23–24, not a confirmed improvement on the official metric.
- No 12ms, independent holdout, speed or SPRT result yet. Do not merge to main or deploy based on this finding alone.

Reproduce with g++ -std=c++20 -O3 -march=x86-64-v3 -pthread -Isrc, linking src/{search,eval,evaluator,nnue,position,movegen,tt,see,sha256}.cpp to tools/n6_see_witness.cpp, tools/n6_see_local_probe.cpp, tools/n6_see_deflection.cpp or tests/test_n6_see_deflection.cpp. Witness CLI: net case251.tsv root|forced output-prefix. Local probe and regression CLI: net. Screen CLI: net H256|H512 diagnostics/n6-eval-role/suite.tsv strict. Summarize via summarize_strict.py. The optional fourth argument deflect runs the broad arm. Current UCI guard initially off. Run official judge on strict-504-pending.jsonl, then same 504+independent 515 at 12ms and 25k, speed/profile and strength non-regression SPRT before release. RC1 itself not modified.
