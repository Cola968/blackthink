# Codex CPU Performance Masterplan

Status: 2026-12-23  
Baseline: claude/n7-overdrive-max at 39f631be163c849088ffe4aa9b77fdf59b7fd0fe  
Scope: CPU performance and search quality on Ryzen 7 5700X. No builds, matches, benchmarks, GPU work, champion changes, or Holdout tuning are authorized by this report.

## Current evidence

- LATEST.md points to the 2026-12-22/23 night report. MAX-A2 vs champion passed at 30+0.3: 222 games, W/D/L 55/157/10, +71.4 Elo [ +49.8, +93.6 ], zero forfeits. Internal comparison, not a CCRL rating.
- Fixed-node MAX-A2 had +68.6 Elo in the earlier report; do not add it to the time-control result.
- H768 v2 vs H512 fixed nodes: 2,000 games, -6.8 Elo [ -17.0, +3.4 ]; no advantage established. This result is not a tuning target.
- Night games/openings are explicitly Holdout and excluded from training, data generation, relabelling, and direct tuning.
- StagedPicker NPS result is withdrawn: in MAX-A2 the path is gated on BadCaptOrder == 0, while MAX-A2 sets BadCaptOrder=2. Even when entered, score_moves still scores all moves. The former test did not establish activation or performance. Do not schedule that test under current MAX-A2.
- Lazy accumulator: reported NPS values are below measurement resolution and the old run lacked activity counts. No speed gain is established; inspect deferred/materialized counters before spending benchmark time.
- Existing build scripts measured in the audit use optimization/PGO, but committed CMake has no Zen 3 -march or LTO profile. MAX runner/profile scripts are outside this source branch; obtain their exact hashes and PGO provenance before comparing.

## MAX-A2 implementation snapshot

MAX-A2 reported configuration includes PawnHist, ContHist, CaptHist, BadCaptOrder=2, IIR, TTEval=2, Razor, LmrAdapt, LmrHist, HistPrune, and FutLmr. These values are not all CMake defaults.

- src/search.cpp:200-236: score_moves fully walks the generated list; captures may run see_ge(pos_, m, 0). Pawn History contributes to quiet ordering.
- src/search.cpp:676-688: History pruning and hist_score use butterfly + optional continuation history but omit Pawn History; this is a concrete, isolated candidate, not a confirmed strength defect.
- src/search.cpp:686: SEE pruning can run another SEE with a depth-scaled threshold after the ordering SEE. Reuse is safe only where the threshold implication is proven; never substitute a 0-threshold false result for a negative-threshold query.
- src/evaluator.cpp:95-115: with king buckets enabled, every push copies 12 piece bitboards and applies deltas before checking whether the moving king actually changes bucket. The bitboards are only consumed by finny_refresh on a bucket-changing king move. This is a plausible semantics-preserving optimization.
- src/nnue.cpp: AVX2 kernels are target-attributed for GCC/Clang x86-64 and runtime-dispatched. Scalar functions are the reference. Do not infer Windows/MSVC SIMD activation from the source annotation alone; confirm compiler and binary dispatch in the later test window.
- src/tt.hpp: 16-byte single-entry slots, full-key verification and lock-free XOR-key/data storage. src/tt.cpp has no prefetch in this branch; an eval cache would affect table density and remains lower priority.
- The MAX-A2 source branch caps MAX_HIDDEN=512; H768 inference comparisons require the separate wide-compatible engine source and its exact net hash.

## Three selected candidates

| ID | Candidate | Hypothesis | Type | Status | Risk |
|---|---|---|---|---|---|
| CPU-01 | Build snapshot only on king-bucket transition | Avoid 12 bitboard loads plus delta work for non-king moves and within-bucket king moves; preserve accumulator output bit-for-bit | Exact performance | Static review only; implementation/test commit pending | Low, but make/unmake and mirror bucket crossings require regression |
| CPU-02 | Reuse threshold-0 SEE result when logically sufficient | Avoid repeated SEE in qsearch and main search where a previously proven SEE >= 0 implies the later non-positive threshold. Recompute for unknown/false cases | Exact performance | Static review only; implementation/test commit pending | Medium: threshold sign, promotions, checkmate exemptions, pick-array swaps |
| SEARCH-01 | Pawn History in LMR and History Pruning behind a new default-off gate | Apply an already-computed ordering signal to reductions/pruning that currently omit it; test whether this improves node allocation | Search change | Static review only; implementation/test commit pending | Medium: interaction with HistPrune, LmrHist, saturation and order history |

Build flags remain a separate later matrix: baseline, x86-64-v3, znver3, with/without LTO, with the current PGO profile rebuilt per exact binary. Do not mix it into the three source candidates or reuse stale PGO data.

## Candidate regression and activity matrix

| Candidate | Functional checks | Activity proof | Performance/strength test | Current state |
|---|---|---|---|---|
| CPU-01 | A3/A2 evaluator incremental vs full refresh; non-king, same-bucket king, crossing king; mirror; castling, EP, promotion; scalar/AVX2 parity | Existing refresh counter stays unchanged for non-transition moves and increments on a real bucket transition | Repeated paired fixed-work wall-time/NPS after parity; no match unless search differs | NOT RUN |
| CPU-02 | Compare cached and uncached SEE predicates over all legal captures on fixed positions, including EP, promotions and check evasions; protect threshold <= 0 implication | Count direct SEE calls vs safely reused answers in diagnostic/test build only | Fixed-node bestmove/score/PV/nodes parity; paired runtime timing after lease | NOT RUN |
| SEARCH-01 | Default-off tree parity; unit/integration test shows nonzero PawnHist reaches both history-prune and LMR calculations when enabled; verify reduction bounds and history reset | Candidate counters for PawnHist contribution / reductions changed, diagnostic build only | Fixed-node screen, then fresh-opening TC-SPRT if useful | NOT RUN |
| SEARCH-02 | Verify default-off parity; only late bad-band non-promotion captures at non-PV nodes may receive a bounded reduction; compare integer/fractional caps and `DiagNoLMR` | `capture_lmr_uses_` must be zero with `CaptureLMR=0` and nonzero in the targeted regression when enabled | Separate fixed-node screen; if promising, fresh-opening TC confirmation | IMPLEMENTED / NOT RUN |

## Common acceptance protocol

1. Freeze exact baseline and candidate source, binary, network SHA-256, compiler/version/flags, UCI options, hash, threads, and position manifest.
2. Run the relevant functional regression tests. No green status until executed.
3. For CPU-only candidates, establish deterministic parity on at least 100 positions at 200k nodes and compare bestmove, score, PV and nodes. Then run alternating paired fixed-work wall-time measurements with warm-up, exclusive lease, fixed affinity, at least 20 pairs, and report median/dispersion plus paired bootstrap CI. Include an A/A control because previous nominally equivalent builds differed 2.7%.
4. For SEARCH-01, parity is not expected when enabled. Use fresh paired openings and the agreed staged fixed-node screen; only a useful screen can proceed to exclusive TC SPRT.
5. Do not pool or directly tune on the 22/23 December Holdout. Do not sum isolated Elo changes.
6. No candidate is integrated into MAX-A2 or a champion based solely on code review, NPS, or diagnostic suite.

## Resource and ownership boundaries

Claude owns GPU/NNUE/H768/DataForge and the central queue. Codex will keep source candidates and this report on isolated branches. Builds and measurements require a slot recorded by Claude/resource manager. No parallel benchmarks, GPU work, trainer changes, release-default changes, or merges.

## Open coordination items

- Confirm exact MAX-A2 binary/build-script SHA, compiler, PGO profile source and active UCI configuration from the owner of the run.
- Confirm an exclusive CPU slot for sequential builds and tests. No slot has been requested/used in this report.
- Clarify priority if the compact external calibration or MAX-A2 time-control series competes for resources.


## Codex implementation update — 2026-12-23

The three selected candidates now have isolated source branches. All are **IMPLEMENTED / NOT RUN**; no build, unit test, benchmark, or match was started.

| Candidate | Branch and latest commit | Change | Test evidence | Status |
|---|---|---|---|---|
| CPU-01 | `codex/nnue-push-bucket-guard-20261223` — `46d034e26abd55d5cb9bc61fc87293ffc8556acf` (includes implementation `b47df6dfff925e297439ba166f0e34f7cd387579)) | Guard the 12-piece-bitboard snapshot in evaluator push so it is constructed only when a king actually crosses a bucket; test non-king, same-bucket and crossing moves on both sides, mirrored and unmirrored. | Static review only. Existing refresh counter is asserted by the new test; not run. | IMPLEMENTED / NOT RUN |
| CPU-02 | `codex/see-reuse-qsearch-20261223` — `09e10b821dccef7f7b9fe1550bcf2bda27f10be7` | Reuse the QSearch filter's known nonnegative SEE result in capture ordering. Negative SEE retained only for mate-check still recomputes; in-check evasions remain unknown. | Default-off `DiagSEEReuse` counts actual QSearch reuse; regression runs QSearch and asserts count > 0, plus cached/uncached ordering-score parity. Not run. | IMPLEMENTED / NOT RUN |
| SEARCH-01 | `codex/pawnhist-lmr-signal-20261223` — `7b303a8e428b998b795f2d344d64f77225c114e2` | Add default-off UCI `PawnHistSearch`; with existing `PawnHist=1`, its signal contributes to HistPrune and LMR; move ordering is unchanged. On `7b303a8` the focused `search` CTest PASS log explicitly reports default-off behavior and contribution at real LMR and HistPrune nodes. Full CTest was 11/12 because of the baseline-identical `nnue` failure. No strength screen run. | IMPLEMENTED / TARGETED TEST PASS; STRENGTH NOT RUN |

The candidates are on distinct branches and should be built and tested separately. CPU-01 and CPU-02 are intended to preserve behavior. SEARCH-01 intentionally changes selective search only when explicitly enabled. The last candidate needs a follow-up activity trace or a targeted search integration test before being considered test-ready for a strength screen.



## MAX-A2 Search Synergy Campaign — staged, resource-gated

MAX-A2 remains the frozen baseline. Claude's handoff now gives the exact active UCI state: `PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1 Threads=1 Hash=64`; all other options stay at the frozen binary defaults unless one declared factor is toggled. Network SHA-256: `49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22`; source `39f631be`; binary SHA-256 `ee56e54bbe76c1f968a939f89897ab787de0a01bb2d3ae6f026f0f01dc4af02e`. This fixes the previous missing-config blocker. A candidate manifest can now be frozen, but no run is allowed until temperature monitoring and the CPU lease are restored.

### Staged experiments

1. **PawnHistSearch × LmrHist × HistPrune (2³)** — first interaction, after PawnHistSearch build/regression and actual-path activity counters pass. Keep the 8 arms paired by opening and color. The value of PawnHistSearch is gated off by default; no effect should be attributed to it unless nonzero contribution counters fire.
2. **TM07 × NodeTM (2²)** — separate clock-focused screen; compare node count, completed depth, time, forfeits, and score stability. Fixed-node results alone do not evaluate time-management quality.
3. **ContHist × LmrHist × HistPrune (2³)** — only if the frozen baseline shows a change in these factors and previous results support testing their interaction.
4. **CorrHist × RFP × NMP (2³)** — freeze correction mode, table resets, RFP/Improving and NMP options. Record correction activation and each prune/cutoff class.
5. **Singular × IIR × LMR (2³)** — freeze singular depth/margin and verify excluded-search behavior; inspect depth distribution and re-searches, not only WDL.
6. **Capture malus × adaptive capture-LMR** — blocked as a combination: the MAX-A2 LMR block currently reduces quiet moves only, so no capture-LMR factor is present in the inspected source. Treat this as a future isolated implementation with targeted tactical regressions before testing the interaction.
7. **Validated speed bundle** — no arm until Lazy Accumulator, NNUE-Push and SEE-Reuse pass technical and parity gates. StagedPicker remains blocked: its earlier speed test did not prove activation, and its interaction with `BadCaptOrder=2` must be resolved. Do not combine a dormant stage.

### Decision discipline

- No cross-product across all groups. Run one bounded 2²/2³ group at a time, retain only screens meeting a predeclared threshold, and use leave-one-out ablations on the retained configuration.
- Each screen uses a fresh development opening set, paired color reversal, identical network/binary conditions except the declared factor, fixed-node budget and explicit activity evidence.
- A successful screen only queues an independent time-control confirmation. Do not add Elo estimates from separate arms. Record pair/game counts, pentanomial, Elo/CI or SPRT/LLR, forfeits, NPS, nodes, completed depth, compiler/flags, network SHA and resource lease.
- The calibration/Holdout set remains excluded from tuning and opening selection.
- CPU requests remain sequential: NNUE-Push, SEE-Reuse, PawnHistSearch. The restart report voided prior slots; MSI temperature telemetry was lost, so no slot is active or safe. See latest `docs/coordination/RESUME-20261223.md`.



### Follow-up: adaptive CaptureLMR candidate (NOT RUN)

A separate experiment branch now exists because the source audit found that the current LMR loop is quiet-only:
- Branch: `codex/capture-history-lmr-20261223`
- Latest commit: `a44054adfdde90ab01ade242a54ba242d6c1a28c`
- UCI: `CaptureLMR=0` by default; the path requires `CaptHist=1`, `BadCaptOrder=2`, a non-PV node, a late move, a non-promotion capture classified in the existing bad-capture score band, and no check/evasion condition.
- When enabled, Capture History adjusts the table-derived reduction by at most one ply (fractional mode by 1/16-ply units before the existing rounding). Positive capture history lowers reduction; negative history raises it. A counter increments at qualifying moves.
- A search regression checks the disabled counter remains zero and the enabled path reaches at least one late losing-capture case. **The test is NOT RUN**, and the chosen FEN/depth must be checked under the lease before any screen.
- Risk: reducing a negative-SEE capture can miss tactical compensation; the condition is intentionally narrow. This is a search change, not a pure speed optimization.


### Source-grounded interaction notes (static review; no runs)

- **Correction History × RFP/NMP:** the inspected negamax computes the corrected static evaluation before these pruning gates; both RFP and NMP compare against that value. A correction can therefore shift two pruning decisions together. Count the two cutoffs separately and compare paired arms; isolated CorrHist Elo cannot predict this interaction.
- **ContHist × LmrHist × HistPrune:** continuation history contributes to the same combined history signal consumed by both HistPrune and LMR. This creates correlated pruning/reduction feedback, so use factorial arms and collect both actual prune counts and reductions/re-searches.
- **Singular × IIR × LMR:** IIR only applies when there is no usable TT move; singular extension requires a sufficiently deep TT move. Direct overlap is gated, but changes can still interact via TT contents generated by prior iterations. Preserve identical TT policy and record TT move availability, singular triggers, IIR nodes, and extension counts.
- **TM07 × NodeTM:** the inspected root loop multiplies NodeTM's `tm_scale` by TM07's factor, then clamps NodeTM before applying the TM07 multiplier. The theoretical product can reach 1.5×1.8=2.7 on the soft threshold, while the hard deadline remains independent. This is a plausible time-allocation interaction, not evidence of an overrun. Require real clock tests and record hard-time margin/forfeits.
- **Capture malus × CaptureLMR:** the new CaptureLMR arm uses the current bad-capture score band (`BadCaptOrder=2`) to select late negative-SEE captures; Capture History moves their ordering score and modulates reduction. The order and reduction effects may reinforce one another. Keep BadCaptOrder fixed at 2 in a first 2² screen, then use a separate ordering ablation if warranted.
- **Lazy/Push/SEE/Picker bundle:** only consider after each is separately validated. StagedPicker remains blocked by prior non-activation under MAX-A2 options; an activity counter must prove the stage runs before any speed comparison.



## Restart and first lease handoff (latest owner report; 2026-12-23)

The restart handoff `docs/coordination/RESUME-20261223.md` says no campaign resumes by itself; the prior lease slots are void. Temperature telemetry stopped before restart and CPU had reached 88–93°C under load. No further CPU lease is valid until the owner checks the cooler and the sensor is restored. Local process command-line inspection failed with access denied; two Blackthink processes and multiple Python processes were visible by name/start time only. None were stopped or modified.

Claude's handoff `docs/coordination/CLAUDE-TO-CODEX-20261223.md` records:
- CPU-01 build PASS; CTest 11/12, with the same `nnue` segfault on unchanged baseline.
- SEARCH-01 build PASS; CTest 11/12, same baseline-identical `nnue` segfault.
- CPU-02 build FAIL at `score_moves() const` due to writing its diagnostic counter. A source-only correction makes that counter `mutable`: branch `codex/see-reuse-qsearch-20261223` @ `09e10b821dccef7f7b9fe1550bcf2bda27f10be7`. **Rebuild not run.**
- SEARCH-02 build was interrupted and remains NOT RUN.

MAX-A2 exact config is now available from the handoff: `PawnHist=1 ContHist=1 CaptHist=1 BadCaptOrder=2 IIR=1 TTEval=2 Razor=1 LmrAdapt=1 LmrHist=1 HistPrune=1 FutLmr=1 Threads=1 Hash=64`. Baseline source `39f631be`, binary SHA-256 `ee56e54bbe76c1f968a939f89897ab787de0a01bb2d3ae6f026f0f01dc4af02e`, H512 Mirror AVG3 SHA-256 `49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22`, clang 23.1.7 Release `-O3 -DNDEBUG`, PGO profile SHA-256 `e1196d8d2f5a1c7680525c11bf45375f6282522fa83cfb16dc308ea1e8259c61`. MAX-A2 cannot load H768.



### Local read-only build ledger artifact

I read the existing `gen2-run/n7/codex/builds.json` and baseline CTest log (no command run on any engine/build). Under identical Release/no-PGO runs the recorded results are:

| Arm | Build | CTest | Binary SHA-256 |
|---|---:|---|---|
| Base `39f631be` | PASS | 11/12; only `nnue` segfault, 124.87s | `8161e787202edca60b955730bca39f4b6a891ac3a0ebddea58e22ad61f974b8a` |
| CPU-01 `46d034e` | PASS | 11/12; same `nnue` segfault, 125.92s | `77baca502b52facefaa8da358f49a850376f262318e26c529536aad4f63797ad` |
| SEARCH-01 `7b303a8` | PASS | 11/12; same `nnue` segfault, 155.25s | `1bf0c38d91c7dc149b310294870ed41bedb43116e0c02dd4f443d5d35d746116` |
| CPU-02 old `8307a9c` | FAIL | not run | no binary |

This establishes baseline-identical CTest failure for the three builds in that ledger, not proof the failure is harmless. `test_nnue` output reached the EvalFile invalidation checks then terminated with SegFault; no stack trace or Windows exception details are in the log. Root cause remains unknown (stack overflow is still a hypothesis, not a confirmed diagnosis). The focused new candidate tests have not yet been run on the corrected SEE-Reuse SHA. The CPU-01 `nnue_kb` test source calls `test_bucket_snapshot_guard()` for A2/A3 same-bucket moves, both-color bucket crossings, refresh parity and make/unmake; the helper prints only failures, so these assertions are silent on success. Its log ends `Finny: 8 refreshes, 4 cache hits`, `OK`, CTest `Test Passed` (0.50 s).

