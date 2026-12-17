# N6 Gen 8 search-work readiness

**Timestamp:** 2026-12-17 15:34 Europe/Berlin  
**Branch:** `codex/n6-time-soft-budget-20261216`  
**Scope:** static source review and experiment preparation only. Codex has not built, searched, or started a match in this update.

## Resource gate and current champion

The local scheduler was re-read at 15:33:25 CET. `cpu_window.json` still says `owner=claude`, task `train-h512-a8w`, PID 81592, `next_owner=claude`. Claude's heartbeat says the same process is running. Therefore no Codex engine build, match, SPSA, or search was started.

Gen 8 is not yet a completed handoff. A8's fixed-node result against A6F is promising but provisional: H1 at 375 decision pairs, +24.1 Elo, interval approximately [+6.1,+42.2]. Its 3+0.03 result is inconclusive at 300 pairs (+1.2 Elo, approximately [-17.9,+20.2]). A8W is still training. Keep A6F as the frozen Codex test baseline until the campaign publishes a completed champion decision.

Frozen references (recorded hashes):

- RC1 engine: `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58`
- A6F net: `d366c1264c53414fea5f6a35f5c4d2343012c76eff694a501211727373e71c15`
- A5 net: `9d1bf0e58a224f9d66883c68adb0df523a7f3b4c6f2f39495f49e2d3488d5b67`

## Static comparison: Blackthink versus reference search code

Read the pinned Blackthink RC1 copy (`ce2c46a22b145a1c72c045e2d48e13d146b188cf`) and targeted search sections from the current public source snapshots of Fable 5.2, Sonnet 5.5, Opus 5.5, Stockfish, and Onyx 2.0. No third-party code or weights were copied.

### Quiet and capture move ordering

Blackthink's RC1 `score_moves` orders captures in the high capture band by victim/attacker value; negative-SEE captures remain ahead of killers and quiet history unless `BadCaptOrder` is enabled. The option already exists, so this is not a missing-feature implementation. The older H512 screen of `BadCaptOrder=2` had no net change in the 504 error count (three rescues and three new errors); do not call it a win or repeat it unchanged without a fresh A6F-specific comparison.

Fable and Sonnet both stage losing SEE captures after quiet moves. Onyx exposes a similar stage and an optional root-effort ordering experiment. The most useful distinct Onyx idea for Blackthink is not another bad-capture switch: it is ordering non-TT root candidates by measured subtree effort from the previous completed iteration, while retaining the TT/PV move first. Blackthink already records `root_move_nodes_` for NodeTM, but resets the counters each iteration and does not use prior-iteration effort to order the next root pass. This is a falsifiable, one-option experiment—not a confirmed improvement. If tested, store per-legal-root prior-iteration nodes, use it only as a secondary root ordering score behind the completed PV/TT move, and compare at an identical global node cap. Do not feed the experimental signal into pruning or LMR.

### LMR and history

Blackthink's RC1 has a single logarithmic LMR table for late quiet non-check moves; `LmrHist` is off by default. Fable/Sonnet use more contextual adjustments (PV/cut/improving/check/killer/history categories). That added complexity is a source difference, not evidence that a port helps.

The narrowest in-repository next test is the already available `LmrHist=1` with `HistGravity=1` pinned. Test it alone after the direct baseline comparison; the continuation-history learning path is invalid if HistGravity is left disabled. Measure fixed nodes first, then confirm only a positive candidate under time control. No LMR parameter rewrite is currently justified.

### RFP and other pruning

RC1 RFP already has non-PV/non-check/depth/mate/rule-50 guards. Futility excludes checking moves. Null move uses a material guard; SEE pruning and QSearch are separately switchable. No new unsound cutoff was proven by this source review. RFP and SEE margins should not be retuned by analogy alone. No RFP candidate is queued absent a fresh, trace-backed A6F failure mechanism.

### Time management

RC1 regular-clock base allocation uses `time / moves-to-go + 0.75 * increment`, soft limit defaults to half of the derived soft budget, and a separate hard limit remains in force. `NodeTM` and `TM07` are advertised but disabled by default; NodeTM uses current-iteration root-node share and best-move stability, while TM07 extends only the soft limit using score drops, best-move changes and aspiration fail-low. Both are guarded to regular game-clock searches. Fixed-`movetime` data cannot validate them.

Fable, Opus and Onyx also use root effort/stability or score-change signals for time allocation. Blackthink therefore already has a comparable mechanism; the question is calibration, not absence. The clean experiment is a regular-UCI-clock comparison with fixed opening pairs, 1 thread, same hash/network, Move Overhead=0, identical hard limits and explicit UCI confirmation of every option. Compare default versus the existing one-factor candidate; log clock left, elapsed time, nodes, completed depth, move changes and result. Keep time management out of fixed-node screens.

## Serialized test order after the scheduled handoff

The Gen-8 coordinator reserves up to 4,500 seconds, with this sequence:

1. Direct paired A6F-vs-A5 confirmation using the pinned RC1 executable and fresh balanced openings. This is the first gate; no search option changes.
2. If the owner/window confirms room after that test, run the predeclared one-factor time-management screen on regular UCI clocks. Do not launch it in parallel with the baseline.
3. Next, screen `BadCaptOrder=2` only if the new A6F baseline and matching quality row set are available; keep CaptHist off.
4. Screen `LmrHist=1` with `HistGravity=1` as a separate arm.
5. Only candidates with a clear short-screen signal advance to a fresh-opening time SPRT. SPSA remains later and must use one frozen network and verified UCI options.

The 515-position file has zero exact-FEN overlap with dev504 but the manifest says `training_overlap_verified=false`; it is a prospective diagnostic set, not a proven independent holdout.

## Evidence boundary

This update contains static source findings and a test sequence only. It reports no new engine result and makes no claim that any candidate improves strength. The next compute action remains blocked until the scheduler actually changes `cpu_window.owner` to `codex` after Gen-8 QC.
