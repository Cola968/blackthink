# N6 search candidates: correction, context, singularity
Parent: 3eac1d36ce0a3b3cd3e3174577cd2a4b94f455de.
Development on chatgpt/n6-threat-v2 only; no N5.1 change, release, or Elo claim.

## Independent experimental switches
All new switches default off except CorrLimit, whose default is the old 64 cp.

| Switch | Prerequisite | What changes |
|---|---|---|
| CorrKeysV2 | CorrHist + CorrMinor | Role/colour-separated complete minor-piece bitboards. The old OR and shift structurally alias positions, even before ordinary table collisions. Reset minor history when switching schemas. |
| CorrBoundSafe | CorrHist | Only train a lower bound above the corrected static score (upper below); exact results still train. A bound on the wrong side of the current corrected estimate cannot justify moving that estimate toward the bound. |
| CorrLimit=127 | CorrHist | Permit wider residuals (max 127 cp protects the signed int16 fixed-point representation). Clamp on read after a parameter change. |
| CorrQSearch | CorrHist | Apply existing correction to stand pat outside check when both sides have non-pawn material, clamp outside mate range. No quiescence learning is added. |
| Cont4 | ContHist | Enable the already prepared four-ply continuation table; same 1/2-ply context tables remain. |
| ContSkipNull | ContHist | Never learn or score a continuation through a null move. Current and previous actual moves still usable. |
| CounterMove | none | Learn a quiet beta-cutoff response indexed by previous piece and destination, order it below killers and above ordinary history, clear at new game. No illegal move injection. |
| SingularDouble | Singular | Strongly singular non-PV moves get two plies total extension, at most two such extensions active on a recursive path and bounded by ply/depth. PV and borderline moves retain one. |
| SingularPVSafety | Singular | Preserve parent PV and static-evaluation context over same-ply exclusion verification. |
| PostLMR=1/2 | normal LMR | Expose existing disabled deeper/shallower confirmation candidates separately. A shallower fail-high is still re-searched at normal depth. |

Technical changes independent of experimental search policy:
- Cache correction key indices once per node, reuse for learning after make/unmake.
- Allocate the 1,179,648-byte second continuation-correction table only when needed.
- Restore diagnostics disabling LMR for fractional reductions as well.
- Modernize the existing N5 history regression to actual runtime switches and register it in CTest.
- All history and extension-budget state is worker-local. No shared mutable history.

## Evidence (isolated Linux, GCC 14.2, C++20 -O2 -pthread, classical evaluation)
- 45 N6 search checks, 51 earlier threat checks, 3 N5 history checks pass.
- Existing Perft, Search, UCI, Futility tests pass.
- N6 targeted tests include an all-option-on interaction search, legal best move, board and extension-budget restoration.
- Fixed depth 8, exact move/node/score parity vs parent with all defaults (303458 nodes),
  all previous threat candidates (283147), legacy four-part correction/history (294551),
  and singular/fractional LMR (245021).
- Individually selected classical smoke arms, same parent options, fixed depth:
  | Arm | Depth | Parent nodes | Candidate nodes |
  |---|---:|---:|---:|
  | CorrKeysV2 | 8 | 311312 | 311312 |
  | CorrBoundSafe | 8 | 311315 | 311390 |
  | CorrLimit=127 | 8 | 311315 | 312199 |
  | CorrQSearch | 8 | 311315 | 296739 |
  | Cont4 | 8 | 293806 | 298778 |
  | ContSkipNull | 8 | 293806 | 293805 |
  | CounterMove | 8 | 303458 | 297118 |
  | SingularDouble | 10 | 1327729 | 1424384 |
  | SingularPVSafety | 10 | 1327729 | 1327729 |
  | PostLMR=1 | 8 | 303458 | 303458 |
- Combined all options smoke: depth 10 bench 1179464 nodes. 1/4-thread UCI startpos
  depth 10 completed with e2e4; actual 4 workers reported.
- These measurements are not production NNUE NPS, Elo, or a blunder-quality test.
  Equal small bench signatures can occur despite distinct fixture-verified behavior.

## Gate sequencing for the user's active development
First rebase/cherry-pick onto the accepted N5.1/N6 search with matching net.
Run CTest, production NNUE parity and unchanged independent tactical/holdout
suite, then time-SPRT for each candidate against the current accepted parent.
Priority: CorrHist parent qualification; CorrBoundSafe; CorrKeysV2 (with
CorrMinor); CorrLimit; CorrQSearch; ContHist parent qualification; CounterMove;
Cont4/ContSkipNull; Singular parent qualification; SingularPVSafety;
SingularDouble; PostLMR. Parent gates are prerequisites, not presumed wins.
Do not enable the all-on smoke combination in a release automatically.
No local Windows process, tag, or deployment was started.

ASan + UBSan: all 45 N6 checks (including combined interaction search) passed with
halt_on_error=1. Leak checking disabled because sandbox ptrace prevents LSan.
