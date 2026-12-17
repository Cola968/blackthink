# N6 root-effort move-order experiment (unvalidated)

**Timestamp:** 2026-12-17 15:53 Europe/Berlin  
**Branch:** `codex/n6-root-effort-order-gen8`  
**Base:** RC1 `ce2c46a22b145a1c72c045e2d48e13d146b188cf`  
**Current candidate code commits:** `7da882b3b6fd125e23fe8ea2191fc7dee806f24b` (`search.cpp`), `1e0dc01037415a26f3f59566122db9dd2028b661` (`search.hpp`); UCI option commit `559fcd8d2df447d6b7f82810c5b8743091e78061`  
**Status:** implementation prepared, not built or tested. It is not a confirmed improvement and must not be used as a release candidate.

## Hypothesis

Blackthink preserves the previous completed root PV as first move, but orders the remaining root moves with the ordinary move score. It collects `root_move_nodes_` for NodeTM, then clears this array at every iteration. Onyx zeroes root effort once per search, accumulates nodes spent below each root move across root visits (including earlier iterations and aspiration retries), then uses that accumulated effort to reorder non-hash root candidates. This may surface root candidates with difficult refutations sooner. It may also waste nodes or amplify an early bad ordering; measurement is required.

## Implementation boundary

The branch adds an opt-in UCI option `RootEffortOrder` (default 0; values 1 and 2 are separate candidate modes):

- The first search iteration retains the baseline ordering.
- On later iterations, the previously completed PV/TT move stays first.
- Other legal root moves are sorted by subtree node count from the immediately preceding completed iteration, scaled and capped to fit the score band. This intentionally differs from Onyx's cumulative-across-search signal and avoids letting earlier shallow iterations dominate the first screen.
- It changes only ordering. It does not enter static evaluation, pruning, LMR, or time allocation.
- Previous-iteration counters are copied only when the option is on; default-off behavior retains the existing counter reset/use path.
- A fresh `go` clears the prior-iteration buffer when enabled.

Changed files: `src/search.cpp`, `src/search.hpp`, `src/uci.cpp`. No reference-engine code was copied.

## Required validation after exclusive CPU handoff

1. Build the branch with the same compiler/flags as the pinned RC1 executable.
2. UCI option handshake: verify the option is advertised with default 0/range 0–2; set 0, 1, and 2 explicitly and confirm ready.
3. Default-off parity: fixed one-thread/128-MB/no-overhead bench and a small fixed-node replay against the pinned source/binary. Expected node signature is the recorded RC1 bench-5 value 34018; investigate any deviation before testing the candidate.
4. Option smoke for modes 1 and 2: legal bestmove, completed PV, fixed node cap, no crash, repeated fresh `ucinewgame`/position/go for counter reset; include a position with all four promotions to verify separate counters and ensure the promotion moves do not collide.
5. On A6F with identical network and search options, score the 504 development positions at 25k nodes for mode 1 and mode 2 separately. Also test a promotion FEN with underpromotions to prove the four move keys remain distinct. Report baseline errors, rescued rows, new rows, unjudged rows, depth and NPS. Do not select by this suite alone.
6. If the screen has a clear signal, run the predeclared matched time-control comparison on fresh paired openings; only a positive short screen may advance to an independent SPRT.

Do not evaluate root-effort ordering on the 515 set while candidate selection is in progress; the manifest does not prove training independence.

## Other one-factor candidates

- `BadCaptOrder=2` already exists. The older H512 screen was neutral in net 504-error count (3 rescued / 3 new); do not claim a win. Re-screen on A6F only after the direct baseline test and only with `CaptHist=0`.
- `LmrHist=1` is a distinct follow-up, with `HistGravity=1` pinned. Do not bundle with RootEffortOrder or BadCaptOrder.
- RFP currently has non-PV, check, depth, mate and rule-50 guards. No new trace-backed A6F cutoff is established in this review; no margin change is queued.
- NodeTM/TM07 already exist. Test regular `go wtime/btime` only; fixed movetime bypasses their dynamic behavior. Move Overhead must be 0 in the comparison. Prior TM07 result remains negative on the older test base and is not being repeated unchanged.

## Resource gate

At 15:35 CET, Claude's heartbeat still reported `train-h512-a8w` running (child PID 81592) and `cpu_window.owner=claude`. No Codex build, engine search, match or SPSA has run. The Gen-8 window's sequence remains: (1) A6F-vs-A5 confirmation; (2) regular-clock time-management candidate; (3) BadCaptOrder; (4) LmrHist with HistGravity=1; (5) RootEffortOrder modes 1/2 only if earlier gates complete and the scheduler leaves time. Claude's current heartbeat at 15:52 reports `train-h512-a8f` running (child PID 5892), `cpu_window.owner=claude`; no Codex engine/build/match has run.

## Gen-8 completion and attempted handoff — 2026-12-17 16:40 Europe/Berlin

A8F completed Gen 8 and was fully promoted on 2026-12-17 16:29:08. Local state reports A8F SHA-256 `5816a0123d8b59fc594de201cd51d911c6790a8ae1fb0a8e1102db563e9c9a47`; compared with A8, the fixed-node SPRT accepted H1 at 100 decision pairs (+74.1 Elo, interval [+40.4,+109.1], 0 forfeits) and the 3+0.03 SPRT accepted H1 at 110 decision pairs (+44.5 Elo, interval [+17.8,+71.6], 0 forfeits). These are Claude's campaign results, not an independent Codex confirmation.

The reserved Codex window has **not** become an exclusive lease. At 16:37:22:

- `CODEX_WINDOW` said owner=codex, granted 16:29:11, max 4500 seconds.
- `cpu_window.json` still said owner=claude, task `external-stash-33`, child PID 80808.
- Claude heartbeat and `state.json` still reported the A8F-vs-Stash33 task as running and `paused=false`.
- `PAUSE` was absent; the scheduler log recorded removal of PAUSE at 16:29:42.
- The match log contained its setup/options header and the runner process PID 80808 existed.

This is a conflicting reservation, not a confirmed handoff. Codex started no engine, build, match, or benchmark and did not stop or change Claude's process or control files. Only Codex's own local status record was updated with request `COORD-CODEX-20261217-HANDOFF-CONFLICT-003`. The external Stash33 run remains Claude's CPU job until the scheduler returns a consistent exclusive lease.

### Resume gate and order

Do not infer ownership from `CODEX_WINDOW` alone. Resume only once all are true: `cpu_window.owner=codex`, matching bounded task/lease, orchestrator `paused=true`, `state.child` absent, and no active Claude match/training child. The shared coordination file remains unchanged.

After a valid handoff: (1) run the scheduled fresh-opening A6F-vs-A5 confirmation; (2) if time remains, one-factor time-management screen; (3) BadCaptOrder=2; (4) LmrHist=1 with HistGravity=1; (5) RootEffortOrder mode 1 and strict-secondary mode 2. Each option is tested alone against the frozen baseline. The RootEffortOrder branch remains unbuilt and unvalidated.


At 2026-12-17 16:41:03, the existing A8F-vs-Stash-33 record had 26/50 pairs (52 games), pair-state pentanomial counts `[2,9,8,7,0]`, candidate score 44.23%, and zero forfeits. This is an interim external-calibration sample under Claude's active run, not a decision or Codex result; the confidence is not adequate for a strength conclusion. Claude still owns the CPU and the Codex window has not been granted consistently.


## CPU handoff recheck — 2026-12-17 16:44 Europe/Berlin

A fresh local read still does not grant Codex the requested 75-minute lease:

- `cpu_window.json`: owner `claude`, task `external-stash-33`, child PID 80808, updated 16:36:41.
- `state.json`: `paused=false`, child PID 80808, stage `external-stash-33`.
- `claude_status.json`: fresh heartbeat at 16:43:51, `running`, same task and PID; it has not acknowledged request `COORD-CODEX-20261217-HANDOFF-CONFLICT-003`.
- No `CODEX_WINDOW` or `PAUSE` file is present.
- Windows process enumeration confirms PID 80808 still exists as Python; the sandbox does not expose its command line. The runner state/logs associate it with Claude's external match.

Codex started no compute. The scheduler's compute-phase label is not an exclusive lease. Resume only after the external match exits and the bounded Codex lease, paused orchestrator, and absent child are all visible together.

### Static RootEffortOrder review

The opt-in mode 2 uses the existing move scores as the primary key and prior-iteration root nodes only when those scores tie. Thus quiet-history, capture-history, and other move-order signals are retained; effort cannot overtake a strictly higher primary score. Promotion keys use five slots (ordinary, knight, bishop, rook, queen), and `Move::promo_type()` maps the promotion flags contiguously, so distinct promotion choices do not collide. This is a source review only: no build or runtime parity claim is made. The release-gated test plan remains default-off parity, then promotion-key smoke, then separate mode-1/mode-2 screens after the scheduled A6F confirmation and other priorities.


## Additional static handoff finding — 2026-12-17 16:47 Europe/Berlin

Read-only review of the external `gen2-run/codex_window2.py` found a timeout hazard. It loops at most 360 times waiting for `state.paused && !state.child`, but after the loop it does not verify that this condition was ever reached before writing `CODEX_WINDOW` and setting `cpu_window.owner=codex`. If it times out while Claude's child is still active, the generated lease would be false. The current scheduler state has not reached that code path: at 16:43 it still showed the external child and `paused=false`, with no Codex lease file. Codex will require the child to be absent and `state.paused=true` even if a future status file claims owner=codex. This is documented as a coordination risk only; Codex did not edit or invoke Claude's runner/scheduler.


## Resource state and execution order — 2026-12-17 16:49 Europe/Berlin

The active owner changed from the Stash-33 job to `external-stash-30` (PID 185972) between checks. At the 16:47 snapshot, Claude's status was still `running`, `state.paused=false`, Codex lease absent, and no `PAUSE` file. No Codex computation has started. The order for the 75-minute slot follows the user's latest instruction: (1) independent A6F confirmation against A5 on fresh paired openings; (2) time-management screen; (3) BadCaptOrder; (4) LmrHist with HistGravity=1; (5) RootEffortOrder. If time expires, later candidates remain untested/inconclusive rather than being rushed or bundled.


## Time-management source note — 2026-12-17 16:52 Europe/Berlin

The branch's UCI tunables expose `NodeTM` (default 0) and `TM07` (default 0); the ordinary game-clock soft/hard allocation is separate from the `go movetime` path. `NodeTM` currently computes the best move's node fraction using `root_move_nodes_[from * 64 + to]`. That legacy table groups all promotion choices sharing a from/to pair. This has not been demonstrated to cause a practical time error, but it means promotion positions need an explicit diagnostic before generalizing NodeTM results. The new RootEffortOrder counters do not share that alias: they use a 5-slot promotion-aware index. No code change or NodeTM result is claimed here.


## Frozen asset check — 2026-12-17 16:51 Europe/Berlin

Read-only SHA-256 verification of the available local network files:

- A6F `gen2-run/h512-a6f.bnn`: `d366c1264c53414fea5f6a35f5c4d2343012c76eff694a501211727373e71c15` (6,309,024 bytes).
- A5 `gen2-run/h512-a5.bnn`: `9d1bf0e58a224f9d66883c68adb0df523a7f3b4c6f2f39495f49e2d3488d5b67` (6,309,024 bytes).
- Current promoted A8F `gen2-run/champions/h512-a8f.bnn`: `5816a0123d8b59fc594de201cd51d911c6790a8ae1fb0a8e1102db563e9c9a47` (6,309,024 bytes).

The engine binary's recorded hash remains `d6420047815a9b7a54bc026bdc9d01882ac4a93e81d307e4a395a82157570f58`; its executable path was not available in the Codex workspace for an independent re-hash. At 16:50:52 the lease still showed Claude / `external-stash-30` PID 185972; `state.paused=false`, child present, no `CODEX_WINDOW`, no `PAUSE`. No test was run.
