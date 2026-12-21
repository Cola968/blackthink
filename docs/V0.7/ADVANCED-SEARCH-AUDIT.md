# Advanced Search Audit — N7 research branch

Date: 2026-12-20 (Europe/Berlin)
Frozen base: 0ff228fb1284ce10d11d61c4fe72427ad1642db6
Branch: codex/n7-advanced-search-20261220
Reviewed source head: 96e71c702cbf524a7817a71161e987af6b495ac7 (documentation update; search code is unchanged since 2b90303511fb923556478999e1ed24401df29ab9)
Release 0.6.0 and its artifacts remain untouched.

Statuses distinguish static source review from executed tests. No build, engine invocation, benchmark, match, or training run has been performed on this branch because no current lease was available.

## Search path inventory

| Area | Current code path | Static finding | Next evidence needed |
|---|---|---|---|
| Negamax / PVS | Search::negamax, move loop | First legal move gets full window; later moves get null-window search; alpha raisers can get a full-window search. Stop paths return without storing the current node. | Depth/window-focused runtime differential tests with TT cold and warm. |
| QSearch | Search::qsearch | Check evasions, stand-pat outside check, tactical continuation and terminal handling are present. QStaleLazy is optional and remains off. | Focused mate/stalemate and legal-evasion tests for each mode. |
| TT / Rule 50 | TranspositionTable, cutoffs in negamax and qsearch | Entries include a halfmove bucket and mate score conversion. Both paths consult mate usability, but full clock-context semantics still need seeded end-to-end testing. | Execute focused TT regressions under lease; compare h=0/63/94/95 and both mate signs. |
| RFP | early non-PV pruning in negamax | Static-score cutoff is depth-bounded and has optional improving adjustment. No root-level causal failure established here. | Matched isolated screen after correctness tests. |
| NMP | null move and optional verification in negamax | Guards include check, depth, material/move-count and halfmove considerations; reduction can be tuned by option. | Zugzwang/control fixtures and isolated paired screen. |
| ProbCut | capture/QSearch plus reduced verification | Disabled by default. The TT guard is suspicious: it excludes an upper-bound hit below threshold while allowing a lower-bound hit below threshold to fall through. This appears to change whether ProbCut work is tried, not prove ordinary-search unsoundness. | Instrument control flow and add a case demonstrating whether either bound suppresses useful work. |
| Futility / LMP / SEE | late-move filters in negamax | Node- and move-context-sensitive. Several switches are disabled by default. Checking moves and configured threat exceptions are explicitly guarded in relevant quiet futility path. | Boundary tests for depth, node type, check, promotion, threat and SEE. |
| LMR | integer/fractional calculation in negamax | Root caps, history, improving, cutnode and threat modifiers are composed before diagnostic_lmr_reduction. Both integer and fractional paths reach the common finalizer. Helper tests do not replace runtime reduction checks. | Verify actual reduced depth with fractional LMR × DiagNoLMR combinations under lease. |
| Singular Extension | negamax excluded-move search | Excluded context is propagated to descendant calls. No reachable mate-bound multi-cut defect has been demonstrated. | Bound/depth/mate-range test before any change. |
| Quiet ordering | score_moves, pick, move loop | TT/PV and killers have priority. Ordinary quiet score combines butterfly, optional continuation, optional low-ply and the new pawn-conditioned history. LMR uses sorted legal-move count. | Inner trace then paired fixed-node screen; do not infer defensive intent from move shape. |
| Capture ordering | score_moves, capture history helper | Negative-SEE class and history contribution remain a stage plus bounded secondary score; default switches remain off. | Integration matrix exists; runtime status NOT RUN. |
| Correction History | correction, update_correction | Pawn, non-pawn and continuation sources have isolated modes; minor/major and two-move continuation sources remain optional. Updates are guarded against uninformative tactical/bound conditions. | Screen existing modes independently; no new correction source in this change. |
| Search state / SMP | per-Search arrays, shared TT | Histories are per Search object; helpers share TT but use local histories. Tunable option changes clear main and existing helpers. EvalFile/EvalMode clear the main search; helpers receive the current network next go but their learned histories are not explicitly cleared at that transition. This is a state-reset consistency risk, not proof of wrong move or data race. | Add a multi-thread UCI regression that changes evaluator/network between searches and checks helper reset. |
| Root effort | root_move_nodes_[from*64+to] | Promotion types with the same from/to map to one effort slot. This collides for optional time management, not legality or TT. | Promotion-specific key and test before production use. |

## S04 Pawn History candidate (implemented, unvalidated)

UCI options: PawnHist (default 0) and PawnHistWeight (default 1, clamped 0–4). This is a quiet move-ordering history, not Pawn Correction History.

Key: side to move × 256 pawn-hash buckets × moving piece type × destination. Source square is omitted to share evidence across same-piece moves to the same target under a matching pawn structure. Hash collision risk is explicit and bounded by an 8-bit pawn bucket; it is a heuristic signal, not position identity.

Memory is 2 × 256 × 6 × 64 × sizeof(int16_t) = 393,216 bytes (384 KiB) per Search object when enabled. Estimated aggregate for 1/2/4/8/16 Search objects: 384 KiB / 768 KiB / 1.5 MiB / 3 MiB / 6 MiB. Allocation is lazy. Disabled mode has no table lookup contribution. Each SMP Search object owns a local vector, cleared by Search::clear; UCI tunable changes clear main/helpers.

Learning occurs on quiet beta cutoffs: reward the cutoff move and apply a gravity-bounded malus to prior tried quiets. Weight changes ordering score only, not evaluation or pruning.

Risks: pawn-bucket collisions; history may become stale after a network change if helper histories survive the transition; possible correlation with butterfly/continuation history; behavior in singular excluded searches should be measured. No test or Elo result is claimed.

## Concrete findings versus open hypotheses

- Confirmed by source inspection: S04 is default-off and lazy allocated; option is advertised with bounded range; lookup is only in quiet score branch; updates are limited to quiet cutoff learning and gravity-bounded; each Search object owns a separate vector.
- Not runtime confirmed: buildability, test behavior, default binary parity, memory behavior on Windows, UCI option application, NPS cost, fixed-node effect, time-control effect.
- Confirmed state-reset defect and isolated fix: EvalFile/EvalMode transitions cleared the main Search histories but left persistent Lazy-SMP helper histories intact. Added test-first UCI regression and then clear each helper on both evaluator transitions. Commits: test ccb648844857f9d89b0deab849efc59871947ae3; fix d00cace5ef9562d1d4c6bb3afa9b8907cc49443d. Regression is **NOT RUN** pending an actual build lease.
- Open algorithm hypothesis: pawn-structure-conditioned quiet history can make ordering more transferable than a from/to-only table; only paired searches can support that.
- No search defect proven for TT/Rule-50 cross-clock bounds, singular multi-cut, ProbCut or ordinary-depth PVS. A new MAX_PLY terminal-precedence edge is statically identified below; its regression and fix are NOT RUN.

## Immediate ordered work

1. Obtain an actual build/fixed-node lease for this branch; run existing CTest search and UCI checks.
2. Add/execute helper-history reset UCI regression; make a minimal correction only if reproduced.
3. Build the separately compiled, bounded inner-node trace path; compare trace-off default parity.
4. Validate PawnHist default parity and update/reset tests, then a small single-option screen.
5. Keep PawnHist, ContHist, LMR and later candidates isolated until screen and independent confirmation.


## Additional TT / Rule-50 review (static, unresolved)

The 16-byte TT deliberately aliases halfmove clocks 0..63 to bucket 0. The current mate-usable predicate is applied before negamax TT cutoffs and protects a stored forced mate whose normalized distance would cross halfmove 100. RFP and NMP also have separate near-boundary guards.

The existing seeded end-to-end TT test exercises positive and negative mate entries and clock 94/95, but ordinary non-mate exact/lower/upper entries can still be reused across h=0 and h=63 because the bucket aliases and mate-usable returns true for non-mates. A wrong result has not been demonstrated: it requires the stored bound/depth to depend on a Rule-50 crossing inside the relevant horizon. Therefore this remains a concrete audit risk, not a confirmed bug.

Next test must compare an actual score from a cold search with a seeded cross-clock TT cutoff at sufficient depth and a position where zeroing moves / Rule-50 context can alter the value. Do not blanket-separate all low clocks or change the 16-byte TT absent an end-to-end counterexample and hit-rate/speed measurement.


## Root-effort promotion-key correction (implemented, unvalidated)

Baseline keyed effort by from*64+to, so underpromotions and queen promotion shared node totals. Added a compact 192-slot promotion extension indexed by side/rank, source file, file delta and resulting promotion type; ordinary moves retain their original 4096 slots. Added helper-level regression tests for all promotion types and capture-promotion identity. Additional storage is 1,536 bytes per Search object. NodeTM remains unchanged/default-off; tests and practical time-management effect are NOT RUN.

## MAX_PLY terminal precedence (static finding, test-first fix unvalidated)

- In the frozen base, both qsearch and negamax returned before their ordinary terminal checks at the recursion guard: qsearch returned zero if in check, otherwise static eval; negamax returned static eval unconditionally. Thus at exactly MAX_PLY, checkmate/stalemate and Rule-50 draw precedence could be skipped. This is reachable at the depth cap through a legal search path in principle; no actual engine reproduction has been run.
- Added direct private-path regression cases for checkmate at halfmove 100, stalemate, and a non-terminal halfmove-100 position in both qsearch and negamax. Tests are registered in the existing search executable, but **NOT RUN**.
- Minimal code change at src/search.cpp lines 297 and 457: at MAX_PLY, first check whether any legal move exists; return mate if checked with no moves, else stalemate draw; then apply halfmove>=100 draw; otherwise retain the safety-horizon evaluation (zero while checked).
- This only changes behavior at the recursion guard. Functional correctness and absence of search-strength effect are not runtime-established. Validate the FENs and test at the next focused CTest lease before classifying as confirmed.

## LMR finalizer consolidation (implemented, NOT RUN)

- Integer and fractional base/History/Improving/Cutnode reductions still compute in their existing branches. A shared constexpr finalizer now applies ThreatLMR, GuardRootLMR and DiagNoLMR exactly once after either calculation path.
- Added helper-level tests spanning raw reductions 0/1/2/7 and the threat/root modifier combinations; DiagNoLMR must always force the final reduction to zero. Separate assertions check ThreatLMR's >=2 condition and root-only cap.
- This reduces code-path divergence risk but does not prove that the private LMR code path reaches this finalizer in a runtime build. CTest is NOT RUN; no behavior or Elo claim.


## 15:50 CET review clarification

- The registered test_tt_halfmove invokes the real non-PV negamax TT-cutoff path for seeded positive and negative mate scores, including 0→63 and 63→0 reuse plus clocks 94/95. Its ordinary-score 0↔63 checks exercise only TranspositionTable::probe, not an end-to-end search cutoff.
- At the ordinary negamax cutoff, the predicates include sufficient stored depth, mate usability and bound/window compatibility. tt_mate_usable() returns true for non-mate scores. Since TT clocks 0..63 share bucket 0, an ordinary bound from one clock can therefore pass the other clock's cutoff. This is a demonstrated code-path fact, but still not a demonstrated wrong chess result: the stored score must differ because a searched line reaches Rule 50 in one clock context but not the other.
- Do not classify as a confirmed defect until a reproducible cold-search versus actual cross-clock warm-TT comparison finds a score/best-move disagreement. The prepared seeded_mate_search is not that test for ordinary values. A future regression should create/populate the entry through a real search and then replay at the alternate clock; artificial arbitrary scores only verify gate behavior.
- MAX_PLY boundary arrays are dimensioned with at least MAX_PLY + 1 for the PV and MAX_PLY + 2 for associated stacks; this review found no out-of-bounds index from the guard at ply == MAX_PLY. The terminal-precedence behavior itself remains unbuilt/unrun.
- The C++ inner-node trace emitter is still absent. The Python JSONL comparer and root UCI trace do not satisfy the requested end-to-end selective-search tracing.
- No C++ build or test ran; statuses remain NOT RUN.


## Diagnostic option reachability — 15:57 CET

Static cross-check of SearchParams against UCI tunables found diag_no_lmr had a consumer in the final LMR path but was absent from the exposed UCI registry. The setting could be assigned by internal code/tests but not by a normal UCI manifest. Added a default-off DiagNoLMR UCI entry and a test-first UCI test for advertisement and 0→1→0 assignment. Commits: 589b15b12b9ec929c2cde7dfa700944309ae2be4 (test), 13b696dbd530d8a8158e1d50616e4c7c11535bc4 (registration). Both remain **NOT RUN**. This changes diagnostic accessibility only; it does not change default search. Previous experiment validity is unresolved until logs confirm whether this option was actually requested and applied.


## Trace validator finding (2026-12-20, static review)

Found a validator edge case in `tools/analyze_search_trace.py`: Python considers `True == 1`, so the prior `schema != 1` check accepted JSON `true` as schema 1. Added a test-first regression and changed validation to require a non-boolean integer exactly equal to 1. Commits: test `6576c70a230a3f9fb46cbb57f213e739f57676f4`; fix `9333c3ae4d18c48d2bf032d3ebb176b922ce0230`. This is a confirmed static defect and a validator robustness fix; the Python test is **NOT RUN** because this workspace has no available Python interpreter. It has no engine-search or Elo implication.


## TT low-clock horizon qualification (2026-12-20)

The unresolved ordinary-score alias has a precise possible exposure window: at stored/current clock 63, 37 consecutive reversible halfmoves reach the engine's `halfmove >= 100` draw check; at clock 0, 100 are needed. Thus a nominal search horizon of 37+ plies (or a shorter path extended by check/singular extensions and quiescence/check evasions) can distinguish two contexts currently sharing bucket 0. A zeroing move can reset the clock, so the mere nominal depth is not a counterexample. Conversely, a winning score stored at h=0 could be unsafe at h=63, and a draw-biased score stored at h=63 could be unsafe at h=0. Existing tests do not establish either wrong result.

This strengthens the test target only: use a position with an actual line whose value differs across Rule-50 contexts, create the TT entry through a real search, then replay through the opposite clock context in each direction and compare with a cold search. Do not treat a manually seeded arbitrary score as proof of engine-generated wrong output; do not change clock bucketing until this reproduction and TT-hit/speed costs are measured.


## Diagnostic UCI reachability audit (2026-12-20)

A static cross-check of `SearchParams` integer defaults against UCI tunables found two additional diagnostic controls absent from the registry on this branch: `diag_no_nmp` and `diag_no_ttcut`. Both have active consumers in negamax and default to 0; they could not be activated by an ordinary UCI experiment manifest. Added a test-first UCI check for advertised default-off options and 0→1→0 assignment (test commit `8f5ef8ab58af57f5fab91ed5d9bc405c2a2a5faf`), then registered them (fix commit `8551ee4ac3ec35d590e99dcc167de75292f54c8e`). This is diagnostic reachability only, with no default search change; **NOT RUN** pending a toolchain/lease.

The corrected static scan covered 65 integer SearchParams members, including comma-separated declarations, and found 59 UCI registrations. The remaining six are `qdelta_margin`, `hist_prune_margin`, `se_depth`, `se_margin`, `pc_margin`, and `hind_margin`. They are threshold parameters, not diagnostic switches; their intentional internal-only status needs comparison with existing manifests before calling it a defect. The UCI registry test is not a full search-path test.


## Optional four-ply Continuation History arm (S07-4)

The existing third continuation source was compile-time fixed off. It is now a runtime option `ContHist4` (default 0, effective only with `ContHist=1`). When enabled, `apply_params()` allocates three tables; switching the table count while active resets the storage, preventing stale-sized access. A direct regression covers 2→3 table allocation, use of the fourth-ply slot, and shrink back to two tables; UCI regression covers 0→1→0. Commits: `1fa1e27d8ccb487122105b17da87216026d2861e`, `52392896ccd70967eeb101b6cbe4df5ac9759db0`, `56f67396c2ab6e78874ea476c3650a3e91d078be`, `922cab4c159df7b69797ce5b689794a48df6b27b`, `d2c0b74336a78d4b8dcd3730933ecdfe8ee7b3e0`. One extra table costs 1.125 MiB per Search while enabled. All compile/runtime tests are **NOT RUN**; no playing-strength claim.


## New Rule-50 / low-clock TT horizon risk (static, unconfirmed)

Source reviewed at N7: `src/tt.cpp` (`hm_bucket`: clocks 0–63 map to bucket 0) and `src/search.cpp` (main negamax TT cutoff around the `tt.probe`/bound check; qsearch has a separate mate-usability guard). The explanatory comment says Rule-50 context cannot matter below clock 64, but that is only true for search horizons shorter than 36 plies at clock 63. Search depth is not capped to 36; it can cross the remaining distance to 100. Main-search non-mate TT bounds are not rejected solely because the entry came from a different clock inside the shared 0–63 bucket.

This is a **STATICALLY IDENTIFIED RISK / NOT A CONFIRMED WRONG RESULT**. No TT change is proposed. The existing TT tests prove the intended 0↔63 alias and mate-score guard, but do not yet establish a wrong non-mate result from the actual search. Required focused test: create an entry through a real completed search at one low clock, then compare warm-TT and cold-TT search at the same board under a clock/depth pair whose reversible horizon reaches 100; include both 0→63 and 63→0, exact/lower/upper bounds, and a position with no zeroing move before the boundary. Record TT hit rate and node cost for any proposed narrower bucket. If the search result cannot be shown wrong, retain the current scheme and correct only the rationale.


## ProbCut TT-gate bound correction (source-level semantics; tests not run)

The optional ProbCut gate previously skipped the ProbCut attempt when a sufficiently deep TT entry had `bound != BOUND_UPPER` and `tt_score < pc_beta`. Under this engine's own bound contract (`BOUND_UPPER` is used as an upper bound when score <= alpha; `BOUND_LOWER` is used as a lower bound when score >= beta), a low lower bound does not establish that the node is below pcBeta. It therefore cannot justify suppressing ProbCut. A sufficiently deep upper bound or exact value below pcBeta can.

N7 factors that rule into `detail::probcut_tt_suppresses` and changes the skip set to exact/upper only. Regression assertions cover upper/exact below threshold, lower below threshold, insufficient depth, miss, and score equal to the threshold. Commits: test `7afd28709987cdb51ee16346a322972571c1d80d`; helper `67663e6f83508792d29eb960061822e1e1d97e16`; call-site `95a0bfa80d55f5da08469d06c8f674c25c76d8e0`.

This is a **statically justified correction to an optional, default-off search path**, not a runtime-reproduced bug, strength improvement, or champion/release change. The unit test/build and a small ProbCut-enabled search comparison remain **NOT RUN** pending a toolchain and valid lease. Assess any effect on nodes/TT gating before making a strength claim.


## Windows regression and SEE triage — 2026-12-20

| Reported failure | Current disposition | Engine/source change? | Runtime state |
|---|---|---|---|
| Search test compile errors at two `pawn_hist_` member accesses | Corrected to `pawn_history_` in test fixture. | Test only | NOT RUN after fix |
| Search test Windows 0xC00000FD | CMake now gives Search/UCI/TT/N6 correctness test executables 64 MiB stack, matching packaged engine stack. Large Search state is embedded in test objects; no Search data layout change. | Test-target linker settings only | NOT RUN after fix |
| UCI reports old version in test | Test now compares against the exported `ENGINE_NAME` constant (`Blackthink 0.6.0`). No product identity changed. | Test only | NOT RUN after fix |
| Missing ponder in test | Prior assertion used a stale move from a different position and then a depth-1 PV. It now checks the same depth-4 search and legal ponder reply. | Test only; production UCI unchanged | NOT RUN after fix |
| SEE c6f3: oracle −20, engine +310 | FEN's white e2 pawn is pinned to Ke1 by Qe7; e2xf3 exposes check and is illegal. The reference was counting a pseudo-legal recapture. Python oracle filters pinned attackers that move off the pin ray and includes the exact fixture, expected +310. | Test oracle only; `src/see.cpp` unchanged | NOT RUN after fix |
| Missing `n6_correctness` executable | Source file and CMake target/test already exist; earlier build stopped at the Search test compile error. Recheck after fixed build. | No new target change | NOT RUN |
| NNUE test timeout | Also times out on the 0.6.0 baseline under the same test window; this is pre-existing and needs a separate isolated timing analysis. | No change | NOT RUN |

The separate `codex/see-promotion-guard-20261220` branch contains a different promotion-aware SEE early-termination guard and promotion-specific tests. It does not explain the pinned e2 recapture in c6f3. It remains a separate unbuilt candidate; do not combine it with the reference-oracle correction without independent test results.

Commits: `060011ce5cfda26f40f12509e876a6632cf758ab`, `e00b765c5e7830cfb4a0da7c2ab7361083ba070f`, `46676bd0372c327034364abc2ebcc62032c08951`, `2b6e1dccee10f809c65fa158b460be37d545a530`.


## Local QA snapshot provenance — 2026-12-20

The adjacent `work/n7-local-qa-20261220` directory is not the authoritative branch worktree. Its older `tests/test_see.py` lacks the pin-aware recapture filter and its oracle-only function returns -20 on the c6f3 fixture. The current branch's test file (blob `60af0d554b877281d379e428f9b321cfb13d83b0`) contains the pin-ray check. A small python-chess-only geometry check confirmed the move c6f3 is legal, e2 is absolutely pinned, and f3 lies outside the e-file pin ray. This supports the test-oracle diagnosis, but does not execute or validate the current C++ SEE-vs-engine CTest, which remains NOT RUN by Codex. The configured sibling Python/CMake/Ninja/clang++ paths exist, but the authoritative N7 source worktree is not available in this local checkout; no build or engine process was started.


## Resource-intensive CTest opt-in — 2026-12-20

Static CMake review showed that unfiltered CTest could start `sprt`, `nnue_train`, and `nnue_datagen_native` alongside ordinary regression tests. Added `BT_ENABLE_RESOURCE_TESTS` (default OFF) so those three tests are registered only when explicitly configured ON; CMake prints the opt-in requirement. Commit `d363bc480f74ab7c99bafb82650b97bed7cc8429`. Intended authorized invocation is a separately configured build with `-DBT_ENABLE_RESOURCE_TESTS=ON`; no build/configure/CTest run has verified this change yet. This is a harness safety guard, not a change to an already-running binary or engine behavior.


## OVERDRIVE static re-review — source 39f631be (2026-12-21)

Static review only; **no build/runtime outcome is inferred**.

| Location | Finding | Exposure / risk | Minimal confirmation |
|---|---|---|---|
| `src/search.cpp:131` `minor_index` | White knight and bishop bitboards are ORed after shifting the bishop bitboard. This is a lossy encoding before the normal 14-bit table hash, so distinct minor-piece layouts can deterministically alias. | Only `CorrMinor` consumes it, and `CorrMinor` defaults off. Experimental mode risk: noisy correction collisions, not a confirmed default-search defect. | Construct two legal positions with distinct minor layouts but identical pre-hash expression; compare correction indices and their effect with CorrMinor on/off. |
| `src/search.cpp:351` QSearch | With QDelta enabled, a checking capture that passed the outer mate exemption can call `gives_mate(m)` again in the delta-prune condition. | Optional path; redundant make/check/unmake on that move. Cache the boolean per candidate only if a test proves identical result and a later profile shows relevance. | Target a checking capture with QDelta on; assert one mate test per candidate and identical qsearch score/PV/nodes. |
| `src/search.cpp:200-215, 685-686` move scoring / SEE prune | SEE is used for capture ordering only when BadCaptOrder is enabled. With default BadCaptOrder=0, the main-search SEE-prune path still evaluates SEE, so SEE-Reuse has no main-path ordering result to reuse under defaults. | Candidate-specific: a claimed SEE-Reuse gain under default production options would be unsupported. | Count SEE calls with the actual production UCI vector, separately for score_moves, main pruning and QSearch. |
| `src/search.cpp:506-510` static eval; `src/tt.hpp:TTEntry`; `src/tt.cpp:pack` | `TTEval` chooses a TT search score after `ev_.evaluate()` has already run. TT stores move, search score, depth, bound, generation and halfmove context; it stores no raw NNUE eval. | TTEval is not a raw-eval cache and cannot eliminate this node’s NNUE call. Adding a raw eval to the 16-byte slot requires losing existing data or changing the slot; a sidecar cache adds memory and collision/coherence questions. | Before coding, instrument raw-eval calls, TT hits without cutoffs, candidate cache hit rate and bytes. Prototype a bounded sidecar only if measured savings can outweigh reduced TT/cache capacity. |
| `src/search.cpp:267-276, 372-397, 685-729` StagedPicker | The current fix uses score-band proof and the same swap-selection semantics, then resumes baseline selection. It still generates the full legal list and eagerly scores all moves; the measured target is selection comparisons, not delayed move generation or score computation. | No statically found missing/duplicate path: it only swaps entries. Exact parity is still **NOT RUN** on this head. Evasions and QSearch need explicit coverage because both call the picker separately. | Run 100-position fixed-node parity with cleared TT/stop reset, plus check-evasion, promotion/underpromotion, TT move and score-boundary fixtures; compare full PV/score/depth/nodes and move multiset. |
| `src/tt.cpp:41-92` TT / Rule 50 | The packed data uses the high byte for the halfmove bucket; clocks below 64 share bucket zero. `tt_mate_usable` checks mate distance, but ordinary non-mate bounds have no corresponding depth-vs-clock guard. | Positive/negative mate normalization is statically coherent; however, the ordinary-score alias `h=0 ↔ h=63` remains an **unresolved static risk** when a stored/search depth can reach the 100-ply draw boundary. Current regression coverage proves the alias and protects selected mate cases, but does not exercise ordinary exact/lower/upper bounds across that boundary. This does not establish practical frequency. | Add a focused end-to-end test with an identical no-pawn position at clocks 0 and 63, compare cold-TT search against entries produced at the opposite clock, and cover exact/lower/upper bounds at depths that can reach 100; verify both reuse directions and Rule-50 result. Separately retain mate-distance tests. |
| `src/search.cpp:1017-1046` time management | NodeTM scales soft-stop between 0.5 and 1.5; TM07 can multiply that by up to 1.8. The hard limit remains separate. | No correctness defect established. The combined soft threshold can reach 2.7× the unscaled threshold, making a combo timing test important. | Compare NodeTM/TM07 off, each singly, and both on under real clocks; record hard-limit and forfeits. |

Issue #56's long-game win-rate comparison is not evidence that the engine loses because of endgame search: the report itself cautions that long-game selection, openings and material classes must be controlled. No PGN-level cause was established here.


### 2026-12-21 — Rule-50 TT cross-clock review

The existing `tests/test_tt_halfmove.cpp` explicitly confirms probe aliasing for `0 -> 63` and `63 -> 0`, then exercises cross-clock **mate** cutoffs. It does not seed an ordinary non-mate score at one clock and test the real negamax cutoff at the other. Because the TT cutoff accepts a sufficiently deep ordinary exact/lower/upper score without a remaining-clock guard, a search reaching `100 - halfmove` plies can observe a different draw horizon than the source context. Mark this **STATIC RISK / TEST NOT RUN**, not a confirmed production bug. The smallest next test is a no-pawn position (so no zeroing move can reset the clock), cold search versus populated TT in both directions, with depth crossing the threshold; start with a seeded-entry test to prove the cutoff path, then use a naturally generated entry if runtime permits.

A true raw static-eval cache is absent. `TTEntry` contains no raw NNUE field; `TTEval` reuses a search score only after evaluation has already been calculated. A sidecar cache would need an exact position tag plus network-generation invalidation and should store only raw evaluation, never correction-adjusted evaluation. Before implementing, measure raw-eval calls on non-cut TT hits and estimate hit benefit against sidecar footprint/cache pressure; current source evidence alone does not establish a net win.


### External architecture cross-check (source review, 2026-12-21)

- Stockfish `search.cpp` currently prefetches the next-position TT cluster and selected continuation-correction entries after move selection. This is a relevant pattern for our already isolated TT-Prefetch candidate; it is not evidence that Blackthink's layout or Ryzen timing benefits. Compare branch `claude/n7-overdrive` with identical build/positions before any integration. [Stockfish search source](https://github.com/official-stockfish/Stockfish/blob/master/src/search.cpp)
- PlentyChess's current search path reads a stored `ttEval` on a TT hit and separates its rule-50-aware hash (`FMR`) from the board hash. That supports the *conceptual* value of a raw-eval cache and explicit clock context, but their larger system cannot establish a Blackthink win. Our 16-byte entry has no raw eval, and sidecar hit rate/cache pressure must be measured first. [PlentyChess search source](https://github.com/Yoshie2000/PlentyChess/blob/main/src/search.cpp)
- These are design references only. No source, constants, weights, or implementation fragments were copied; no license-derived integration is proposed.
