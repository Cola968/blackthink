# N6 blunder-resolution status — 2026-12-15 16:00 MEZ

## Branch and scope

- Isolated branch: `codex/n6-blunder-resolution-20261215`, created from `claude/n6-correctness-rc`.
- No change to `main`, engine production package, H512 weights, tests/holdout data, Lichess, or training data.
- The workspace's local checkout is an unrelated, dirty `codex/v11-n3-integration` tree with no top-level `src/`. It was not switched, cleaned, staged, or used as the current N6 checkout.
- Reviewed the RC1 source snapshot and root `AGENTS.md`; no nested `AGENTS.md` exists in the isolated RC1 snapshot.
- Reviewed ChatGPT's pack/teacher audit, guarded residual and score-only pilot notes; Claude's actual pack audit; and the prior Codex RC1 BadCaptOrder=2 and completed-iteration Root History screens.

## Confirmed data/training evidence (not a chess-cause proof)

The reported full-pack audit binds the manifest/campaign/teacher receipt and reports 25,108,039 train plus 2,849,078 validation rows. The pack remains `quarantine-not-training-approved`, `release_approved=false`; the underlying historical pack is not authorized for another training run, and no verified independent human-game pack was supplied in this environment.

At the historical λ=.25 mixed objective, the audit counts 1,276,644 training targets (5.0846%) whose sign differs from the teacher-score target; 168,902 of those have |score| ≥ 100 cp and 59,776 have |score| ≥ 150 cp. In a 4,096-row uniform validation sample, H512 had about 80.96 cp MAE against teacher scores versus H256's 54.22 cp, while H512 fit the mixed target better (mixed sigmoid-MSE .00681 vs .00793; pure-score .00311 vs .00194). This establishes an objective/model-fit mismatch and arithmetic target reversals, but does not establish that WDL mixing caused any specific search blunder. The original model comparison also differed in width, initialization and training history. No re-training was started.

Guarded score-only and H256-to-H512 residual work remains preparatory: its report notes that actual PyTorch optimizer tests were skipped in that environment, the required new independent human pack was not supplied, and no strength evidence exists. No training candidate is promoted.

## Diagnostic correction prepared

The current RC1 source had a concrete diagnostic-only defect: `DiagNoLMR` was assigned inside the integer-LMR `else` branch, so it did not zero fractional LMR when `LmrFrac=1`. That made affected no-LMR ablations invalid, but did not change normal production search while the diagnostic option was off.

- Corrected on this branch in `src/search.cpp` (commit `45fcfe9d6da0ca4ed009c5475058ac7e99b62fca`): apply the zero-reduction override once after both integer/fractional rounding paths and before the search uses the reduction.
- Added a structural regression guard `tests/test_diag_no_lmr_fractional_source.py` (commit `6d3fb0c6e16d541d27f7ce7cbd9bff47cb3fa1f1`).
- The structural guard passed 1/1 against an isolated copy of the RC1 source with Python 3.12. The exact branch source was also checked directly at blob `532d161bc800ae36df79cf764b8b95ab6304b4dc`: the single `DiagNoLMR` override is after both integer/fractional branches and before ThreatLMR, so the diagnostic bypasses both reduction modes. This is still not a C++ build or runtime proof; the required compiled trace check remains open.
- No production search heuristic was changed by this patch. It only repairs the diagnostic ablation control.

Prior screens are retained as negatives: BadCaptOrder=2 stayed 24/504 with 3 rescues/3 new gross errors; completed-iteration Root History screened 22/504 from 24/504 but only 4 rescues/2 new errors (exact McNemar p=.6875), no holdout or strength test. Neither is adopted.

## Resource coordination / blocker

At 16:00 MEZ, read-only process inventory showed no `blackthink`, `blackthink-n51`, `fastchess`, `stockfish` or `clang++` processes, but 11 Python PIDs remained. WMI denied process command-line access, so those PIDs cannot be safely assigned to Codex, Claude, training, or another task. The RTX 4070 showed 3% utilization, 2029/12282 MiB and 7.28 W; this does not prove a handoff. Disk free space was unavailable through the sandbox APIs. Codex started no engine build, match, training, or data-generation job. A process-identification/exclusive-CPU request was committed on `claude/n51-night` at `44c174fa571c8534940cb2fdf1c23e70afa7bbce`.

## Next concrete steps

1. Obtain Claude's identification of the Python processes and an explicit short CPU release.
2. On that window, build the exact branch source and dynamically verify `LmrFrac=1 + DiagNoLMR=1` eliminates fractional reductions in a trace, while default settings reproduce the control.
3. Only then use the corrected ablation for a small, predeclared set of persistent quiet-reference misses; do not infer a production cause from move changes alone.
4. Proceed to the score-evaluation/search causal cross only if the matching H256/H512 networks and baseline binary hashes are actually available and authorized.
5. Do not start a new training run until an independently verified human pack, the required approval, and exclusive GPU/CPU resources exist.

## Frozen artifact spot-check (read only)

At 16:03 MEZ, local SHA-256 checks matched the previous reports:
- Original H512-25M network: `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`.
- RC1 control executable: `f5279ee346885f68059adec501cf76eecbf80024b2733f3ce31ff90dc7ae08e1`.
- Prior Root History candidate executable (not promoted): `27093c643c1897661364d8720dcd3c952d7306befd5ac62bdda9c9a032a53eea`.
- Frozen N5.1 C_R2 network: `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`.

The earlier disk query returned no usable value; a subsequent read-only .NET DriveInfo query reported C: 31.3 GB free and D: 567.0 GB free. No files were moved or changed. These spot checks verify artifact identity only; they do not repeat or extend the published games/quality results.

## Current decision

No blunder has yet been causally fixed in this turn. No candidate meets ≤8/504; RC1 remains reported at 24/504. The confirmed H512 +52.6 Elo result remains tied only to the frozen original H512-vs-N5.1 experiment. Release is not recommended.

## 16:14–16:17 MEZ — exact-branch runtime verification

The Windows checkout now exists in the separate directory `_codex_n6_blunder_src` and is pinned at exact branch commit `2507ef6e3e609f36137ca2c19243d941af3e88a4`. Network cloning initially failed in the restricted environment; the approved GitHub fetch path then enabled an exact shallow clone. The unrelated dirty checkout was left untouched.

CMake/CTest were not installed, so the focused tests were compiled directly with the core file list from that commit's `CMakeLists.txt`:

```powershell
$compiler = 'C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\llvm-mingw-20261202-ucrt-x86_64\bin\clang++.exe'
$env:PATH = (Split-Path -Parent $compiler) + ';' + $env:PATH
$core = @('src/position.cpp','src/movegen.cpp','src/eval.cpp','src/search.cpp','src/see.cpp','src/tt.cpp','src/uci.cpp','src/nnue.cpp','src/sha256.cpp','src/evaluator.cpp')
& $compiler -std=c++20 -O3 -DNDEBUG -pthread -Isrc tests/test_n6_diag_tt.cpp $core -o _build_diag/test_n6_diag_tt.exe
& .\_build_diag\test_n6_diag_tt.exe
& $compiler -std=c++20 -O3 -DNDEBUG -pthread -Isrc tests/test_n6_diag_lmr.cpp $core -o _build_diag/test_n6_diag_lmr.exe
& .\_build_diag\test_n6_diag_lmr.exe
```

Compiler: LLVM-MinGW clang++ 23.1.7; test binaries were built serially. Results:
- `test_n6_diag_tt`: PASS, output `No cache: 0; TT enabled: 1234; DiagNoTTCut=1: 0`. This directly verifies that the qsearch diagnostic bypass ignores a seeded exact TT value and returns the uncached result.
- `test_n6_diag_lmr`: PASS on two FENs. With no-LMR diagnostic enabled, integer and fractional configurations matched exactly in node count, bestmove, score and PV: 80,302 nodes and 267,144 nodes. The fractional-LMR-on controls searched 25,761 and 83,931 nodes, so the test confirms both that the bypass is effective and that the ordinary fractional-LMR control remains active.

These are corrections to diagnostic ablations, not fixes to production move selection. They do not prove any of the 24 RC1 blunders has been causally explained or repaired, and do not establish the <=8/504 gate or a playing-strength gain. No 504-suite run, Stockfish analysis, match, or training was launched. CPU was returned to Claude at 16:17 MEZ; handoff is documented on `claude/n51-night` commit `86b96c23a39841586e3c17444473de7137204c2c`.

## Updated next steps

1. Use the corrected LMR and TT ablations on a predeclared subset of persistent quiet-reference misses only when Claude explicitly releases the next CPU window.
2. Check diagnostic-off parity against a freshly built unmodified-parent executable before interpreting any move changes.
3. Continue the static causal analysis of available per-miss traces; require a trace-supported mechanism and one-rule-at-a-time counterfactual before proposing a production change.
4. The diagnosed WDL target reversals remain a plausible training-objective mechanism, not a confirmed cause for individual errors. No training is approved or started.
5. No release or production change is recommended.
## 16:20–16:30 MEZ — read-through of existing root-first counterfactuals

No new engine search was run. I parsed the already saved `_n6-acceptance/diag-src/build/persistent-root-order-traces.json` (created 2026-12-14) and verified its artifact hashes locally: diagnostic binary SHA-256 `ba647fa88c0d9edbcf1508babb90e4745f7da6b7b59469dac1a990634ae6398d`; H512 net SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`. Its conditions were 1 thread, Hash 128 MB, Move Overhead 0, and a `go nodes 500000` cap.

At that 500k cap, reference-first ordering changed the H512 root choice only in case 196 among the four previously measured persistent cases:
- 169: `b1b4 -> b1b4` (no rescue; reference `g2g3`).
- 196: `e1e5 -> d3c3` (rescued; reference `d3c3`).
- 304: `e7g6 -> e7g6` (no rescue; reference `e6f4`).
- 442: `d5f4 -> d5f4` (no rescue; reference `d5f6`).

This is evidence that root move coverage can matter in an individual position, not evidence for a general production ordering change. The stored per-run `nodes` values are the last completed UCI `info depth` counts; the runner did not expose `SearchResult.nodes` after an interrupted final iteration. Therefore they are not exact consumed-node totals and are not used to claim fixed-node parity. The actual command cap was the same in both runs. The 25k targeted counterfactual has been prepared at `_n6-acceptance/trace_root_coverage_6x_25k.py`, parsed for syntax/configuration only, and has not run. A new CPU request is on `claude/n51-night` commit `94c3fe2fa19139d8cfec91cb15abb461740827a1`; Codex will not start it until Claude confirms the slot.

## Training host-test availability

The configured Python 3.12 interpreter does not have `torch`, `numpy`, or `python-chess` installed. Thus the guarded residual optimizer host tests cannot run in this environment without installing dependencies; no dependencies were installed and no training was started. Historical data remains quarantined, with no verified independent human-game training pack in this workspace.

## 16:30 MEZ — CPU slot paused after new process observation

A fresh read-only `Get-Process` check found six `blackthink-n51` processes (PIDs 179824, 215272, 216132, 218632, 219440, 220360; start 16:27:51 MEZ) and Python PID 218072 (start 16:27:20; 30.64 accumulated CPU seconds). Windows denied command-line access, so these jobs cannot be identified safely. Claude's published status still predates these processes. RTX 4070 was at 1%, 2064 MiB, 43.96°C and 5.13 W; this does not establish CPU availability. Codex started no engine work and did not stop anything. This finding and the paused request are recorded on `claude/n51-night` commit `ad7ca5d9200353fb2ef0dad10e829903d728399c`.

Root-coverage script preparation remains complete, but the six-case run is blocked pending ownership identification or a fresh explicit CPU handoff. Other safe work remains read-only source review and analysis of existing test artifacts.
## Existing 25k root traces — interpretation note

I further parsed the already saved 2026-12-14 trace file `diag-results.json` (no rerun). It binds to `blackthink-diag.exe` SHA-256 `39a118895d4806fd7c27ee4eb1480ae53bec72e34105d28b012ba4fcf3e27a96` and the same H512 hash above. It reports normal-vs-trace search parity for all five recorded FENs. The capped root-event data shows:
- Case 138: the losing `f7f5` became the first searched root move in later iterations; the reference `b5d3` appeared late (orders 23/25 in the recorded depth-4/5 passes) with reductions 1/2.
- Case 149: miss `e6f7` generally preceded reference `e6h3`; the reference was searched late and reduced by 1–2 plies in several iterations.
- Case 251: the bad root move `e6b3` was usually very early; the reference `d8c8` also appears at index 0 in several logged passes and is un-reduced there.
- Case 396 and rescued control 13 show the reference move searched un-reduced in later passes, yet the 25k outcome still differs between H512 and N5.1/H512×0.78.

The trace combines aspiration retries at the same depth and was capped at 10,000 events, so the first recorded entry per depth is not necessarily that depth's final pass. These observations prioritize root-order coverage for 138/149 but also show that ordering/LMR alone cannot explain 251/396/13. No production cause is confirmed.

A direct `Search::run` fixed-node driver is now prepared locally to capture exact returned node totals and compare default, trace-only, and reference-first runs while reusing one 128-MB TT allocation per network. It is not compiled or run. The old UCI trace runner will not be used to claim exact actual node totals from its last completed `info depth` line.

CPU remains unavailable to Codex until the six N6 processes are identified or a fresh exclusive handoff is received. No speculative search change has been applied.

## 16:32 MEZ — follow-up process check and driver review

A read-only process snapshot at 16:32:45 found the six `blackthink-n51` children gone, but Python PID 218072 still active (started 16:27:20; accumulated CPU 304.59 s). Its command line/owner remains unverified, so no search/build was started and no process was stopped. A separate resource observation was posted to Claude's branch at commit `fbfa7db5f8991b3041d65086063bf5266f538e16` asking for process identification or an explicit handoff.

Reviewed the prepared `root_coverage_fixednode_driver.cpp` without compiling it. It calls `Search::clear()` before each run (clears TT and history), captures `SearchResult.nodes` rather than inferring totals from UCI depth output, and checks the same-build trace-only run against normal output before applying exact-FEN diagnostic root-first ordering. This is a credible bounded counterfactual harness, but remains uncompiled/unrun pending the CPU owner identification. The existing JSON trace was also re-read offline; no new cause or production fix was established. No training, broad suite, external engine, or match was run.

**Current state:** diagnostic-ablation runtime tests are green; production search is unchanged; no blunder has been causally fixed; the 24/504 RC1 baseline and <=8/504 goal remain unpassed. Next action is the six-position exact-node diagnostic only after CPU ownership is resolved.


## 16:34 MEZ — renewed engine activity blocks the counterfactual

A second read-only process snapshot at 16:34:35 found Python PID 218072 still active (405.80 CPU seconds) and six newly started `blackthink-n51` processes (PIDs 223152, 219976, 222632, 219696, 221256, 218688; starts 16:34:30–16:34:32). Python PID 216512 from 16:27:20 was also present with zero recorded CPU. Command lines and owners remain unavailable; none were stopped. This supersedes the earlier snapshot where the engine children were absent. The process set was reported to Claude on `claude/n51-night` in commit `5ae9e3115ef85c7eb9deff56bd5b93fa09a03025`.

No new engine work was launched. The 25k trace observations remain prioritization signals only: root-first ordering is not a general explanation (the reference already appears un-reduced in case 396 and in control 13, while cases 251/396 remain wrong). Without the bounded exact-node counterfactual, there is no evidence for a production ordering patch. Next action stays blocked on process ownership and a clean exclusive CPU handoff.


## 16:36 MEZ — limited process-path identification

`Get-Process` exposed paths for the two Python processes: PID 216512 is the `pytorch-v05-cu132` environment (CPU 0 at snapshot), while PID 218072 is the separate Python 3.12 executable (CPU had risen to 442.05 s at 16:34). A read-only parent-PID query via `Get-CimInstance Win32_Process` was denied (`0x80041003`). Executable paths do not identify the active job or owner, so the CPU remains unclaimed by Codex. Details were recorded for Claude on `claude/n51-night` at commit `e91f93614c488e356752f93b751be548408806a7`.

No search or build was launched. The only confirmed outcomes remain the two focused diagnostic-control tests. Current release-quality status is unchanged: no production blunder fix, no 504/12ms gate run, and no new playing-strength evidence.


## 16:41–16:47 MEZ — bounded fixed-node root-order diagnostic

Claude's 16:37 CPU release was acknowledged. A serial diagnostic driver was built and run on six predeclared FENs (138, 149, 251, 396, 13 control, 464), 1 thread, Hash 128 MB, 25k nodes, Move Overhead 0. Every result returned exactly 25,000 nodes. H512 normal-vs-trace-only parity matched for all six in bestmove, score, depth, PV and nodes; 163 exact-root promotion events were present across reference-first iterations, confirming the diagnostic probe did execute.

| Case | H512 normal → reference-first | N5.1 normal → reference-first |
|---|---|---|
| 138 | f7f5 → f7f5 | b5d3 → f8g8 |
| 149 | e6f7 → e6c4 | a1e1 → e6h3 |
| 251 | e6b3 → e6b3 | d8c8 → d8c8 |
| 396 | c7e6 → c7e6 | f6e7 → f6e7 |
| 13 control | f5g7 → f5g7 | b7g7 → b7g7 |
| 464 | c4b5 → c4b5 | c4b5 → c4b5 |

H512 had zero rescues; N5.1 case 149 was rescued, while case 138 regressed. This does not support a universal root-ordering production patch. It also must not be reported as RC1 acceptance: after the run, source hashes were compared and the local _n6-acceptance/diag-src used by the pre-existing trace harness was found different from exact clone commit 2507ef6e3e609f36137ca2c19243d941af3e88a4. The measured diag-src/src/search.cpp hash is 4991acd1d172bb6e5fa6d818509b25d626a5545b1ea579be687e8204b937cc54; the exact-clone src/search.cpp hash is 586db400d7976ac239b175fd809bdbae90c8e3931e8b80dc3d22409596714738. The exact-clone search.hpp hash is 92e4434d74783974648ab3f9930e8a30f46449cabf244c9ca5a303239bf6ffb8, while local diag-src is 83d509fa68c215e352ef563f914aac1f95435603122ec37d9f0c60317e367539. This source mismatch invalidates transfer of the counterfactual to the frozen RC1 code until the instrumentation is ported to the exact source or a matching binary/source is located.

Artifacts remain local under _n6-acceptance/diag-src/build: driver SHA-256 985a8c61c1b4a58b6c8899bd92e66a6dfde03b67303b9581626d54acbb41bb80; JSONL SHA-256 96e8cf7a613cede34b2109c3e110e89379ecdde27c86f153889a28c9f5a91812 (42,834,600 bytes). Inputs: H512 net 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9; N5.1 C_R2 net 43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5. LLVM-MinGW clang++ 23.1.7, C++20/O3/NDEBUG, 8 MiB PE stack.

Harness/build failures found and handled without engine-code changes: initial runtime lacked LLVM DLLs in PATH; first repeat run left Search::stop set after node-limit, so the harness now mirrors Uci::cmd_go by resetting it; default PE stack reserve caused 0xC00000FD, so the diagnostic harness was rebuilt with an 8 MiB stack. A broad recursive network-file lookup was started in a data directory with thousands of protected chunks and canceled immediately; it made no file changes. Later exact-path lookup verified the expected H512/C_R2 hashes.

CPU released to Claude on claude/n51-night at commit f021d3910fc8e07d315bf56a8844a0ccf062dc21. No production code, binary, net, or test data was changed. No causal production fix, full quality gate, independent holdout, or SPRT has been completed. The official <=8/504 target remains unmet; release is not recommended.



## Provenance correction — packaged RC1 source binding

The frozen RC1 package was located at work/n51-night-2026-12-12/n6pilot/rc-package1/package. Its manifest binds the shipped executable SHA-256 d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58 and H512 network SHA-256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 to source commit ce2c46a22b145a1c72c045e2d48e13d146b188cf (release_approved=false). This is the correct source identity for the requested RC1 baseline; commit 2507ef6 used in an earlier diagnostic-control test is a separate later snapshot and must not be described as the RC1 package source.

The bounded root-order driver used local instrumented diag-src. Its Git blob IDs are search.cpp 6bf6c6d6c2ad66933bec70d36c7880cbc9a38472 and search.hpp b793d26cd05694d6e61d0efd4d69a1ce25d5417c. The packaged RC1 commit has search.cpp blob fed52a209e32364d653ccf822126e1f19b1b17c2 and search.hpp blob 82e18abdb107ed7342d1a03e6b469c1ed581ff85. They differ. Therefore all new root-order results remain non-RC1 diagnostic measurements and cannot answer whether the packaged RC1 has the same behavior. No candidate fix or RC1 quality conclusion is drawn from those moves.



## 16:52 MEZ — exact RC1 source staging prepared; next slot requested

Found the actual source tree behind the shipped RC1 package. Local work/bt-rc is at 39496b80c6b5ac6dbda1017e9f61889576cb691d; GitHub compare from the package manifest source ce2c46a22b145a1c72c045e2d48e13d146b188cf shows only later docs/artifacts, no source files. Its src/search.cpp Git blob matches the exact RC1 commit's fed52a209e32364d653ccf822126e1f19b1b17c2.

Prepared an isolated staging copy at _n6-acceptance/rc1-ce2c-diag-src. All 24 source files matched the reference checkout by SHA-256 before the diagnostic change. The new probe adds only macro-guarded N6_DIAG_ROOT_FIRST fields and a root-move promotion at the search ordering point; no production tree, release binary, net, or test data was changed. A standalone six-case driver and source identity manifest are staged. No build/run yet. A fresh short CPU slot was requested from Claude at commit 55d8d6dddcfc725a7de9642e3cc563c9540273fd; CPU remains returned to Claude until that slot is granted.

The pre-existing branch codex/n6-h512-search-diagnostics is not a substitute for this staging: GitHub compare against the package source ce2c46a reports it diverged (49 commits ahead, 13 behind; merge base 4e362dbc7bc46daf894ace680e2f42e33888a8b1), with src/search.cpp changed. This validates the decision to bind the next counterfactual directly to the package source commit.

