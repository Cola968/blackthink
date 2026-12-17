# N6 root-effort move-order experiment (unvalidated)

**Timestamp:** 2026-12-17 15:38 Europe/Berlin  
**Branch:** `codex/n6-root-effort-order-gen8`  
**Base:** RC1 `ce2c46a22b145a1c72c045e2d48e13d146b188cf`  
**Current code commit:** `1ee4d5c6caa65560ec8b5979e940759c79851b6f`  
**Status:** implementation prepared, not built or tested. It is not a confirmed improvement and must not be used as a release candidate.

## Hypothesis

Blackthink preserves the previous completed root PV as first move, but orders the remaining root moves with the ordinary move score. It collects `root_move_nodes_` for NodeTM, then clears this array at every iteration. Onyx zeroes root effort once per search, accumulates nodes spent below each root move across root visits (including earlier iterations and aspiration retries), then uses that accumulated effort to reorder non-hash root candidates. This may surface root candidates with difficult refutations sooner. It may also waste nodes or amplify an early bad ordering; measurement is required.

## Implementation boundary

The branch adds an opt-in UCI option `RootEffortOrder` (default 0):

- The first search iteration retains the baseline ordering.
- On later iterations, the previously completed PV/TT move stays first.
- Other legal root moves are sorted by subtree node count from the immediately preceding completed iteration, scaled and capped to fit the score band. This intentionally differs from Onyx's cumulative-across-search signal and avoids letting earlier shallow iterations dominate the first screen.
- It changes only ordering. It does not enter static evaluation, pruning, LMR, or time allocation.
- Previous-iteration counters are copied only when the option is on; default-off behavior retains the existing counter reset/use path.
- A fresh `go` clears the prior-iteration buffer when enabled.

Changed files: `src/search.cpp`, `src/search.hpp`, `src/uci.cpp`. No reference-engine code was copied.

## Required validation after exclusive CPU handoff

1. Build the branch with the same compiler/flags as the pinned RC1 executable.
2. UCI option handshake: verify the option is advertised with default 0; set 0 and 1 explicitly and confirm ready.
3. Default-off parity: fixed one-thread/128-MB/no-overhead bench and a small fixed-node replay against the pinned source/binary. Expected node signature is the recorded RC1 bench-5 value 34018; investigate any deviation before testing the candidate.
4. Option-on smoke: legal bestmove, completed PV, fixed node cap, no crash, repeated fresh `ucinewgame`/position/go for array reset.
5. On A6F with identical network and search options, score the 504 development positions at 25k nodes. Report baseline errors, rescued rows, new rows, unjudged rows, depth and NPS. Do not select by this suite alone.
6. If the screen has a clear signal, run the predeclared matched time-control comparison on fresh paired openings; only a positive short screen may advance to an independent SPRT.

Do not evaluate root-effort ordering on the 515 set while candidate selection is in progress; the manifest does not prove training independence.

## Other one-factor candidates

- `BadCaptOrder=2` already exists. The older H512 screen was neutral in net 504-error count (3 rescued / 3 new); do not claim a win. Re-screen on A6F only after the direct baseline test and only with `CaptHist=0`.
- `LmrHist=1` is a distinct follow-up, with `HistGravity=1` pinned. Do not bundle with RootEffortOrder or BadCaptOrder.
- RFP currently has non-PV, check, depth, mate and rule-50 guards. No new trace-backed A6F cutoff is established in this review; no margin change is queued.
- NodeTM/TM07 already exist. Test regular `go wtime/btime` only; fixed movetime bypasses their dynamic behavior. Move Overhead must be 0 in the comparison. Prior TM07 result remains negative on the older test base and is not being repeated unchanged.

## Resource gate

At 15:35 CET, Claude's heartbeat still reported `train-h512-a8w` running (child PID 81592) and `cpu_window.owner=claude`. No Codex build, engine search, match or SPSA has run. The Gen-8 window's first scheduled job remains direct A6F-vs-A5 confirmation; root ordering is queued only if that test completes and the scheduler leaves time in the same exclusive window.
