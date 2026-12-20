# N7 Search Experiment Plan

Frozen baseline: 0ff228fb1284ce10d11d61c4fe72427ad1642db6  
Research head at first candidate: d24210bcf6cc74af784cc4c150f4d3ea0207b52d  
No network changed or bundled. No current N7 lease; runtime rows are NOT RUN.

| ID | Hypothesis | Status/default | Memory | Regression | Build | Fixed-node | Time/SPRT | Risks / decision |
|---|---|---|---:|---|---|---|---|---|
| S04 PawnHist | Quiet move evidence grouped by pawn bucket + stm + piece + destination may generalize beyond butterfly from/to history. | IMPLEMENTED; off; weight 1/4 | 384 KiB/Search when enabled | default-off score, weight, clear, cutoff-learning tests added | NOT RUN | NOT RUN | NOT RUN | collisions/correlated signals; retain only if free-search quality and games support it |
| S06-A | Improve LMR context only where trace shows current reduction misses a relevant signal. | PLANNED | none | NOT RUN | NOT RUN | NOT RUN | NOT RUN | no code candidate until trace identifies a signal |
| S06-B | Alternative re-search-depth adjustment for unexpectedly strong reduced quiet moves. | PLANNED | none | NOT RUN | NOT RUN | NOT RUN | NOT RUN | must not duplicate existing post-LMR path |
| S06-C | Modify LMR using separately measured continuation evidence. | PLANNED | none | NOT RUN | NOT RUN | NOT RUN | NOT RUN | validate ContHist in isolation first |
| S07-1 | Validate current 1-ply continuation table and update policy. | AUDIT/PREP | existing table | test gaps listed below | NOT RUN | NOT RUN | NOT RUN | historical ~−2.6 Elo is INCONCLUSIVE; exact manifest required for reuse |
| S07-2 | 2-ply context contribution independently. | Existing option-backed | existing table | component tests needed | NOT RUN | NOT RUN | NOT RUN | may correlate with butterfly and PawnHist |
| S07-4 | 4-ply context. | IMPLEMENTED as runtime default-off ContHist4; requires ContHist=1 | +1.125 MiB/Search when enabled | UCI/storage/lookup tests added, NOT RUN | NOT RUN | NOT RUN | NOT RUN | defer strength test until 1/2-ply baseline is independently established |

## Required sequence

1. Lease readback and exact source/network/binary identities.
2. Build/test default first; save compiler, flags, hashes, full output.
3. Verify UCI options and reset semantics.
4. Fixed-node screen each isolated option with paired FEN/start seeds; compare best move, score, nodes, effective depth, ordering and per-position changes. Screens reject only.
5. Strongest option gets fresh-opening/time-control confirmation; no overlapping matches.
6. Confirm combinations only after individual success; do not sum gains.
7. For every stage report W/D/L, pentanomial, Elo + interval, LLR, NPS, forfeits, network and binary hashes.

## PawnHist technical contract

- Hash index is an 8-bit reduction of existing pawn index. It is not a unique position id.
- Entry key is ((stm*256 + pawn_bucket)*6 + piece_type)*64 + to.
- Quiet moves only. History is ordering only, not evaluation/pruning.
- Updates are a gravity-bounded cutoff reward and previous-quiet malus; score contribution uses integer weight/4.
- Option changes and new-game clear behavior should be verified. No strength result is claimed.


## S00 SMP evaluator-transition reset regression

| ID | Hypothesis | Status/default | Regression | Build/runtime | Decision |
|---|---|---|---|---|---|
| S00 | Helper Search objects outlive individual searches; evaluator changes must clear their private histories to prevent old-network ordering state carrying into the next network. | IMPLEMENTED on N7 branch; affects only evaluator changes | test_uci seeds helper history and asserts clear after EvalFile and EvalMode; tests restore evaluator mode after check. | NOT RUN | Functional fix is statically justified; hold pending focused CTest. No Elo claim. |


## Full one-factor candidate index

| ID | Hypothesis / scope | Status | Default | Storage | Technical test state | Strength state |
|---|---|---|---|---:|---|---|
| S00 | Reset persistent helper histories when evaluator identity/mode changes | IMPLEMENTED | N/A (lifecycle fix) | none added | test-first UCI test added; NOT RUN | no strength claim |
| S01 | Capture History as an in-stage secondary score while preserving BadCaptOrder class | Existing on frozen base | CaptHist=0, BadCaptOrder=0 | existing arrays | source and integration matrix present; NOT RUN on this branch | no result inherited without exact manifest |
| D01 | DiagNoLMR after integer/fractional modifiers | Existing on frozen base | off | none | helper test present; end-to-end LMR matrix NOT RUN | diagnostic only |
| S02 | Isolated Correction History source modes | Existing on frozen base | CorrHist=0 | existing arrays | source update/read tests present; NOT RUN | prior ContHist SPRT remains INCONCLUSIVE |
| S04 | Pawn-structure-conditioned quiet move ordering history | IMPLEMENTED | PawnHist=0 | +384 KiB per enabled Search | tests added; NOT RUN | no screen |
| S05 | Low-ply quiet ordering history | Existing on frozen base | LowPlyHist=0 | +32 KiB/Search when enabled | tests present; NOT RUN | no screen |
| S06 | Context-sensitive LMR | Existing modifiers; no new candidate | existing options off as configured | no new | integer/fractional interaction coverage incomplete; NOT RUN | no new result |
| S07 | 1/2-ply Continuation History | Existing option-backed | ContHist=0 | existing table | index/update source-reviewed; stronger isolation tests needed | old ~−2.6 Elo result is INCONCLUSIVE |
| D02 | Deep inner-node causal trace | Python comparer plus root-identity guard IMPLEMENTED; C++ emitter NOT IMPLEMENTED | absent | bounded target proposed | synthetic tests registered; NOT RUN | not applicable |
| T01 | Low-clock TT cross-context ordinary bounds | audit risk only | existing bucketing | none | current seeded mate suite exists; actual counterexample absent | no conclusion |
| P01 | ProbCut TT gate bound direction | IMPLEMENTED source correction; ProbCut default remains off | none | pure bound/depth/miss/threshold tests added; NOT RUN | no strength result; assess node/TT effects only with ProbCut enabled under lease |

No candidate is promoted. Candidate rows represent research status, not approved 0.7 defaults.


## Additional isolated audit candidates

| ID | Hypothesis | Status/default | Storage | Test | Strength |
|---|---|---|---:|---|---|
| S00a | Root effort must preserve promotion type because NodeTM uses per-move node share. | IMPLEMENTED; affects accounting only | +1.5 KiB/Search | all promotion kinds have unique index; test NOT RUN | no result; NodeTM remains off |
| S07-M | Allocate only active 1/2-ply ContHist tables when cont4 is compile-time off. | IMPLEMENTED; no behavior change | saves 1.125 MiB per Search with ContHist on | table-count test added; NOT RUN | no result |


| S02-M | Eager CorrCont2 storage is unnecessary when mode/table are inactive; lazy allocation can reduce worker memory without changing search decisions. | IMPLEMENTED | CorrCont2 remains off unless CorrHist mode0 and option on | Saves 1.125 MiB/Search in default state | off/on/mode/release tests added | NOT RUN | no result; no source mode changed |


## 15:32 candidate status clarification

- S04 PawnHist remains IMPLEMENTED/off and unmeasured. Its table is 384 KiB per Search while active; option-off now returns the vector memory on apply_params(), and re-enable starts with zeroed entries. Storage lifecycle regression is added, NOT RUN.
- S07-M ContHist table count is two at current compile-time cont4=0. When disabled, the optional table vector is released; re-enable allocates fresh zero values. Regression added, NOT RUN.
- S02-M CorrCont2 remains lazily allocated only for CorrHist mode0 and the option on, then released when inactive. No behavior changes intended.
- D02 Python tool/test is implemented with record-order/duplicate-aware structural comparison, 100,000-record cap and input overwrite protection. C++ inner trace emitter is still NOT IMPLEMENTED, so no engine trace can yet be generated from this branch.
- Runtime/build/screen statuses remain NOT RUN. The next valid lease should spend its first 600 seconds on configure/build and targeted CTest (search, UCI, TT halfmove, trace comparer), with no match or benchmark.


## Diagnostic accessibility candidate

| ID | Hypothesis | Status/default | Regression | Build/runtime | Strength |
|---|---|---|---|---|---|
| D03 DiagNoLMR UCI | The diagnostic switch must be settable through the same UCI path used by experiment manifests; otherwise a requested no-LMR ablation can silently remain at default. | IMPLEMENTED on N7; default 0, range 0..1. | UCI advertisement plus 0→1→0 assignment assertions added in test_uci.cpp. | NOT RUN (no lease). | Diagnostic access only; no Elo claim. |

Implementation: UCI test commit 589b15b12b9ec929c2cde7dfa700944309ae2be4; registration commit 13b696dbd530d8a8158e1d50616e4c7c11535bc4. Any older experimental conclusion that relied on this UCI name remains unclassified until its exact transcript/manifest is audited.


## Historical scope correction — DiagNoLMR (2026-12-20)

The current UCI reachability finding is version-specific. The frozen source commit `0ff228fb1284ce10d11d61c4fe72427ad1642db6` has no `DiagNoLMR` UCI registry entry (source blob `198829c15e982a0efba5de9d026b674bbc218bbc`), so a UCI transcript requesting that option against this baseline could not exercise the diagnostic. This does not establish that all earlier direct-parameter or UCI experiments were ineffective.

At the tip of `codex/n6-h512-search-diagnostics` (`45e76511dfefe85106b665fadcd75cbbdeeda973`), `src/uci.cpp` does register the option (blob `a8b4ae8082b6cee0fad88bc20bf40dd690fd1a54`, line 46). Its `src/search.cpp` snapshot (blob `316cf72d0dcb80903a4b4a66770075635fa64314`) applies `diag_no_lmr` after the integer/fractional branch at line 715. That snapshot therefore does not support a fractional-path failure claim. The older failure report must be traced to its exact source commit and run manifest before any result is invalidated.

N7 now registers the option and has a test for advertisement and 0→1→0 assignment; this remains static-only until the lease-backed UCI/CTest run. The shared LMR-finalizer refactor preserves its intended placement after both calculations, but has not been built or executed.


| D04 DiagNoNMP / DiagNoTTCut UCI reachability | Existing internal switches must be reachable by UCI test manifests to isolate NMP and TT-cut effects. | IMPLEMENTED on N7; both default 0. | test_uci.cpp checks advertised defaults and 0→1→0 assignment. | NOT RUN (toolchain/lease unavailable). | Diagnostic access only; no Elo claim. |

Implementation: UCI regression `8f5ef8ab58af57f5fab91ed5d9bc405c2a2a5faf`; registry fix `8551ee4ac3ec35d590e99dcc167de75292f54c8e`. Six unregistered non-diagnostic thresholds remain unclassified as intentional internal parameters; no change made.


| S07-4 ContHist4 | The existing 4-ply continuation table was compile-time disabled; expose it as an isolated ablation to test whether longer move context improves quiet ordering after 1/2-ply ContHist is controlled. | IMPLEMENTED on N7; ContHist4=0, requires ContHist=1. | UCI 0→1→0 plus storage-size, lookup-at-fourth-ply, shrink/reset tests. | NOT RUN (no toolchain/lease). | Adds one 12×64×12×64 int16 table = 1.125 MiB per Search while enabled; no measured NPS/Elo. |

Implementation sequence: UCI test `1fa1e27d8ccb487122105b17da87216026d2861e`; runtime-selectable field and size-safe table allocation `52392896ccd70967eeb101b6cbe4df5ac9759db0`, `56f67396c2ab6e78874ea476c3650a3e91d078be`; UCI registration `922cab4c159df7b69797ce5b689794a48df6b27b`; direct storage/lookup test `d2c0b74336a78d4b8dcd3730933ecdfe8ee7b3e0`. Changing ContHist4 while ContHist is active resizes and clears the table to prevent stale/incompatible learned state.


### S07-4 first comparison controls

Compare `ContHist=1, ContHist4=0` against `ContHist=1, ContHist4=1`; keep `HistGravity=1` and `LmrHist=0` in both arms. Use the same frozen network, binary except for this option, hash, thread count, opening pairs and time control. Clear learned histories at each game start and use fresh paired openings for confirmation. The option adds context only; it must not be combined with a change to the base ContHist update or LMR in the first screen.


## Status correction — 2026-12-20 16:40–16:50 Europe/Berlin

- The D01 regression now executes the full search path twice with fresh Search/TT objects: integer LMR + DiagNoLMR=1 versus fractional LMR + DiagNoLMR=1. It compares best move, score, depth, nodes and PV. Test commits: `fdc7a96d53faed93f78051d82bea38360cb30ce0`, refined in `ba3e595ebf41e06dfe602edd96cee53992335c5c`. **NOT RUN**.
- D02 comparer now reports whether the two input traces have exactly one identical root key, and the synthetic test covers matching, missing and ambiguous roots. Tool/test commits: `b3cd90c3fb4c3e91aeec4836e55d6150676c78eb`, `f0ab30b8b2955c32096e4ef3fc4d59227eb12f01`. This remains a comparer safeguard; inner-node C++ trace emission is still not implemented.
- T01 remains an unconfirmed static risk: clocks 0–63 share a TT bucket, while a deep search can reach the Rule-50 boundary from clock 63. No fix is proposed without a real-search cold/warm counterexample and measurement of TT hits/nodes.
- N7 branch head before this documentation change: `6d255b5ebeb2a13024cbf251bb604651dfb7a699`; frozen merge-base unchanged. No lease, local CMake/C++/Python tools or execution evidence. All tests remain **NOT RUN**.


## P01 ProbCut gate status — 2026-12-20

The bound predicate now suppresses an optional ProbCut trial only when a sufficiently deep TT exact or upper-bound score is below pcBeta. A lower bound below pcBeta does not suppress the trial. Source and pure-helper regression are present, **NOT RUN**. ProbCut remains off by default. This is a semantics correction; no play-strength or performance result exists.
