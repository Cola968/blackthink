# Blackthink — sequential Stockfish-style acceptance
2026-12-10, phase 0 report. No Stockfish code, networks or labels used.

## State
* **Owner PC conflict gate: UNKNOWN / fail closed.** The current executor is an
  independent Linux host, not W39-GamingPC. It cannot inspect the Ryzen/RTX
  processes or reserve the real test window. No GPU job, live bot, supervisor,
  data generator, existing Claude test or main branch was stopped/changed.
* The last user report confirms 40 N4 epochs/export only. It does not contain
  a passed real-clock N4 admission, actual net hash, 25M count or architecture.
  Absolute reference remains the earlier N3 calibration 2487 (2432–2552);
  no N4/N4+Speed absolute Elo or aggregate gain can be asserted.
* Linux **source/build compatibility only** (no new search benchmarks or SPRTs).
  Verified repository refs and prepared controller with a strict sequence:
  speed patches, all-off search carrier, CorrHist, HistGravity, ContHist,
  SEEPrune, Futility, Singular, ProbCut, future phases.
* All checked Claude branches (movegen-speed, search-n3-s5, n4-dev, lazy-smp,
  n3-integration) still contain `claim_draw=True` in their committed SPRT runner.
  N4 rapid branch and codex/n4-campaign have `claim_draw=False`. Legacy
  observations are not acceptance evidence under the new rule. Do not patch
  active Claude runs; the isolated controller uses only the corrected runner
  and fresh state with the actual-threefold/100-halfmoves contract.
* Regression tool bug: source regress.py took only four FEN fields while
  all five existing positions contain six. This swallowed `bm` behind
  the halfmove/fullmove fields. Corrected parser preserves counters,
  rejects unlabeled positions, validates SAN and compares actual moves.
  Added explicit UCI options for testing the enabled feature; no tablebase
  or book, Threads=1, fresh game per EPD. All five labels now parse.
  This small existing suite is a smoke suite, not evidence that all known
  Lichess/endgame weaknesses are solved. Freeze a larger independently
  adjudicated suite before final promotion.

## Candidate status

|Step|Source commit / evidence|NPS delta|SPRT Elo [95% CI]|regress.py|Decision|
|---|---|---|---|---|---|
|N4 base|actual owner artifact pending|—|—|—|owner admission required|
|AVX2 accumulator|7e9916de; evidence 066b91e|+12.31% synthetic shared Linux only|not measured on N4|not run|candidate, not merged|
|Movegen speed|635ce1ea|Claude N3 measurements only|legacy adjudication, not accepted|not run|source ready|
|Search carrier (all off)|12455204|—|not a strength patch|not run|requires exact parity bridge|
|Correction History|12455204 CorrHist|—|—|not run|queued separately|
|History gravity|12455204 HistGravity|—|—|not run|prerequisite to continuation|
|Continuation (1/2)|12455204 ContHist|—|—|not run|only after gravity passes|
|SEE|12455204 SEEPrune|—|prior N3 legacy observations only|not run|queued separately|
|Futility|12455204 Futility|—|prior N3 legacy observations only|not run|queued separately|
|Singular|12455204 Singular|—|—|not run|queued separately|
|ProbCut|12455204 ProbCut|—|—|not run|queued separately|
|Phase 3|design config|—|—|not run|blocked by preceding decisions|
|Phase 4 SPSA|numeric registry prepared|—|—|not run|blocked by phases 1–3|
|Phase 5|rapid cycle + replay mix; A3 e50179cf|—|—|not run|blocked by admitted teacher|

No candidate merged, no candidate rejected based on new strength games,
newly accepted Elo gain = not measured. Do not sum old N3 deltas.

## Preparation and local execution

Control branch is separate from main and from Claude. The controller does
not run polling/sleeps or background processes. It selects one next candidate
from a hash-bound ledger, not a bulk merge. The owner must use a separate
control worktree; the actual N4 source commit and binary must match the
accepted N4 plan. The `admitted` verifier from the rapid cycle requires
independent fixed-node and time-SPRT evidence, export and zero forfeits.
If the production run has a different report schema, bind/import its true
artifacts and match evidence first; do not manufacture a plan or retrain.

On W39-GamingPC, after fetching the pinned objects, from the control worktree:
```powershell
python tools/stockfish_roadmap.py status
python tools/stockfish_roadmap.py init --n4-plan $actualN4Plan --n4-arm $actualN4Arm --engine $actualN4Engine --worktree $actualN4Tree --source-commit $actualN4Commit --ledger $ledger
python tools/stockfish_roadmap.py prepare --repo $repository --base $actualN4Commit --step avx2 --out $avxTree
```
Preparation uses detached git worktrees and cherry-picks only the exact
source commit. It never checks out/merges main. After initial AVX2 decision,
prepare movegen from the **ledger's current commit**, regardless of whether
AVX2 passed. After movegen decision, prepare the S5 carrier from the current
accepted speed commit, importing only four search/UCI source files from the
pinned common ancestor diff. A conflict is a blocker, never auto-resolved
by overwriting the incumbent. On the carrier, all experimental flags are off.
It may become a test carrier after exact parity, but not the released
incumbent until a feature beats the actual incumbent by SPRT.

Build the engine and trace with the same compiler/release/link options as
the admitted engine; use a new build folder and the Windows runtime stager
from rapid-iteration, with the precise local compiler. The trace harness
requires the actual trained N4 net, not synthetic fixtures. For GNU/Clang
example (adapt existing Windows release flags):
```powershell
# In each detached worktree: production build with existing CMake/toolchain.
# Trace is an extra executable, linked with the SAME core sources/flags.
$src = @("src/position.cpp","src/movegen.cpp","src/eval.cpp","src/search.cpp","src/see.cpp","src/tt.cpp","src/uci.cpp","src/nnue.cpp","src/evaluator.cpp","src/sha256.cpp")
& $compiler -std=c++20 -O3 -march=native -pthread -Isrc @src "$control/tools/stockfish_trace.cpp" -o "$build/stockfish-trace.exe"
python "$control/tools/windows_runtime.py" --exe "$build/stockfish-trace.exe" --compiler $compiler
```
Do not launch the timing/strength command while production tests or generation
run. The status command reads process and CPU/GPU snapshots; an unknown result
blocks execution. Reserve the local GPU/CPU resource window against any automatic
supervisor restart, and pause the bot only after its current games have finished.
No daemon, polling or sleep loops.

```powershell
python tools/stockfish_roadmap.py test --ledger $ledger --step avx2 --engine $avxEngine --worktree $avxTree --base-trace $baseTrace --cand-trace $avxTrace --openings $frozenOpeningSet --epd $frozenRegressionSuite --out $freshResultDir --exclusive-resources
```

Speed gate: classical bench parity (8 traces), plus 11 fixed-depth actual-N4
FENs in scalar and SIMD on both binaries, equal node/score/bestmove/PV;
five alternating runs per binary, median NPS must improve; regression no
new failures and corrected 10+0.1 H1 with zero forfeits. All matches use
same N4, Hash=128, Threads=1 where supported and SyzygyPath empty if available.
All 400 possible opening pairs require distinct positions. If available, use
independent sets per patch and never reuse tuning openings for confirmation.
The controller records exact options and artifact hashes; incomplete/corrupt
runs stay unadmitted. No forced task cleanup or automatic production deployment.

For feature tests use the exact parity-tested carrier binary and its worktree;
the controller toggles only the next option and retains already accepted
options. Compare against the current accepted incumbent, even if the carrier
is not yet admitted. If History Gravity fails, skip dependent ContHist rather
than activate two untested switches at once. H0 / INCONCLUSIVE leave the
current engine unchanged. A local Markdown report is generated alongside
the ledger after each decision; retain evidence in a dedicated result branch.
The output is not an absolute Elo calibration.

## Future phases
Detailed test recipes and dependencies in STOCKFISH-ROADMAP-CONFIG.json.
Phase 3 actual implementations must wait until phase 2 is decided. Staged
ordering changes the search, unlike the already existing noisy-only quiescence
generator; require legality and independent SPRT, not fake node parity.
Capture History is already implemented on S5, as is history malus. 4-ply
continuation, cacheline TT and node-time remain separate candidates.
Lazy SMP from 1f42cea is not merged; test separately only after its own
thread/race and equal-clock gates. No NNUE changes in search matches.

Phase 4: registry includes the exact current UCI-exposed numeric margins and
requires acceptance of their feature flags. History/time parameters need a
confirmed tunable implementation. The claimed SPSA driver was not found at
the inspected paths on current remote branches; do not report it ready or
start it before the source and corrected acceptance harness are located.
Freeze disjoint tuning/verification openings, initial values and seeds.

Phase 5: existing direct pack already filters positions in check, capture/
promotion best moves and other invalid rows while preserving labels; direct
Python fused pack writes 32-byte records (not a demonstrated native C++ writer).
Use admitted N4 as new teacher, 10–15M fresh rows; 25% prior training replay,
6 epochs and unchanged architecture, export/QAT/1000 held-out engine audit
then SPRT. Never combine H512, pairwise, pawn pairs and Threat-Inputs as
untested changes; separate width/activation/A3/threat experiments. A3 source
exists; Threat-Inputs remain design. New teacher data uses no external labels.

## Verification on the independent host
GCC C++20 -O2 compilation and linking succeeded for five separate source
snapshots: N4 rapid baseline, independent AVX2 specialization, movegen port,
all-off S5 search carrier, and all-off S5 carrier with movegen. Engine and
trace binaries were built; no search benchmarking was performed in this phase.
The movegen-to-S5 source three-way merge succeeded without conflicts.
These snapshots are not owner Windows builds or true upstream Git worktrees;
the local controller creates detached upstream worktrees when real Git is
available. No claims about execution on the Ryzen or Windows DLL load.
Seven offline controller tests passed, including fail-closed resource gate,
draw-contract AST check, explicit tablebase disconnection, exact EPD labels,
single-feature order and real detached-worktree isolation in a fixture repo.
