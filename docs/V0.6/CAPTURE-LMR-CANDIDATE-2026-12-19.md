# CaptureLMR experiment candidate (not yet run)

**Branch:** `codex/n6-capture-lmr-screen-v2-20261219`  
**Base:** QA integration branch based on `claude/n6-v06-rc`  
**State:** implementation prepared, build and runtime testing NOT RUN  
**Networks/release artifacts:** unchanged; no champion change.

## Prior candidate disposition

| Candidate | Disposition |
|---|---|
| Staged MovePicker | Claude already has `claude/n6-staged-picker`; no duplicate implementation or stack with PR #52. |
| TT-eval reuse | Existing `TTEval` option in search candidate code; the source path exists, but no current A10W-specific result was verified here. Keep as a separately controlled later A/B. |
| Context-dependent capture LMR | Implemented on this branch, default off. |
| Reduced-depth Futility | Existing `FutLmr` option, default off. Needs a valid current-net A/B; not reimplemented. |
| Soft-time threshold | Existing `TMStopPct` is the same control as the earlier SoftTimePct proposal. The 2026-12-17 time-control screens were negative; do not repeat without a new hypothesis. |
| Root-effort secondary order | Not implemented. Existing `root_move_nodes_` is used by NodeTM, but order signal risks feedback from prior move ordering and aspiration-window retries. Requires a preregistered controlled design before code. |
| Network-specific search calibration | Not a new heuristic: use matched A10W/A11W fixed-net tests and only calibrate after a clean current-net baseline; A11W is provisional. |

## Technical hypothesis

The current search does not reduce captures. Some late captures with negative SEE may consume substantial nodes even when they fail low, leaving less of the fixed budget for later alternatives. A conservative, switchable one-ply reduction may recover nodes. A surprising reduced-search fail-high continues through the existing full-depth re-search path. This is a node-allocation hypothesis, not a proven strength gain.

The candidate is intentionally limited to late non-PV captures at depth >=4, move index >=3, excluding promotions, check evasions and checking captures, and only when SEE is negative. The resulting reduction is capped at one ply. The expensive SEE test short-circuits when `CaptureLMR=0`.

## Code and instrumentation

- Added `CaptureLMR` UCI option, default 0.
- Added opt-in `CaptureLMRTrace`, default 0; it reports the count of actual positive capture reductions in `info string` output.
- Moved `DiagNoLMR` after the integer/fractional LMR choice so the diagnostic override covers both paths; this is a prerequisite for a valid no-LMR ablation, not a production-strength claim.
- Added `tests/test_capture_lmr_source.py` and registered it with CTest. The source guard is not a runtime test.

## Required run after resource grant

1. Clean Windows configure/build; no more than two compiler jobs.
2. Run source guard and full default-off parity with identical `ucinewgame`, cleared Hash, one thread, same net/options. Compare bestmove, score, nodes, PV at fixed positions.
3. Prove the path executes: run `CaptureLMR=1 CaptureLMRTrace=1`; require a nonzero trace count on a preselected broad position set. Run `DiagNoLMR=1 CaptureLMR=1` and require zero positive reductions.
4. Fixed-node screen against the exact release baseline, then the existing quality suites; reject if net Patzer count or game quality regresses.
5. Only then request one serial time-control comparison. No SPRT result or Elo claim exists yet.

## Risks

- SEE is computed before making the move; en-passant behavior depends on `see_ge` correctly handling its flags.
- Even one-ply capture reduction can hide tactical exchanges if the reduced search fails low.
- Search effort changes with ordering, TT warmth and aspiration retries. Trace count proves path reachability, not causality.
- The one-ply re-search condition must be checked in the runtime test.
- The branch must not be merged into the release candidate without build, regression, quality and time-control evidence.
