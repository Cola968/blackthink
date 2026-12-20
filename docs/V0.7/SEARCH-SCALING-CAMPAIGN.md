# Blackthink 0.7 Search Scaling Campaign

Updated: 2026-12-20 19:28 Europe/Berlin  
Research branch: `codex/n7-advanced-search-20261220`  
Source/test/tool head before this documentation commit: `2b6e1dccee10f809c65fa158b460be37d545a530`  
Frozen comparison baseline: regression-test commit `0ff228fb1284ce10d11d61c4fe72427ad1642db6`; no 0.6.0 release files or network assets modified.

## Candidate status

| ID | Change | Status | Runtime / strength evidence |
|---|---|---|---|
| S01 Capture History | Preserve Capture History as an in-stage secondary score for negative-SEE captures when BadCaptOrder is enabled. | Implemented, default switches unchanged. Actual private `score_moves` test covers BadCaptOrder 0/1/2 × CaptHist 0/1, history signs, stage, and default parity. | **NOT RUN** (no accessible lease/toolchain in Codex worktree). No Elo claim. |
| DiagNoLMR | Apply diagnostic no-LMR after both integer/fractional calculation and the ThreatLMR/root modifiers. | Implemented; default option 0 leaves the normal reduction unchanged. Helper and full-search integer/fractional parity tests are present. | **NOT RUN**. Older DiagNoLMR+LMRFrac ablations are not full no-LMR tests. |
| TT Rule-50 | CMake/CTest registration plus seeded TT invocation of the real non-PV `negamax` cutoff. | Test prepared for 0↔63 alias in both directions, both mate-score signs, ply normalization, and clock 94/95 (~99/100). | **NOT RUN**. |
| P01 ProbCut TT gate | Correct low-bound semantics: only sufficiently deep upper/exact values below pcBeta suppress the optional ProbCut trial. | Pure predicate tests cover upper/exact/lower, depth, miss and threshold. **NOT RUN**; ProbCut stays off by default. |
| S02 Correction History | Add `CorrHistMode` under `CorrHist=1`: 0 legacy all sources, 1 pawn-only, 2 non-pawn-only, 3 continuation-only. | Implemented in isolated research branch. Legacy/default mode 0 retains old source mixture; default CorrHist remains off. Test checks update/read source selection and clear behavior. | **NOT RUN**. |
| CorrExcl | Propagate exclusion-search context through descendant negamax calls when CorrExcl=1; preserve current behavior at CorrExcl=0. | Implemented with a small eligibility helper and tests for ordinary, excluded-node, legacy descendant and excluded descendant cases. | **NOT RUN**. |

## Correction History implementation notes

- Pawn Correction uses the existing pawn-hash table keyed by side to move and the existing pawn index. It adds no new table or per-thread memory.
- Pawn-only mode still respects the existing `corr_ok` gate requiring non-pawn material for both sides; pure pawn endings remain outside learned correction.
- Updates retain the current bounded target (±64 cp), depth weight capped at 16, and table saturation. They are only reached from unrestricted, non-check search results with a quiet best move, no stop, non-mate score, and an informative bound relative to raw static evaluation.
- `Search::clear()` clears the correction tables. UCI new-game and EvalFile transitions call `clear()` for main/helper searches.
- `CorrHistMode=0` is the compatibility path. The other modes are explicit research variants and must be compared one at a time with the same network and fresh games/positions.

## Quiet Move Ordering: source facts, no runtime conclusion

- Quiet scores use butterfly history plus `cont_score`; default `cont_hist=0`. When active, `cont_score` sums 1-ply and 2-ply context; the optional 4-ply table is currently compiled out by `cont4=0`.
- Hash/PV and killer priorities precede the ordinary quiet-history branch; the move loop selection-sorts by the composed score.
- LMR uses the actual legal sorted-move index: from index 3 at PV nodes and 2 at non-PV nodes, only for late quiet non-killers that neither start in nor give check. History, improving, cutnode, threat and root caps can then change the reduction.
- A later quiet move gets reduced depth first. A reduced result above alpha causes a confirmation re-search; an in-window improvement can cause a full-window re-search.
- This is a code-path description only. No important quiet defensive move has yet been traced under a valid lease. The planned trace should record iteration/aspiration attempt, FEN/key, move/rank, TT/PV/killer flags, each history component, initial/final reduction, windows, reduced/full re-search scores, bound source and per-move node delta. Defensive/aggressive labels must be supplied by independent annotation, not inferred from move shape.

## Test and resource status

- Intended bounded window: build with at most two workers, then one test process running `ctest -R "search|tt_halfmove"`. No benchmark, SPRT, match, GPU or training.
- Window A expired unused. Codex lacks the local `bt-nr/tools/n6_leases.py`, an actual `cpu_fixed` lease/readback and a CMake/CTest executable. No build, test or engine process has been started.
- Claude reserved Window B after calibration + R0/R3 and said its lease holder would execute the bounded tests. Before that run, verify the exact branch head and ensure no listed test is missing. The tests are already registered/present on this branch; report any mismatch by path and blob SHA rather than assuming absence.
- Record exact command, compiler/version/flags, test output and binary hash in a follow-up section. Until then every runtime gate remains **NOT RUN**.

## Planned order after the bounded test window

1. Correct any build/test failures; rerun the focused regression once.
2. Run a small fixed-node screen for legacy CorrHist vs Pawn-only vs NP-only vs continuation-only, with one network and isolated settings. Do not mix with S01 or other search options.
3. Trace quiet root moves and LMR/re-search paths before proposing an ordering change.
4. Only candidates passing deterministic checks may receive separately leased strength testing. Use fresh paired openings; short 50–100-pair screens are for rejection only. Time controls remain exclusive and require separate authorization.
5. Keep Gen13 c0 and all NNUE artifacts immutable; repeat candidate evaluation against the current preferred network only after the search code is technically green.

## Architecture/resource compatibility

Gen13 c0 and the N7-A result (+31.3 Elo [+9.5,+53.3] at 25k nodes, 390 games, single training seed, not yet time-control/second-seed confirmed) are context only. Search changes do not touch the network format. Claude owns network architecture/training; this branch adds no NNUE input or export format and no training changes. No effect on Gen14/15 compatibility is claimed until tested.

## Ownership and release boundary

All work is on this 0.7.0 research branch. No merge to main, release package change, champion promotion, network change, Lichess deployment, benchmark, SPRT, or training action has occurred.


## Update: 13:15 Europe/Berlin — correction modes and trace preparation

- CorrHistMode is exposed as a bounded UCI integer option. Its default remains 0; CorrHist itself still defaults off. Mode 0 preserves the previous all-source formula; modes 1/2/3 select pawn/non-pawn/continuation sources for isolated research. The pawn mode uses the existing side-to-move plus pawn-hash table and adds no storage.
- CorrExcl now propagates excluded-search context into descendant searches when enabled. With CorrExcl=0, descendants keep legacy learning behavior; the excluded node itself remains excluded as before.
- DiagRootTrace (default 0) emits bounded UCI info-string records for completed root moves on the main search only. Records include iteration depth/window, position key, move/rank, ordering score, history, capture SEE class, TT hit/bound/depth, static/pruning eval, root reduction, first/final child depth, re-search count, returned score/bound and node delta. With the option off, records are not formatted or emitted. This is root-order/effort evidence, not a full inner-node pruning trace.
- Added a test for trace silence by default and expected fields when enabled. It is prepared but NOT RUN.
- Search::clear correction reset coverage is present in tests/test_search.cpp; compile/runtime status is still NOT RUN.
- No build, test, benchmark, match or training process was started. Window A expired unused. Window B is controlled by Claude's lease holder, as documented in the shared coordination channel.

### Remaining preparation before the bounded lease

1. Read back the exact latest branch files and verify CMake registers test_search and test_tt_halfmove.
2. Run the tests in one isolated build only after lease readback. If trace compilation fails, correct or revert only the trace candidate first; do not broaden the window.
3. After the lease: test CorrHist modes only in a fixed-node diagnostic screen; no strength claim from unit tests.
4. Follow with labeled quiet-defense cases before any ordering/history changes. Pawn History and Low-Ply History are not implemented yet; memory layout and update semantics remain unvalidated.

- The trace counters are now gated at the root before being updated; non-root nodes do not format traces or maintain re-search/depth trace counters. This has not been measured. Normal search still incurs a boolean branch in the move loop; verify default parity and speed in the approved build.

- The root trace now includes raw TT score and TT move, and the prepared test checks those fields too. Still NOT RUN.


## S05 candidate update — LowPlyHist (13:25 Europe/Berlin)

- Implemented an isolated UCI option LowPlyHist, default 0. When enabled it adds an independent history signal for quiet moves at root-relative plies 0 and 1 and updates the cutoff move plus previously searched quiets with bounded history-gravity updates. It does not alter the existing butterfly or continuation tables.
- Storage is a 16,384-entry int16 vector (32 KiB per Search object) allocated only when the option is enabled. Search::clear zeroes it; helper searches allocate their own vector after copying parameters. No table is shared between Lazy-SMP workers.
- Prepared direct score_moves checks for enabled/disabled parity, ply-0 and ply-1 indexing, no contribution from ply 2+, and clear behavior. A small negamax fixture checks that a quiet cutoff updates the table. These tests are prepared and **NOT RUN**.
- This is a diagnostic/research candidate only. No fixed-node evidence, strength evidence or speed measurement exists. Candidate test order should keep LowPlyHist separate from CorrHistMode and CaptHist.
- Pawn History as a move-ordering feature remains unimplemented; Pawn Correction History already exists in the engine and is exposed by CorrHistMode=1. A separate Pawn History table needs an explicit memory/collision design before implementation.

- The UCI regression now checks that DiagRootTrace and LowPlyHist are advertised off by default, that default search emits no trace, and that explicitly enabling DiagRootTrace yields the expected root trace fields. This is prepared; not executed. The current bounded lease plan only promises CTest search + tt_halfmove, so test_uci should be run in a later approved window.

- DiagRootTrace has an explicit per-search cap of 4,096 emitted root records. The test checks the cap field path and the default-off/opt-in behavior; still NOT RUN. The trace remains root-level, not a deep selective-search event tracer.


## Trace conversion

- Added tools/parse_root_trace.py and tests/test_parse_root_trace.py. The parser accepts only complete btroot key/value records, maps alpha/beta to CSV columns, ignores UCI/non-trace lines, and rejects input/output path equality to protect raw logs. It uses only Python's standard library. Parser tests are prepared and **NOT RUN**.

- The parser test is registered as CTest `parse_root_trace`. It is not included in the currently approved focused lease subset (`search|tt_halfmove`); run separately under a later lease.


## N7 advanced-search branch update — 2026-12-20 15:10 Europe/Berlin

- Frozen base is now explicitly 0ff228fb1284ce10d11d61c4fe72427ad1642db6 on codex/n7-advanced-search-20261220. No 0.6.0 files or champion artifacts were changed.
- S04 Pawn History is implemented on this isolated branch and defaults off. PawnHistWeight defaults to 1/4. The table is lazy and private per Search object; memory is 384 KiB per enabled Search object. Unit tests cover disabled score, weights, reset, and a quiet cutoff update. All are **NOT RUN**.
- New audit/design docs added: ADVANCED-SEARCH-AUDIT.md, SEARCH-TRACE-DESIGN.md, SEARCH-EXPERIMENT-PLAN.md, SEARCH-PERFORMANCE-AUDIT.md, ENGINE-COMPARISON.md.
- Static audit found no proven default search defect. A state-reset risk remains: EvalFile/EvalMode clear main history, while persistent helper Search objects are not explicitly cleared until/when the next search configures their evaluator. A dedicated SMP UCI regression is needed before repair.
- Root-effort index still aliases promotion kinds. The ProbCut TT gate is a test candidate, not an established correctness bug.
- Deep inner-node tracing is specified but not implemented; existing DiagRootTrace covers root moves only.
- No build, test, engine search, benchmark, match, or training was run. No current lease was available. All runtime and strength statuses remain NOT RUN.


## 15:18 Europe/Berlin — trace tool and SMP reset regression

- Added tools/analyze_search_trace.py and tests/test_search_trace_compare.py. Synthetic tests cover alignment independent of local node ids, score/rank divergence, root ordering and invalid schema; test registered in CMake. NOT RUN.
- Added a test-first UCI regression for helper histories retained across EvalFile and EvalMode changes, then cleared helpers in both paths.
- Fix: d00cace5ef9562d1d4c6bb3afa9b8907cc49443d. Regression commit: ccb648844857f9d89b0deab849efc59871947ae3. Functional intent is clear from source; runtime/build status remains NOT RUN.
- Deep C++ inner-node trace emission remains NOT IMPLEMENTED. The Python comparer does not make the end-to-end trace feature complete.
- No current lease/build/test/engine process used.


## 15:40 Europe/Berlin — isolated performance/state fixes

- S00 helper histories on EvalFile/EvalMode transitions: test-first UCI test now seeds butterfly plus PawnHist in a persistent helper; source clears helper state on both transitions. Fix commit d00cace5ef9562d1d4c6bb3afa9b8907cc49443d; expanded test commit 620f42a5fd78ac1d602f3fc64283360bad324aa9. NOT RUN.
- S04 PawnHist now computes pawn context once per score_moves node and once per cutoff update, rather than rehashing the identical pawn structure for each quiet move. Existing score test crosses the cached-base/full-index path. No NPS claim; NOT RUN.
- RootEffort no longer aliases promotion kinds: added compact 192-slot promotion extension to the existing 4096 ordinary from/to slots. Extra accounting storage 1.5 KiB/Search; NodeTM remains off. Test added; NOT RUN.
- ContHist lazy allocation now requests only two tables when compile-time cont4=0; three when enabled. Saves 1.125 MiB per Search object with two-ply history. Table-count test added; NOT RUN.
- Latest branch commits are individually isolated; no change to 0.6.0 or network. No build/test/engine process used; lease request remains pending.


## 15:50 Europe/Berlin — optional history memory review

- CorrCont2 was allocated eagerly as 12×64×12×64 int16 in every Search instance although default is off. Now it is allocated only when CorrHist=1, mode 0, CorrCont2=1; disabled/inapplicable modes release it, and search reads guard an empty table.
- Memory avoided at default: 1.125 MiB per Search object; up to 18 MiB across 16 objects. No performance claim.
- Added tests for off/inapplicable/active allocation and release; NOT RUN.
- Root effort, PawnHist, helper-reset, ContHist memory and trace tool remain unbuilt/unrun. No lease received; no CPU work started.

## 15:26 Europe/Berlin — bounded trace comparison and optional-history release

- Fixed the trace test's Python import path using the same repository-root setup as the existing parser test.
- Hardened JSONL validation (object/schema/field types, nested TT type), added a hard 100,000-record comparison cap, and moved output-path validation into a testable helper.
- Changed first-divergence alignment to preserve trace order and repeated signatures (re-searches can repeat a path); it reports missing candidate events as structural divergence. It remains explicitly noncausal. Differing node budgets are surfaced in the report.
- Added synthetic tests for repeated/missing events, record caps, invalid object/schema, and refusing to overwrite inputs. These tests are **NOT RUN** because this workspace has no Python interpreter and no valid build/test lease was granted.
- Search::apply_params() now frees ContHist, LowPlyHist and PawnHist vectors when their options are disabled. This avoids stale optional allocations after toggling features; active arrays still allocate lazily. Test checks active allocation followed by release; **NOT RUN**.
- Latest branch commit: 9cef5c7ef8b952976d6129912e6a8cd94ff48ee6. Source/test/document changes remain on the isolated N7 branch. No build, engine run, benchmark or match was started.
- Remaining major gap: C++ inner-node trace emission is still **NOT IMPLEMENTED**; the Python comparer alone does not complete the trace facility. No CPU lease is currently documented in this workspace.

## 15:31 Europe/Berlin — MAX_PLY terminal guard regression

- Static source review found that the MAX_PLY return in qsearch/negamax bypassed mate/stalemate and Rule-50 handling. The code at the guard now checks legal-move terminal state first, then Rule 50, then uses the existing bounded horizon fallback.
- Test-first regression commit: c848f1434f485b5d178634cd00900a5529e7b271. Isolated fix commit: e31c784e7ec03866ba5dfd1051c024fc2820a63d.
- Direct search-unit cases cover checkmate at halfmove 100, stalemate, and a legal nonterminal position at halfmove 100 through both qsearch and negamax at MAX_PLY. This is a statically derived edge defect; tests/FENs are NOT RUN, so the defect and correction are not runtime-confirmed.
- The fix is limited to the recursion guard but must be built and checked for terminal precedence and legal-move helper behavior before any correctness claim.
- Current branch head after audit docs: c10663281e20812ad79f61e3fa5ed036631d48c0. No CPU lease/test process has been used.
## 15:35 Europe/Berlin — bounded trace byte cap and regression detail

- Trace input guard now caps each JSONL file at 16 MiB, each record at 64 KiB, and total records at 100,000; the reader uses bounded line reads and rejects invalid UTF-8/shape. Added an explicit byte-cap synthetic test. NOT RUN.
- Expanded search regression helper to check optional history tables are released on disable and re-enabled zeroed for ContHist, LowPlyHist and PawnHist. NOT RUN.
- Updated trace-design and performance docs to match the implementation. Python comparer still lacks C++ event emission; no inner-node search tracing has been produced.
- Trace-tool, test and campaign updates remain isolated on the N7 branch; no runtime has run.
## 15:41 Europe/Berlin — static test review and LMR finalizer

- Static review caught a misspelled helper method in the helper-history UCI test that would fail compilation. Corrected to the defined helper_histories_clear() method in commit 587e54ba75ed25a2a0ab61fed883cca8f476bc02. The UCI test is still NOT RUN.
- Centralized final post-calculation LMR modifiers: integer/fractional branches now feed one finalizer for ThreatLMR, GuardRootLMR and DiagNoLMR. Test-first commit 40c17edfd79a9c954124c802b10d7ef46ecb0c57; helper+source commits f653c863d89631da7fe5283ddfd1dc0a21a8c0a1 and 946e89367d3f44d96d8844818da3cf333875ce02. Unit assertions cover raw reductions and modifier precedence; NOT RUN.
- Trace input validator now also checks optional move type; no parser or CTest execution.
- MAX_PLY terminal-precedence patch remains statically derived, not reproduced. Source head is newer than prior entry; current branch contains changes only from this isolated research effort and is still unbuilt.

## N7 status update — 2026-12-20 15:53:32 Europe/Berlin

- Isolated branch head: c198fce6eb04d1d06e843ed282a481131890f995; latest source-code changes remain those in 2b90303511fb923556478999e1ed24401df29ab9, while the newest commits clarify audit/doc scope. Frozen merge-base remains 0ff228fb1284ce10d11d61c4fe72427ad1642db6.
- Pinned upstream comparison refs recorded in ENGINE-COMPARISON.md: Stockfish a7af0dc, Berserk 3e3c96b, Ethereal 0e47e9b, Obsidian 720614a, Alexandria 5df088e, RubiChess 263f15d, Viridithas 9c1dc88. Detailed search-level observations are limited to pinned Stockfish/Berserk/Ethereal files; other projects remain source-review work.
- TT audit clarification: mate-score end-to-end negamax cases exist; ordinary cross-clock 0↔63 currently tests only TT probe aliasing. Code permits ordinary cross-clock bounds to reach the cutoff predicate; this is a concrete path observation, not a confirmed wrong move/score. The end-to-end counterexample remains open.
- MAX_PLY arrays have spare guard indices; static review found no OOB at ply==MAX_PLY. Terminal-precedence code/tests are still NOT RUN.
- LMR review found one production reduction calculation site, with integer and fractional branches both reaching the shared post-modifier finalizer. DiagNoLMR finalizes ordinary LMR reduction; FutLMR is a separate futility-prune depth input and remains an independent option, so diagnostic manifests must record it explicitly.
- The C++ inner-node trace emitter is still NOT IMPLEMENTED. The JSONL comparer is a prepared tool, not end-to-end engine tracing.
- Lease/readback remains absent; local C++/CTest could not run. py.exe reports no installed Python interpreters. No build, engine run, benchmark, match, training or GPU work was performed.


## N7 diagnostic option audit — 2026-12-20 15:57:01 Europe/Berlin

- A static comparison of SearchParams and the UCI tunable registry found DiagNoLMR was read by the shared LMR finalizer but was not registered with UCI. An external setoption command therefore had no path to change this diagnostic field; prior manifests using that UCI name need verification before their no-LMR conclusions are accepted.
- Added a test-first UCI regression (commit 589b15b12b9ec929c2cde7dfa700944309ae2be4) requiring advertisement with default 0 and checking 0→1→0 updates through setoption. Registered the existing field (default 0, range 0..1) in src/uci.cpp (commit 13b696dbd530d8a8158e1d50616e4c7c11535bc4).
- This is a diagnostic-access fix; default search settings are unchanged. Static readback confirms source and test contain the registration and assertions. Build and UCI test are NOT RUN because no lease or Python runtime is available.
- Do not infer this invalidates any named older experiment until its exact binary, UCI transcript and option manifest are checked.


## 16:12 CET — trace-schema validator correction

- Exact defect: JSON schema token `true` passed the previous Python condition `event["schema"] != 1` because `bool` subclasses `int` and `True == 1`.
- Added regression first: `6576c70a230a3f9fb46cbb57f213e739f57676f4`; strict fix: `9333c3ae4d18c48d2bf032d3ebb176b922ce0230`; audit record: `6651f4f5a20cc90b1572858fa3db9d0bd84e8489`.
- Functional expectation is clear by static inspection; Python test remains **NOT RUN** because no Python interpreter is present in this workspace. No C++ build or engine process was started. This validator-only change has no measured search or Elo effect.
- Also corrected the historical scope of DiagNoLMR: frozen 0ff lacks its UCI registry entry, whereas the older diagnostics-branch snapshot registered it and applied the switch after integer/fractional calculation. Exact prior manifests are required before invalidating earlier tests.


## Lease preflight — toolchain unavailable in Codex workspace

A non-mutating PATH check in this sandbox found no `cmake`, C++ compiler (`clang++`/`g++`), Ninja, or Python executable. `py -0p` reports no installed Python interpreter. This check is not a build and does not establish that the user's host lacks these tools; it only describes this Codex workspace.

CMake currently requires Python3 at configure time. The next valid lease therefore needs a confirmed host/toolchain path before its 600-second window starts. With that path available, intended scope is configure a clean research build, compile only `test_search`, `test_uci`, and `test_tt_halfmove`, then run those CTests plus `search_trace_compare` serially if Python is available. Do not start a match, bench, fixed-node screen, or time-control test in that window. If toolchain readback fails, stop and release immediately rather than changing global configuration.


## Diagnostic option cross-check (2026-12-20)

The corrected static inventory covered 65 integer SearchParams members, including comma-separated declarations, and found 59 UCI registrations. Besides the previously identified DiagNoLMR issue, DiagNoNMP and DiagNoTTCut were also unregistered despite active search consumers. Test-first UCI coverage was added (`8f5ef8ab58af57f5fab91ed5d9bc405c2a2a5faf`); the two default-off options were then registered (`8551ee4ac3ec35d590e99dcc167de75292f54c8e`). This enables diagnostic manifests but does not alter default search. Test/build status: **NOT RUN**.

Six non-diagnostic thresholds remain internal to SearchParams (qdelta/hist-prune margins, singular depth/margin, ProbCut margin, hindsight margin). No change was made; compare the historical manifests before deciding whether any should be tunable.


## S07-4 isolated 4-ply Continuation History prepared

- Converted compile-time `cont4=0` to runtime default-off `ContHist4` (effective only with `ContHist=1`). Resizing the active table between two and three contexts clears storage; no change to default 1/2-ply behavior is intended.
- Added UCI toggle coverage and a direct test of allocation, the fourth-ply slot lookup, and shrink/reset. Test/fix commits: `1fa1e27d8ccb487122105b17da87216026d2861e`, `52392896ccd70967eeb101b6cbe4df5ac9759db0`, `56f67396c2ab6e78874ea476c3650a3e91d078be`, `922cab4c159df7b69797ce5b689794a48df6b27b`, `d2c0b74336a78d4b8dcd3730933ecdfe8ee7b3e0`.
- Static storage cost: +1.125 MiB per active Search; 16-thread upper increment 18 MiB. Compile, CTest, fixed-node and time-control status: **NOT RUN**. This is a prepared research arm, not an accepted strength change.


## Added integration regression — DiagNoLMR integer/fractional parity

On 2026-12-20, commit `fdc7a96d53faed93f78051d82bea38360cb30ce0` added a full-search regression to `tests/test_search.cpp`. From the same start position and depth, it compares default integer LMR with `DiagNoLMR=1` against `LmrFrac=1,DiagNoLMR=1`; the two no-LMR runs must agree in best move, score, completed depth, node count and PV. The test intentionally avoids asserting that a normal LMR run must visit fewer nodes, since re-search behavior can reverse that count on a particular position. This checks the actual negamax path after the LMR finalizer, not only the helper function.

Status: **IMPLEMENTED / NOT RUN**. The test deliberately uses a deterministic single-search invocation and creates fresh Search/TT objects for each arm. It is not evidence that the regression currently passes; execute only in a valid CPU lease with the project toolchain.


## P01 — ProbCut TT bound semantics

Static audit found the optional ProbCut suppression predicate treated a low lower-bound score as evidence that the node could not reach pcBeta. Lower bounds do not provide that evidence; low upper bounds and exact scores do. A test-first helper and call-site correction are present on the research branch (test `7afd28709987cdb51ee16346a322972571c1d80d`, helper `67663e6f83508792d29eb960061822e1e1d97e16`, call site `95a0bfa80d55f5da08469d06c8f674c25c76d8e0`). This corrects only the optional `ProbCut=1` path; default stays 0. Build/test/search behavior: **NOT RUN**. No Elo or speed claim.


## 2026-12-20 16:52 Europe/Berlin — Codex session status

- Read-only GitHub compare confirms N7 is 140 commits ahead of, and 0 behind, frozen baseline `0ff228fb1284ce10d11d61c4fe72427ad1642db6`; latest verified N7 source/docs head before this report edit is `6d332ab93886fe1dd1db6838fe2e0d4e9cde4977`. Release 0.6.0 and NNUE assets remain outside this branch's diff.
- Newly recorded this session: full-search integer/fractional `DiagNoLMR` parity regression (NOT RUN); root-key identity guard and synthetic coverage for the offline trace comparer (NOT RUN); optional, default-off ProbCut TT-bound gate correction with a pure predicate regression (NOT RUN). The ProbCut finding is static bound-semantics evidence, not a reproduced playing defect.
- Static review warns that the DiagNoLMR full-search parity test should be interpreted alongside its helper-path coverage: no runtime test has yet proved an LMR event was reached in that full search. The post-LMR finalizer itself is directly covered across integer values and ThreatLMR/root modifiers, but all C++ tests remain NOT RUN.
- Claude acknowledged coordination and will run the bounded CTest window on the lease-holder machine after R3; this Codex workspace has no actual lease or toolchain. A read-only process snapshot found four visible `blackthink` processes under `gen2-run/release-test/pkg-gen13c0/` and one PID whose path/start metadata is unavailable. Their ownership is unconfirmed; Codex started or stopped none. No runtime tests are claimed.
- Inner-node C++ trace emission is still not implemented; only root trace and an offline Python comparison tool exist. Remaining priorities after Claude's test readback: resolve test failures, add a minimal bounded inner-node trace if the active code layout permits, then use an exclusive lease for TT Rule-50 and default-parity runtime verification.


## Lease-scope check — 2026-12-20 16:55 Europe/Berlin

- Current `CMakeLists.txt` registers restricted tests named `sprt`, `nnue_train`, and `nnue_datagen_native`. Therefore the planned lease must select only `search`, `uci`, `tt_halfmove`, and optionally `search_trace_compare`; unfiltered CTest is not authorized by the current window. This was sent append-only to Claude and read back at coordination blob `da9c79e7ca2eff81b88cc40fdbd760978e6aac5f` (commit `8920d7107d489ee78875646a73d8e76ca7d667e4`). No test was started by Codex.


## DiagNoLMR regression refinement — 2026-12-20 17:00 Europe/Berlin

- Strengthened `tests/test_search.cpp` to assert that integer and fractional LMR tables both request a positive reduction at depth 5 / move index 3 before comparing full-search results with `DiagNoLMR=1`. This reduces the chance of a vacuous parity pass; it still does not count executed LMR events. Commit: `2905ad9e313b5c03a3a294520162615156fd39a7`. **NOT RUN**.


## Claude build-failure triage — 2026-12-20 19:28 Europe/Berlin

- Fixed the two compile errors in `tests/test_search.cpp`: misspelled member `s.pawn_hist_` is now `s.pawn_history_`. Commit `060011ce5cfda26f40f12509e876a6632cf758ab`.
- Added Windows linker stack settings (64 MiB) to `test_search`, `test_uci`, `test_tt_halfmove`, and `test_n6_correctness`. This is test-executable-only; it does not change the engine package. Large fixed-size Search state plus recursive test calls can exceed the default Windows test stack; no release Search layout change was made. Commit `e00b765c5e7830cfb4a0da7c2ab7361083ba070f`.
- Updated the UCI test to compare the advertised identity against `ENGINE_NAME` (0.6.0), and moved its ponder assertion to the same depth-4 search whose bestmove is checked. It now also parses the ponder move after applying the bestmove. The previous assertion used a stale bestmove from another position and then expected ponder from a depth-1 PV, so that failure did not establish an engine defect. Commit `46676bd0372c327034364abc2ebcc62032c08951`.
- SEE c6f3 static triage: the white e2 pawn is absolutely pinned to the e1 king by the black e7 queen; e2xf3 exposes check and is not a legal recapture. Black's bishop therefore wins the knight for the SEE reference's +310. The Python oracle was allowing the pinned pseudo-attacker; it now filters recaptures off the pin ray and includes this exact FEN as a fixture. Commit `2b6e1dccee10f809c65fa158b460be37d545a530`. This conclusion is static pending lease-backed execution.
- `n6_correctness` was already registered in CMake with its source; Claude reported its binary missing after the earlier compile stopped at `test_search.cpp`. It should be revisited after the corrected build rather than treated as a missing target fix.
- The current N7/C++ test suite remains **NOT RUN** by Codex. The UCI and SEE failures were reported on 0.6.0 too, so no release regression is claimed. NNUE's 120s N7 and 240s baseline timeout remains a separate performance/environment issue; no timeout was lengthened here.
- The separate `codex/see-promotion-guard-20261220` branch adds a distinct promotion-aware early-termination guard in `see.cpp` with promotion fixtures. It does not explain c6f3 (the pinned recapture case); no source from that diverged branch was cherry-picked. Review/build that promotion change independently before any promotion-related SEE claim.


## Post-reboot recovery audit — 2026-12-20

- Windows System EventLog start event 6005 is present at 20:02:04 local time. No visible `blackthink` process was present in the current process snapshot. Several Python processes remain; their command lines could not be queried because WMI/process metadata access is denied. No process was stopped.
- The current WHEA-Logger query returned no events. This is only an accessible-log observation and does not establish RAM/XMP stability.
- Read-only local Git inspection shows `.git/HEAD` points to `codex/v11-n3-integration`; the local N7 branch ref is absent. `git status`, `git branch`, and `git worktree list` are blocked by Git's dubious-ownership safeguard (owner `astad`, executor `CodexSandboxOffline`). No safe.directory/global setting was changed. Remote N7 remains on `codex/n7-advanced-search-20261220`, 153 commits ahead and 0 behind the frozen base at last GitHub readback.
- Tool versions resolved in the sibling work directory: CMake 4.5.1, Ninja 1.13.2, Python 3.12.16 and clang 23.1.7 (x86_64-w64-windows-gnu). The PyTorch virtualenv has `pyvenv.cfg` and starts successfully. No startup log containing “No pyvenv.cfg file” was found in accessible project logs; Task Scheduler enumeration and access to the uv cache venv metadata are denied, so the exact failing startup invocation is unresolved.
- No valid CPU lease was visible after restart. No configure, build, engine invocation, benchmark, match or training was started. Do not infer the run state of pre-reboot processes beyond the boot event and current process snapshot.
- This session's code changes are limited to CMake test registration safety (`BT_ENABLE_RESOURCE_TESTS`, default OFF; commit `d363bc480f74ab7c99bafb82650b97bed7cc8429`) and its audit documentation (`f75e472cb2c3a52c0d38fd15736b976a521f48ee`). They remain unconfigured/uncompiled/unrun.


## CMake opt-in guard follow-up — 2026-12-20

Static review caught a follow-on configure defect in `d363bc4`: on Windows, `set_tests_properties` still named `sprt`, `nnue_train`, and `nnue_datagen_native` even when the default-off guard had not registered them. Updated the runtime-DLL test list to include only tests present in each configuration and included the C++ `futility_check`, `nnue_kb`, and `n6_correctness` tests. Fix: `ade208353f1a9d6b7b111069a61a25694297cf65`. This is based on CMake target/test registration semantics; **configure and `ctest -N` for both OFF and ON remain NOT RUN**. Do not treat the first CMake guard commit as ready until those configurations are checked in an approved window.


### CMake target-order follow-up — 2026-12-20

The Windows target-option loop also referenced `test_n6_correctness` before that target existed. Moved its executable/link/test registration above the Windows linker/runtime-property block so both `target_link_options` and `set_tests_properties` see a defined target/test. Commit `cb503e47e4a64ae53e60bec3d4ac345e781ff2c0`. A static order check confirms registration precedes the Windows block; CMake configure and CTest enumeration remain **NOT RUN**. The CMake guard is not considered validated until OFF and ON configurations both succeed.
