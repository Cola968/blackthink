# E103 original MAX-A2 full NNUE suite: N5 benchmark fixture provenance

**Read-only history and evidence audit. No code change, build, game, benchmark, or repeated test was launched for this report. Original full-suite gate remains FAIL. TTUpperHint candidate was not built or tested.**

## Actual E103 finding

Parent observed actual baseline-only session 16559 finish with exit 1 at 22:44 UTC on Dec 25, 2026. All 11 other normal tests passed, including SEE and futility. The full original NNUE test reached its own final `1 FAILED`, not a timeout. The exact local log was independently read and its SHA-256 verified:

- `base-test-nnue.log`: `eb385b3330c26355cc4c42e0dca92545e9d7d124f6f294e33ab7e46c27136dd5`.
- Actual baseline executable SHA-256: `c2f8ef2ae627113b5d6772ce7dd17a4bb52f98bbc7a8796a2ea0e178392ca32b` (independently verified locally).
- Log: all 48 original network-search accumulator-verification cases completed, 0 mismatches, balanced stack, deterministic fixed-depth, hybrid and UCI checks pass; one explicit failure: `FAIL bench 5 node count matches the frozen N5 default search (34256)`. The later out-of-range tunable check passed. The baseline was not a candidate build.
- Parent separately ran the actual original baseline executable `blackthink bench 5` and observed 34,256 nodes at this exact source and binary identity (reported total, not a new run performed by this audit).

The 238-node difference is +0.69963% of the old N5 count. It is not an Elo change, speed claim, checksum of network functionality, or proof of a new search error.

## Verified fixture lineage

1. [bb33250, frozen N5 original candidate (Dec 12)](https://github.com/Cola968/blackthink/commit/bb33250e94dbb794621753098b80a133ef0cef53): `tests/test_nnue.cpp` old blob `669c5162aa1de76b6f0ef4bc12d244075596e643`, expected 55,472 nodes (V0.4 assumption).
2. [07dd945, explicit test-only N5 re-anchor (Dec 12)](https://github.com/Cola968/blackthink/commit/07dd945df31f80405b791175ffc148d08ef46021): test diff changes 55,472 to 34,018 and wording now explicitly says “frozen N5 default search”. The [contemporaneous report](https://github.com/Cola968/blackthink/blob/07dd945df31f80405b791175ffc148d08ef46021/docs/V0.5/N5-TACTICAL-ROOT-CAUSE-2026-12-12.md) documents the measured **bb33250** Windows N5 binary and 34,018 benchmark nodes; explicitly test-only adjustment, unchanged production binary. The exact replacement file is Git blob `4d79eb7c843814c32a215b25d1369717f65e13a4`.
3. Independent GitHub blob read: the same new exact test blob `4d79eb7c843814c32a215b25d1369717f65e13a4` persists at ancestor [4e362db](https://github.com/Cola968/blackthink/commit/4e362dbc7bc46daf894ace680e2f42e33888a8b1), [cb5acfd](https://github.com/Cola968/blackthink/commit/cb5acfd5475f7fbe6e6f2ad05f4c7ea09b1b428f), [1b665bf](https://github.com/Cola968/blackthink/commit/1b665bf05f8c52f27bd58d92c457ddda4d253460), [3bef99](https://github.com/Cola968/blackthink/commit/3bef99fd1e31b4b41e75696b732b2a98bb3c0f4f), and exact MAX-A2 [39f631b](https://github.com/Cola968/blackthink/blob/39f631be163c849088ffe4aa9b77fdf59b7fd0fe/tests/test_nnue.cpp#L446-L452). The MAX baseline still evaluates `check(nodes == 34018,...)`. No fixture was edited here.
4. `bench()` itself in `src/uci.cpp` from 07dd945 (blob `2a6a6f624d0e9daa48bd72199b4396eb7df35204`) and 39f631b (blob `aba9e562184ad896feb1cd0ac6339af0861c3add`) is byte-identical after CRLF→LF normalization and trimming file-end newline (1,387 characters): same eight FENs, fresh Search each, default SearchParams, no loaded network, depth=5, sum visited nodes. Thus the fixture's old expectation, not a changed bench panel, is the demonstrated provenance mismatch.

## What changed in historical search (not a single isolated attribution)

The first-parent history from exact MAX to N5 contains intentional N6 changes in default search, independent of the present experiment:

- [d0eecd4](https://github.com/Cola968/blackthink/commit/d0eecd4e4dd3c6d35ce60c1acf6278d976edf39e): qsearch TT mate-score cutoff now uses `halfmove == 0 || !mate`, avoiding prior repetition/mate reuse hazard.
- [cb5acfd](https://github.com/Cola968/blackthink/commit/cb5acfd5475f7fbe6e6f2ad05f4c7ea09b1b428f): absolute-pin-aware recaptures in SEE, promotion recapture handling, qsearch checking-capture exemption, Rule-50 guard for RFP/NMP, dead same-colour bishops.
- [7625a46](https://github.com/Cola968/blackthink/commit/7625a46ee63b0edd2653d5b4341245f71be996a6), [757f90](https://github.com/Cola968/blackthink/commit/757f90b9d0225d2cc8b646c18fd1c162e16daea1), [aea24c6](https://github.com/Cola968/blackthink/commit/aea24c6ded4840e408c6c7c92e4df40a544de5e0), and [1b665bf](https://github.com/Cola968/blackthink/commit/1b665bf05f8c52f27bd58d92c457ddda4d253460): extend then narrow check exemptions to actual mates; SEE promotion early-exit refinement; root 50-move fix. Commit aea24c6 explicitly reports first quick results of tree changes in 510/512 positions, and 1b665bf reports an all-checks ablation cost of +21% nodes each. Those are historical commit reports, not the current eight-FEN delta. MAX default compile-time guards kQCheck/kMainCheck/kRule50/kRootHm are true unless disabled by explicit build macros; E103 used normal build flags.
- [b071194](https://github.com/Cola968/blackthink/commit/b0711943f88eb18cf196bc84f3a7a0a0cfe9676e): Singular default changed 0→1 with se_depth=8. **It cannot itself explain this depth-5 benchmark** under the pinned default search mechanics: root depth ≤5, one extra check extension per node with ordinary descent subtracting one, no other enabled pre-singular depth increase, and post_lmr compile-time 0; before a first singular extension the maximum effective depth is 6, below se_depth=8. Deeper release comparisons can change, but this is not the measured cause here.
- [7b4b47f](https://github.com/Cola968/blackthink/commit/7b4b47fab0271796593b26199c29b87169205dbb): Rule-50-aware TT mate-distance guard. [3bef99](https://github.com/Cola968/blackthink/commit/3bef99fd1e31b4b41e75696b732b2a98bb3c0f4f): advanced-search merge. [39f631b](https://github.com/Cola968/blackthink/commit/39f631be163c849088ffe4aa9b77fdf59b7fd0fe): FastCheck intended equivalent shortcut.

The cause of the test failure is the old N5 fixed expectation still embedded in a different, intentionally changed search revision. The **exact distribution of the 238 additional nodes among historical patches is not isolated** by this read-only audit. The changes above establish possible actual semantic differences at default settings; no claim that any individual one accounts for all 238, or that all changes are beneficial. In particular, do not misattribute to Singular or TTUpperHint. The total alone cannot identify correctness of engine moves.

## Historical MAX-specific independent benchmark evidence predating present work

Archived local observations Dec 23 14:24 CET (the handoff dated 14:26 CET explicitly maps MAX to 39f631b and describes TTQuietHist OFF equality). Exact two raw receipts copied byte-for-byte, with their original per-FEN score/move/node results and incidental timing preserved, not re-run:

- `bench-max-20261223.log` SHA-256 `1644a9ead9dec19c79efb95b8f7d6fdd6c1724069ee48c05e0d7c51499f4c501`.
- `bench-off-20261223.log` SHA-256 `ce9073725f5d03a6ef15eb6d8f1f935e5c8af26d83d0f8ddd45a0e2f4d73e57e`.
- Each eight-FEN result: exact same bestmove/score/nodes vector, 2,906 + 7,766 + 4,353 + 6,628 + 1,246 + 5,916 + 5,418 + 23 = **34,256**. No new measurement or external rating.
- Historical existing MAX executable SHA-256 `c25055fd7a34a350e1d3a0bb806cfea860b9560f99e62466d0713284b82374bb`; exact historical log and contemporaneous source handoff identify MAX, although this raw log itself does not contain an executable SHA. E103 exact-source rebuilt baseline independently confirms 34,256. E078 previous QAC run also reported same original N5 test failure; it is therefore not evidence QAC introduced the mismatch.
- Both archived files' eight output lines have exact equality (timing lines excluded); their distinct full SHA values are retained rather than falsely claiming whole-log identity.

## Disposition: original gate remains FAIL

E103 original complete suite is 11 other tests PASS and 1 suite FAIL due original bench assertion. **No candidate admission, no promotion, no games, no Elo.** Do not rewrite `34018` or waive the gate. The original fixture is a regression signature for frozen N5 and its original observed failure remains part of the record.

A separately pre-registered MAX-specific technical contract may be justified by the independently recorded Dec 23 exact eight-FEN vector (not a post-hoc invented target), but only after explicit coordinator/owner decision on the change of baseline contract. If allowed later, retain/report original N5 result; require the unchanged full NNUE tests independently reported, exact current-source control reproduction of the eight-FEN move/score/node vector, original-vs-candidate OFF exact parity, and no unknown/new failures. It must not be relabeled original full suite PASS or silently replace the existing gate. No such decision, patch, test rerun, additional search hypothesis, or execution made here.

0 EUR, PC off, no main merge, no Champion.
