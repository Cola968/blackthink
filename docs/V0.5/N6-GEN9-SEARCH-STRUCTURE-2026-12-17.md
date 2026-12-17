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
