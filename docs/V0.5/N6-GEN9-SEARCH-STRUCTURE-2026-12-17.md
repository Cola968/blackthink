# N6 Gen9 search architecture candidate — 2026-12-17

Branch: `codex/n6-gen9-search-structure-20261217`  
Base: `codex/n6-gen2-search-optimization-20261216` at `67ea43764d7bec7db06e3a00cfcb3d037eb49214`  
Reference search source: RC1 `ce2c46a22b145a1c72c045e2d48e13d146b188cf`.  
Current known search binary hash: `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58`.  
Current known A8F net hash from the Gen9 handoff: `5816a0123d8b59fc594de201cd51d911c6790a8ae1fb0a8e1102db563e9c9a47`. Recompute both hashes and confirm active Gen9 champion before running any experiment; this report did not inspect or alter the active process.

## Resource boundary

At the last read-only local status, Claude owned the Gen9 CPU slot for selfplay. No build, match, engine invocation, training, or CPU-intensive test was started for this work. Code changes and this report are experiment preparation; none is accepted for production.

## Changes staged for later measurement

### 1. Improving-aware RFP and quiet futility guards

New UCI options `RfpImprovingGuard` and `FutImprovingGuard` default to 0. If enabled and the existing two-ply `improving` signal is true, each pruning rule must satisfy one additional margin beyond its existing threshold. This direction makes the cutoff more conservative only when the static evaluation is improving; it never broadens pruning. King-pressure scaling is included in the extra RFP check and the extra futility margin. Existing default conditions are retained verbatim.

**Hypothesis:** rising static evaluation makes a shallow fail-high/futility inference less reliable, so spending one additional baseline margin may preserve continuation without changing non-improving nodes.  
**Success gate:** test each switch separately on the frozen A8F binary/net; default UCI settings must match baseline; measure fixed-node quality, new/removed errors, nodes/depth and NPS, then fixed-time paired games. Reject if there is no repeatable quality improvement or if time-control strength regresses.

### 2. Narrow late good-capture LMR experiment

New UCI option `LmrGoodCaptures` defaults to 0. Enabled mode reduces exactly one ply only for a late non-promotion capture with SEE >= 0, below the root, at depth >= 5 and move index >= 5 at PV nodes / >= 4 otherwise; it excludes check evasions and checking captures. Existing PVS logic then performs its existing full-depth null-window confirmation when the reduced result raises alpha, followed by its normal PV re-search as required.

**Hypothesis:** late, SEE-positive, non-checking captures are expensive to verify at full depth and may be screened with a one-ply reduction while preserving the existing re-search path. This is a risk-bearing experiment, not a correctness fix or presumed strength gain.  
**Success gate:** compare candidate vs baseline on the same A8F net, 1 thread and hash, checking tactical and endgame regression fixtures first; then fixed nodes and real time. Inspect re-search rate and node savings. Reject on any critical tactical regression, meaningful increase in gross errors, or SPRT evidence of loss. No candidate default change.

### 3. Correct two existing experiment/ordering defects

- The diagnostic `diag_no_lmr` override now runs after integer, fractional and experimental tactical LMR branches. Previously it was nested only under integer LMR; with `LmrFrac=1`, the diagnostic failed to disable reductions. This changes diagnostic behavior only when that switch is enabled.
- Capture history is now added after the bad-capture stage score is selected. Previously `BadCaptOrder` overwrote the capture-history contribution for negative-SEE captures. This only changes behavior when the corresponding experimental options are enabled.

These are source-level corrections to the experiment machinery. They have not yet been compiled or runtime-tested.

## Source structure findings

- `Search::negamax` computes a single raw NNUE evaluation per node on the non-check path, then applies the optional correction value. QSearch separately evaluates stand-pat. A TT cutoff before static evaluation avoids that call; a TT miss or non-cutting hit evaluates again even if an equivalent position was evaluated earlier.
- The TT uses a 16-byte slot: full 64-bit verification key plus one packed 64-bit payload. The current payload carries move, score, depth, bound, generation, and rule-50 context. There are no spare bits for a 16-bit static evaluation. Widening every slot would reduce entry count/cache locality at fixed Hash; a separate raw-eval cache would add another key lookup and memory traffic. Do not implement TT eval storage until a profile shows material duplicate-eval cost. A future benchmark should compare 16/24/32-byte layouts at equal memory, cold/warm hash, identical nets and fixed-time game strength, not only NPS.
- The evaluator already has incremental per-ply accumulators and a Finny refresh cache. The main architecture question is cache behavior and output evaluation frequency, not rebuilding an already incremental feature pipeline. Feature additions require separate training and inference compatibility and remain out of this search branch.
- The current move scorer is a flat numeric score followed by selection of the next maximum. Its score bands already implement an implicit stage order: TT/PV, good captures, promotions, killers, quiet history and then bad captures (depending on option). A wholesale staged-picker rewrite is therefore not justified yet. The concrete defect was that bad-capture classification discarded capture history; this branch preserves the history signal after choosing the stage. Any later picker experiment must compare node-order traces, move-generation overhead, NPS and time-based strength.
- Correction history is already multi-dimensional in code: pawn, both sides' non-pawn material, continuation, optional minor, major and two-ply continuation contexts. Do not repeat the rejected simple `CorrHist` activation. First inspect existing update eligibility/bounds in the selected code and old experiment logs; any new variant must isolate one context or update rule and include a fail-low/bound-specific regression.
- Improving is already calculated as current static evaluation exceeding the value two plies earlier. It currently affects LMP and optional LMR adaptation, but not RFP or quiet futility. The two guards above are deliberately independent switches.
- Current baseline LMR does not reduce tactical moves. The new capture reduction is tightly limited and default-off; no broad tactical LMR is proposed.

## TT-eval, picker and NNUE follow-up test design

Before enabling an eval cache, collect (through instrumentation in a dedicated bench build) total evaluation calls, evaluations avoided specifically on repeated non-cutting TT hits, repeated full keys, cache hit rate and wall time, with the same memory budget. The cache key must include the complete position key and an evaluation/network generation; do not cache corrected evaluation as raw evaluation. Measure both per-node and per-millisecond strength.

For a staged move picker, first report the candidate order and selection time from the existing flat scorer. Compare only if ordering is demonstrably wrong or selection overhead is measurable. Keep quiet-history, continuation-history, capture-history, killers and TT priority as separate signals; category selection must not erase the within-stage score.

For NNUE changes, preserve current network format and accumulator parity as the control. Compare inference architecture only after profiling output-layer costs, refresh frequency and AVX2 utilization with the same trained network. No network/features/training changes were made here.

## IIR independent confirmation manifest (prepared, not run)

- Treatment: frozen A8F search binary with `IIR=1`.
- Control: byte-identical search binary/net with `IIR=0`.
- Time control: `10+0.1` seconds, real UCI clocks; Move Overhead 0 ms; Ponder false.
- 1 thread, 64 MB Hash, same Syzygy setting (prefer off for this search test), same compiler/binary, same A8F net hash.
- At least 400 paired openings (800 games), color-swapped within each pair; use a fresh, hashed opening file, distinct from tuning and prior confirmation games.
- Freeze pair order/seeds, runner version/hash, adjudication, draw policy, hard time limit and technical forfeits before start.
- Log PGNs, per-game options, W/D/L, paired score, LLR, Elo estimate and interval, forfeits/time losses. A 400-pair cap without an SPRT boundary is INCONCLUSIVE. Only a separate independent time-SPRT may establish strength.
- Before the run: verify `IIR` is exposed and acknowledged by UCI, and verify option readback/bench identity. Confirm exact Gen9 champion/binary/network hashes and obtain Claude's CPU release. Do not use the old C4/A5 manifest as a substitute.

## License and reference scope

This branch copies no code, weights or data from other engines. Stockfish is GPL-3.0; ideas were reviewed only conceptually. Fable 5.2, Opus 5.5 and Sonnet 5.5 repositories did not expose a recognized license file/metadata in the inspected repository roots, so treat them as all-rights-reserved absent explicit permission; only high-level design ideas and reported experiment methodology are referenced. Re-check each repository's current LICENSE/NOTICE before any future code reuse.

References: [Stockfish search](https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp), [Stockfish TT](https://github.com/official-stockfish/Stockfish/blob/master/src/tt.cpp), [Fable 5.2](https://github.com/stevemaughan/fable-5.2-chess-24hrs), [Opus 5.5](https://github.com/stevemaughan/opus-5.5-chess-24hrs), [Sonnet 5.5](https://github.com/stevemaughan/sonnet-5.5-chess-24hrs).

## Scheduler audit (read-only)

- Atomic state write uses a temporary file then replace. Status heartbeat errors are swallowed.
- A fresh Codex status and `CODEX_WINDOW` participate in resource coordination; git-commit-based activity detection remains branch-limited. Fail-closed paths should remain fail-closed.
- The window helper's long wait must verify child absence and paused state before granting ownership; an elapsed timeout alone is not a handoff.
- On orchestrator resume, a saved child PID is killed without validating process creation time/command identity. A stale PID reused by another process is a risk; add identity validation before any future automatic termination.
- Existing native selfplay supervisor uses an owner lock intentionally and validates block prefix/config/teacher state on resume. It should not delete an unverified lock.
- Existing pack/retry stages should hash and validate pre-existing outputs before reuse; rename-aside is not validation.
- No scheduler, worker, watchdog, resource file or active process was changed.

## Test status and next action

No builds, CTests, unit tests, engine invocations, matches, SPSA runs or training were run, because Claude owns Gen9 compute. `tests/test_search_candidate_source.py` adds lightweight source-contract assertions for default-off options, diagnostic LMR scope, bounded tactical LMR/re-search, stage-history preservation and the conservative improving guards. Run it after CPU release; first verify the no-LMR switch with both `LmrFrac=0/1` and `LmrGoodCaptures=1`, and verify checking captures remain unreduced while eligible non-checking captures get exactly one ply. Then compile, UCI-smoke, perft/search regression, bench signature and fixed-node candidate screens. This Python test is a static source-contract check only; it does not prove runtime ordering or playing strength. Add a behavioral ordering regression after CPU release: (a) capture history changes order only within the selected bad-capture category, (b) it cannot raise a bad capture across the next category, and (c) BadCaptOrder=0 remains identical. The pruning reviewer found no obvious static control-flow or bounds issue; runtime/build risk remains untested. This report is preparation, not acceptance.

## Detailed reference comparison (source-level, no code reuse)

| Area | Blackthink RC1 / Gen2 source | Reference observation | Implication |
|---|---|---|---|
| TT evaluation | TT stores full key plus packed move/score/depth/bound/generation/halfmove; no raw static eval. A non-cutting hit is followed by NNUE evaluation. | Fable and Opus retain a distinct TT static evaluation and use it before recalculating. Stockfish likewise distinguishes TT eval from search score. | Potential repeated NNUE work is real. First measure duplicate-eval rate; do not enlarge Blackthink's 16-byte slots or add a side table without equal-memory and fixed-time tests. |
| RFP | `static_eval - margin*depth >= beta`; no improving term. | Fable, Opus and Sonnet describe/use an improving-sensitive RFP term. Fable's source adds `rfpImp * improving` to the cutoff expression. | Our `RfpImprovingGuard` is a deliberately conservative alternative (requires one more margin), not a direct port. Compare separately with a signed, tunable reference-style term only if screening supports it. |
| Futility / reduced depth | Quiet futility uses the current node's `depth`; because LMR calls the child with reduced depth, this is already that node's effective searched depth. | Fable explicitly uses `lmrDepth` for quiet/capture futility. | Do not subtract parent reduction a second time. Add a trace assertion that records requested and effective depth before proposing a change. |
| LMR | Existing log-log table, optional fractional/history/adaptive/cut adjustments; baseline excludes captures. | Fable has separate quiet/noisy LMR bases and history terms. Opus/Sonnet document context terms for PV/cut/improving/history. | The candidate only experiments with a one-ply reduction of late SEE-good captures. It is not a general noisy-move LMR port and remains off. |
| Move picking | Score bands + repeated selection of the next maximum; ordering signals are folded into one integer. | Fable uses explicit TT, noisy/good-noisy, killer, quiet, bad stages; Opus uses TT/quiet/bad-capture stages. Sonnet documents a staged picker and multi-ply histories. | Current score bands already approximate stages. Preserve per-stage history instead of rewriting the picker unless trace data shows ordering or sorting overhead is a bottleneck. |
| History | Butterfly/main, capture, continuation and correction contexts exist; options include minor/major/pair continuation. | Fable uses pawn, capture, threat and 1/2/4-ply continuation histories; Opus and Sonnet document multi-ply continuation and correction contexts. | Dimensions exist; evaluate update quality, bounds and collisions before adding more arrays. Prior simple CorrHist and ContHist outcomes remain negative/inconclusive and must not be repeated unchanged. |
| Time | NodeTM/TM07 exist, both off by default; regular-game clock logic is separate from fixed movetime. | Fable/Opus/Sonnet use stability, score changes and root effort in different combinations. | Only real-clock paired matches can establish a time-management gain. The 10+0.1 IIR manifest is a separate search test, not a time-management result. |
| NNUE | Incremental per-ply accumulators and Finny refresh already exist. | The compared projects' reports emphasize inference/memory layout but their networks and scales differ. | Profile Blackthink's accumulator refresh, output layer, cache behavior and SIMD under A8F before changing architecture or features. |

Source references inspected:
- Blackthink pinned search and TT: [search.cpp](https://github.com/Cola968/blackthink/blob/codex/n6-gen2-search-optimization-20261216/src/search.cpp), [tt.hpp](https://github.com/Cola968/blackthink/blob/codex/n6-gen2-search-optimization-20261216/src/tt.hpp), [evaluator.hpp](https://github.com/Cola968/blackthink/blob/codex/n6-gen2-search-optimization-20261216/src/evaluator.hpp)
- Fable implementation: [source/src/search.cpp](https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/main/source/src/search.cpp)
- Opus implementation: [source/src/search.cpp](https://github.com/stevemaughan/opus-5.5-chess-24hrs/blob/main/source/src/search.cpp)
- Sonnet search implementation: [source/src/search.h](https://github.com/stevemaughan/sonnet-5.5-chess-24hrs/blob/main/source/src/search.h)
- Stockfish: [src/search.cpp](https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp), [src/tt.cpp](https://github.com/official-stockfish/Stockfish/blob/master/src/tt.cpp), [Copying.txt](https://github.com/official-stockfish/Stockfish/blob/master/Copying.txt).

The Fable/Opus/Sonnet repositories have no LICENSE/COPYING/NOTICE file at their current roots, and repository metadata did not identify a license. Treat their code as all-rights-reserved. Stockfish is GPL-3.0-or-later; this work uses concepts only and copies no source.

## Follow-up audit: diagnostic validity and prior experiments

The diagnostic source audit found two additional implementation gaps:

1. `DiagNoTTCut` previously guarded the main-search TT cutoff only. QSearch still accepted TT bounds unconditionally. The candidate now applies the diagnostic guard to QSearch too. This is diagnostic plumbing; with the default value 0, production search behavior is unchanged.
2. `diag_no_nmp` and `diag_no_ttcut` existed in `SearchParams` but were absent from the UCI tunable table. The engine's `setoption` path resolves only declared names and does not report unknown names. A script could therefore issue a seemingly valid no-NMP/no-TT option that had no effect. This candidate exposes `DiagNoNMP` and `DiagNoTTCut`, both default 0. The option preflight below rejects names or values the exact binary does not declare.

Semantics must remain precise:
- `DiagNoNMP` bypasses the full NMP block, including its verification and null-derived threat witness.
- `DiagNoLMR` sets the final reduction to zero after quiet, fractional, and experimental capture-LMR selection. It does not disable futility, SEE, history, IIR, or TT.
- `DiagNoTTCut` disables bound cutoffs in main search and QSearch, but intentionally retains TT move ordering and TT-based extension/ProbCut context. It is not a full “no TT” experiment.
- `ucinewgame` clears the TT and learned histories. Set candidate options before both engines' new-game reset and start paired arms from equivalent cold state.

This means earlier negative experiments are **not automatically invalid**. Reclassify only when an original manifest/log shows that the tested executable did not advertise a requested option, or that a diagnostic was assumed broader than its actual scope. In particular, any historical “TT disabled” claim needs to be renamed to “main-search TT cutoffs disabled” unless its binary had the additional QSearch gate. Historical option names, executable hashes and UCI declarations are needed before revising an Elo conclusion.

### Queue UCI preflight

`tools/search_queue.py` now probes the selected engine's UCI declaration before building or starting each queue. It validates common settings and every candidate option by case-insensitive name, checks spin bounds and check/combo values, and fails closed if there is no `uciok`. It records the candidate options and corresponding declarations in each result log. This protects future runs from silent option no-ops; it cannot retroactively validate old logs.

The new queue test covers missing options, spin-range errors and incomplete handshakes. It has not been run.

## NNUE teacher-budget cross-test

A teacher-budget change from 2,500 to 10,000 nodes is a label-generation intervention, not proof of “better” or merely “more accurate” labels. It can change label mean, variance, tails, sign flips and score distributions by phase; those shifts alter how often fixed RFP/Futility/NMP/SEE thresholds fire.

Use this sequence once the teacher/network handoff and resources are available:

1. **Paired label pilot:** same frozen teacher executable/net/options, same position set from game-level-disjoint source games, same root side and hash policy; generate both 2.5k and 10k labels for each exact FEN. Record nodes, depth, time, bound/exact status, PV and failures.
2. **Teacher-label metrics:** per-position score delta, rank correlation, sign flips, absolute-score quantiles, variance/tails by material/phase, and quiet/tactical/check classification. Keep test/holdout games excluded.
3. **Student training contrast (Claude-owned):** two arms from the same checkpoint, seed, row order, architecture, optimizer, batch size, steps, filtering, QAT/export and validation split. The sole changed factor is which paired label budget is used. Do not mix the label-budget effect with a new net size, data selector or search option.
4. **Fixed-search inference:** run both exported students through one frozen search binary with identical options and hashes. Measure raw NNUE distribution/calibration, phase/material buckets and threshold-trigger rates. Search thresholds stay frozen for this causal comparison.
5. **Threshold interaction (separate follow-up):** if score shifts are material, compare frozen thresholds with a predeclared calibrated profile on development data; validate on fresh games/positions. Report a label-budget × threshold-profile interaction rather than tuning on the final holdout.
6. **Practical evaluation:** same FENs at 25k/100k/1M nodes and fixed real time, followed by paired games. A8F vs A9 is a useful deployment comparison, but cannot alone prove the cause of the 2.5k→10k effect if other training inputs differ.

Do not start label generation or training from Codex. The script/manifest must pin both teacher hashes and the exact position-set hash before any work.

## Middle-game gradual-loss diagnosis

For external and selfplay PGNs already produced by Claude, use a game-level-disjoint decision sample and preserve the original PGNs. For each Blackthink move, classify the position as opening / middle game / endgame using material and move count; then record engine version/net, clock before/after, score swing, best-move stability, phase, material imbalance, king exposure, pawn-structure features and piece-activity features.

For consequential decisions, use the same positions with the same search binary but A8F and the next Gen9 net, fixed nodes first and fixed time second. Store root candidate scores/PVs and bounded traces for:
- quiet move rank and history components;
- root effort and aspiration fail/research;
- LMR requested/effective depth and full-depth confirmation;
- RFP/Futility/NMP/SEE/QSearch cutoffs with alpha/beta, static score, depth and improving flag;
- TT bound/depth/cutoff provenance;
- static score and NNUE full-vs-incremental parity marker where available.

Classify only after a controlled intervention:
- **evaluation shift:** the same adequately searched line differs in score between nets;
- **move-order/coverage:** acceptable quiet line exists but receives too few nodes or an excessive reduction;
- **pruning:** a specific cutoff removes the line and suppressing that event changes free root choice at the same total budget;
- **time budget:** fixed-node choice is stable but regular-clock search exits before a known useful iteration;
- **unclear:** no repeatable causal intervention.

Do not use the test positions as training data. Do not treat Stockfish disagreement alone as a confirmed engine bug.

## Measurement instrumentation plan

On a diagnostic-only build, gather bounded aggregate counters before proposing an eval cache or picker rewrite:

- `evaluate()` calls/time split by main search, QSearch and MAX_PLY;
- TT probes, exact/lower/upper hits and cutoffs split by phase, plus repeated non-cutting position keys followed by NNUE calls (the only relevant numerator for raw-eval reuse);
- accumulator refreshes, Finny hits, output-layer evaluations and AVX2/scalar kernel path;
- generated moves, list sizes, selection comparisons and time in `score_moves/pick`;
- cutoff counts by rule/depth/improving bucket and selected versus attempted moves;
- LMR reduction histogram, reduced fail-low rate, full-depth re-search rate and node cost;
- root per-move node share and iteration stability.

Keep traces capped by selected position key/depth and a byte/line limit. Use counters for all-suite summaries; never emit full-node traces over an entire suite. Compare equal memory for any separate eval-cache test and count only evaluations actually avoided.

## Scheduler audit and safe patch outline (runtime files untouched)

Latest read-only snapshot at 21:35 MEZ: Claude status was `train-h512-a9`, Gen9, champion A8F; `cpu_window.json` named Claude as owner. The active child was PID 117272. This is a snapshot, not an assertion about later process state. No process was changed.

Read-only findings in the local coordinator:
- `codex_window2.py` writes a lease after its wait loop without proving `paused=true` and no child. A wait timeout can fall through to a false grant.
- `codex_window3.py` claims PAUSE/CODEX_WINDOW and owner before it has waited for a parked child; its release path can report free while leaving PAUSE active.
- `codex_window.py` similarly writes before verifying the parked state.
- Grant logs show two grants nine minutes apart with no close/release record between them. This suggests duplicated lease creation, not proof of two concurrent workers.
- An orchestrator resume path terminates a stored PID after command-line substring checks. Without creation time and executable identity, PID reuse remains possible.
- Current status contains PIDs but not creation-time/executable fingerprints. Resume stage completion can also trust a stale `done` marker without re-hashing every output.

Minimal safe future patch, **not applied**:
1. One scheduler-owned lease with unique nonce, expiration, expected current owner and compare-and-swap/exclusive creation. Refuse a second live lease.
2. Grant only after observing paused state, child absent, and no active job; on timeout write BLOCKED and return without touching owner/PAUSE.
3. Release only the matching nonce; preserve Claude as next owner and remove only Codex's own lease artifacts. Never remove PAUSE unless the scheduler state explicitly resumes.
4. Prefer graceful child stop. If termination is necessary, verify PID, process creation time, executable path and expected command immediately before acting under the scheduler lock. Never kill by PID/substring alone.
5. Resume only after validating output manifests/hashes and committed-prefix invariants; no blind overwrite of existing pack outputs.
6. Add failure-injection tests for timeout-before-park, duplicate lease, PID reuse, stale heartbeat, active child and resume with mismatched manifest.

The legacy coordinator is outside this candidate branch's source tree and was not edited. These recommendations require Claude's review before any operational rollout.

### Gen9 status consistency check

At the 21:35 MEZ snapshot, `claude_status.json` reported task `qc-9` and child PID 223844, while `cpu_window.json` reported `train-h512-a9` and PID 117272. The independent read-only process review found the latter child and orchestrator PID 248704; it did not establish simultaneous duplicate workers. Treat this as a status/lease identity mismatch requiring Claude's reconciliation. It is not a Codex resource release. Do not start a search test from either file alone.


## Static follow-up — 2026-12-17 21:47 CET

No build, engine invocation, test run, match, or benchmark was started. Claude still owns the compute slot; the local checkout available to this session is on an unrelated dirty branch, so changes were committed to this isolated GitHub branch through the contents API rather than touching that checkout.

### Newly confirmed experiment-validity issue

- UCI option lookup in the engine is case-sensitive, but the queue's option-spec map and assignment validation are case-folded. A request such as `hash=64` could therefore pass preflight while the engine silently ignores it.
- `CorrMinor`, `CorrMajor`, and `CorrCont2` affect correction evaluation only inside the base `CorrHist` path. Toggling one dimension without `CorrHist=1` is a no-op.
- `CorrExcl` is advertised by UCI but has no read/reference in `src/search.cpp`; current correction updates already reject excluded-move nodes unconditionally. The option was removed from the advertised UCI tunables so future queues fail closed instead of treating it as an active factor. This is an option-surface correction, not evidence that any particular historical result used the no-op; that requires the exact binary and raw option transcript.

### Static safeguards added

- `tools/search_queue.py` rejects option-name case mismatches and rejects the correction dimensions unless `CorrHist=1`.
- Prepared cumulative candidates `CorrMinorOnCorrHist`, `CorrMajorOnCorrHist`, and `CorrCont2OnCorrHist` isolate each dimension over the base correction-history candidate.
- `src/uci.cpp` no longer advertises unused `CorrExcl`.
- `tests/test_search_queue.py` now covers spelling validation, correction dependencies, and the prepared candidate assignments. Tests remain **not run** under the current no-compute window.

### Reviewer corrections to the prepared protocol

- Compare per-label 2.5k/10k teacher budgets from clean equivalent state (`ucinewgame` plus hash/history reset, or a fresh process per FEN), counterbalance order, and record actual nodes, depth/seldepth/time, score bound, PV, teacher executable/network hashes. A requested `go nodes` cap is not itself proof of exact equal node counts.
- Preserve game-level train/validation separation and record deduplication/selection manifests; a FEN-list hash alone does not rule out source-game leakage.
- Pre-register the IIR SPRT hypotheses, alpha/beta, boundaries, 400-pair cap, and draw/forfeit/adjudication rules. At the cap without a boundary the result is `INCONCLUSIVE`. IIR arms need the same binary apart from the IIR option; their node signatures are expected to differ.
- The fresh local status observations at 21:43 CET were not simultaneous: `cpu_window` and `state` named `train-h512-a9w` / PID 155224 while Claude status named `sprt-fixed-h512-a9` / PID 84576; neither child PID was present in the process snapshot, while orchestrator PID 248704 was present. Treat this as a possible phase-transition/status race, not proof of duplicate workers or free CPU. Fail closed pending an authoritative lease and process identity.
- Two historical lease/grant entries nine minutes apart without an intervening release indicate a duplicate-grant risk, not proof that two engines actually ran concurrently. Any scheduler repair should use a unique nonce-bound atomic lease, refuse a second unexpired lease, grant nothing on park timeout, and compare the lease nonce before release. PID-based action requires revalidation of creation time, executable identity and command under the scheduler lock.



#### Follow-up guard
The test suite now also asserts that `CorrExcl` is absent from the advertised UCI source surface. This is a source-contract check only; it has not been executed. Latest candidate branch commit at this update: `821a55b0189adf0b92422673e38136eaefbd44ac`.


## TT / NNUE reuse static cost model — 2026-12-17 21:51 CET

Source review of `src/search.cpp`, `src/tt.hpp`, `src/tt.cpp` and `src/evaluator.cpp` found no evidence that the same node evaluates NNUE multiple times in the ordinary main-search path: main search computes one raw evaluation after a non-cutting TT probe; QSearch computes one stand-pat evaluation after its non-cutting TT probe. A TT bound cutoff returns before evaluation. A TT hit used only for move ordering does not carry a cached static evaluation.

The NNUE accumulator is already maintained incrementally by `Evaluator::push/pop`; a king-bucket transition can use the Finny refresh path. Existing `refreshes()`/`finny_hits()` counters measure refresh activity, not total forward inference calls, SIMD utilization, or end-to-end search cost.

The current TT payload uses one 16-byte lock-free slot (two 64-bit atomics) and packs move, score, depth, bound, generation and halfmove context into its 64-bit data word. Adding a separately coherent static-eval field is not free: a third atomic would likely expand the slot to 24 bytes, reducing entry count by about one third at fixed memory. Any TT-eval experiment therefore needs to demonstrate enough avoided non-cutting-hit NNUE evaluations to offset fewer entries and cache pressure. It must preserve the torn-write detection protocol, halfmove context, and network/configuration validity. No TT layout or evaluator code was changed, and no performance claim is made.

Next instrumentation, after the compute window: count per-thread raw evaluation calls; non-cutting TT hits by bound/depth; eval reuse opportunities; accumulator pushes, refreshes and Finny hits; and move-scoring/pick time. Keep counters opt-in or in a profiling build, and report both per-node and fixed-time effects.


Independent review of the queue guard found no functional defect. Coverage now tests all three dependent correction dimensions (CorrMinor, CorrMajor, CorrCont2) both rejected without and accepted with CorrHist=1. The reviewer also confirmed that UCI preflight proves declaration and value range, not engine-side acknowledgement of setoption; runtime behavior still needs a controlled post-09:00 smoke/trace. Older runners that sent CorrExcl=1 without checking UCI declarations may have silently ignored it; classify such historical experiments only after checking the exact executable and raw options transcript.
