# V0.4 candidates — preparation for independent acceptance (Codex)

> **Final status (2026-12-07): campaign closed.** Selected candidate `f1` (rfp + seeq + hist), release-candidate branch
> `claude/blackthink-v0.4-rc`. All other candidates below were measured and are not part of it. Full results and the
> decision logic: `docs/V0.4/FINAL-REPORT.md`, `docs/V0.4/RESULTS.md`. The tables below are the original plan and
> evidence at the time of writing.

Branch `claude/search-v04` (base: V0.3 head `98bab26`, search identical to the V0.3 final `a9df59a`).
Nothing here is accepted, nothing is merged into `main`. Strength columns stay empty until a
measurement exists; there are **no strength claims** in this document.

## Frozen reference
`ref` = `98bab26` (bench 5: 182023 nodes). If the V0.3 acceptance asks for changes, the reference is
re-frozen on the corrected V0.3 and every candidate is re-measured.

## Candidates (one commit each, cumulative in this order)
| # | Commit | Binary id | Change |
|---|---|---|---|
| 1 | `8f73be7` | `rfp` | Reverse futility pruning |
| 2 | `8b3ed66` | `seeq` | SEE pruning of losing captures in qsearch (+ SEE module 39982ad) |
| 3 | `20f25e2` | `seeo` | Losing captures (SEE<0) ordered after quiet moves |
| 4 | `e1021b1` | `hist` | History with gravity and malus |
| 5 | `fae06a8` | `cont` | Continuation history (1/2 ply) |
| 6 | `345689e` | `lmrh` | History-dependent LMR |
| 7 | `087eae2` | `sing` | Singular extensions with multi-cut (depth >= 8) |
| 8 | `63d29b5` | `corr` | Multi-table correction history (pawn / non-pawn per side / previous move); off in pawn endings |
| 9 | `70f1d28` | `capt` | Capture history in capture ordering |
| 10 | `f8f0542` | `cnt` | Counter-move heuristic |

All planned techniques are implemented. Negative finding during development: the first correction-history
version (no pawn-ending guard) failed the regression tests 'Fine #70 within 4M nodes' and 'pawn ending with
null-move pruning'; the committed version passes (see commit message `63d29b5`).

## Evidence that exists now (correctness only)
| Binary id | bench 5 nodes | ctest (perft, search, uci, see) | Sanitizers |
|---|---|---|---|
| ref | 182023 | pass (V0.3 record) | pass (V0.3 record) |
| rfp | 105281 | pass | pending |
| seeq | 55472 | pass | pending |
| seeo | 53911 | pass | pending |
| hist | 54725 | pass | pending |
| cont | 54476 | pass | pending |
| lmrh | 54476 | pass | pending |
| sing | 54476 (bench 10: 3385005 vs 2161843 for lmrh) | pass | pending |
| corr | 54496 (bench 10: 3218720) | pass | pending |
| capt | 54328 (bench 10: 3337298) | pass | pending |
| cnt | 54345 (bench 10: 4335765) | pass | pending |

SEE was verified differentially against an independent python-chess implementation (`tests/test_see.py`).
Known risk found during development (negative result, documented): history-LMR with divisor 5000
failed the regression tests "Fine #70 within 4M nodes" and "pawn ending with null-move pruning"
(over-reduction of king moves); the committed divisor 8192 passes all tests.

Sanitizers: the branch head (`22f803e`, all candidates incl. `sing`) passed ASan/UBSan (ctest 4/4) and TSan (`test_uci`); logs in
`docs/test-logs/v0.4/sing/`. Intermediate commits were only run in Release (`pending` above = not run separately).

## Measurement plan (`docs/V0.4/queue.json`, run with `tools/run_campaign.py`)
- **M1–M10 marginal:** each candidate vs its predecessor, SPRT H0 0 / H1 +10 Elo, up to 400 pairs, 3+0.03.
- **C1–C10 cumulative:** each candidate vs `ref`, SPRT H0 0 / H1 +20 Elo, up to 400 pairs, 3+0.03.
- Conditions identical to the V0.3 campaign (opening file in order, concurrency 3, default Hash, 1 thread).
- Decision rule: **adopt** only if the marginal run passes (H1) and the cumulative result is not worse than
  its predecessor; **reject** if the interval lies entirely below 0 (regression) or a test fails;
  **neutral/inconclusive** (H0 or no decision, interval contains 0) is documented and not adopted unless the
  commit is a prerequisite of a later adopted step (e.g. the SEE module). A positive marginal result needs an
  independent confirmation (fresh openings with another seed, 10+0.1) before it is kept.
- Reporting: relative Elo, one decimal, 95 % interval; the `ordered-replay` decision of `tools/sprt.py`
  is the sequential decision (see `tools/sprt_replay.py`).

## For the reviewer
1. Rebuild each commit, compare the bench column, run `ctest` and `tools/run_tests.sh`.
2. Review points: RFP guards (not in check / PV / near mate scores), SEE correctness (`src/see.cpp`, incl. en
   passant, promotions, pins are ignored by design), qsearch pruning never applied when in check, history and
   continuation-history bounds (int16 table, gravity update), stale `stack_piece_` entries (set before every
   descent incl. null move), LMR clamp `[0, depth-2]`, singular extension (exclusion search re-enters
   `negamax` at the same ply: no TT cutoff / store / null move while excluding, `excluded_` reset before the `stop`
   check, no second check extension, bounded by `ply < MAX_PLY/2`).
3. Reproduce at least one marginal run with your own openings and report hardware, compiler, TC, W/D/L, Elo with CI.
