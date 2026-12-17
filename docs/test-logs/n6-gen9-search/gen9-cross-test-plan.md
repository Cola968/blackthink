# Gen9 search and teacher-budget cross-test plan

Status: PREPARATION ONLY; no engine launch, build, match, training, or benchmark was run for this plan.

## Before any CPU test
- Wait until 2026-12-18 09:00 Europe/Berlin and obtain an explicit Claude CPU release.
- Verify the lease shows no active Gen9 stage and child process absent; stale status or timeout is not a handoff.
- Freeze source head, Windows binary SHA-256, A8F SHA-256, and A9 SHA-256 when delivered.
- Record compiler/flags, hardware state, Threads=1, Hash=64 MB for paired strength tests, Ponder=false, Move Overhead=0, Syzygy off unless the experiment explicitly concerns Syzygy.
- Use one CPU-intensive campaign at a time. Never train while a time-SPRT is running.

## Stage 0 — exact-binary option and baseline gate
1. Run the new `search_queue.py` UCI declaration preflight against the exact Windows executable. It must see `uciok`, declare EvalFile/Threads/Hash/Ponder/Move Overhead and every requested feature, and accept values within bounds.
2. Run UCI smoke, deterministic bench, perft and the narrow diagnostic fixtures.
3. Compare defaults against the frozen accepted executable using identical net/options. A source change that only adds default-off options still needs this parity gate.
4. Save the raw UCI declaration, command/options, executable/net/opening hashes and complete logs.

The current candidate queue's search-option names were statically compared with the current branch tunable list; none was missing there. This does not prove that every historical executable exposed them. Check the exact binary for historical experiments before using their results.

## Stage 1 — diagnostic behavior (no strength claims)
- `DiagNoLMR=1`: verify ordinary integer LMR, fractional LMR, and `LmrGoodCaptures=1` each yield final reduction zero; verify `ThreatLMR`/GuardRootLMR cannot reintroduce a positive reduction.
- `DiagNoNMP=1`: verify no null search, NMP verification, or null-derived threat witness is reached.
- `DiagNoTTCut=1`: verify main and QSearch bounds do not cut. Record that TT move ordering, TT-driven singular qualification and ProbCut context remain enabled.
- `BadCaptOrder=2, CaptHist=1`: a unit/trace fixture must show CaptureHistory reorders entries only within the bad-capture band; it must not move one across the quiet stage; with BadCaptOrder=0 baseline score/order is unchanged.
- Start each arm with identical engine, net, history, TT and UCI settings; `ucinewgame` clears TT and learned histories. The new source-contract tests are not a substitute for these runtime checks.

## Stage 2 — candidate screens, separately
Use same binary and same A8F network first; the experiment differs only by one option. Fixed-node screens may prune obvious regressions but cannot accept clock-management changes.

Order:
1. Independent IIR time confirmation from `iir-a8f-10plus01-400pairs.json` (up to 400 pairs; stop at a preregistered SPRT boundary, otherwise 400 pairs = INCONCLUSIVE; 10+0.1, two colors per opening).
2. Improving-RFP only.
3. Improving-Futility only.
4. `LmrGoodCaptures` only; include tactically sharp, check, promotion, low-material and endgame fixtures.
5. corrected `BadCaptOrder=2 + CaptHist=1` as one explicitly coupled ordering treatment, alongside its required single-factor controls.
6. Combine only candidates passing individual screens, then compare the combined vector against the unchanged default package.
7. For every promising result, use fresh paired openings and a preregistered time-SPRT. INCONCLUSIVE remains inconclusive.

For each screen record W/D/L, paired score, LLR, estimate/interval, nodes, NPS, depth/seldepth, re-search rates, time forfeits, and any newly introduced quality errors. Do not select solely on the 504 positions.

## Stage 3 — teacher budget / NNUE crossover
Teacher budget is confounded with new data/model generation unless the arms are controlled. Use a game-level-disjoint sampled source set and generate paired labels at 2,500 and 10,000 nodes with identical teacher binary, net, options, positions, side-to-move and hash policy. Pin the source-game and FEN-list hashes; keep evaluation/test games excluded.

If Claude produces comparable student arms, compare:
- fixed search binary and identical search options, first at fixed nodes then fixed time;
- A8F × 2.5k labels and the new net × 10k labels descriptively;
- separate 2.5k-trained and 10k-trained student arms only if all training factors except label budget match.

Measure label deltas and score sign flips, distribution mean/variance/tails by material/phase, quiet/tactical/check categories, NNUE score calibration, cutoff trigger rates and outcomes for RFP/Futility/NMP/SEE, LMR bins/research rates, root stability, NPS and game outcomes. Keep search thresholds frozen for the primary label-budget contrast. If thresholds are recalibrated, make that a second factor on development positions and validate on fresh games.

## Stage 4 — external orientation
After the champion/net is frozen, verify exact version and SHA for Stash, Sonnet, Opus and Fable. Use 10+0.1, 1 thread, 64 MB Hash, same binary/net, paired openings with color swap, fixed machine conditions, complete PGNs and technical-forfeit accounting. Begin with a bounded orientation set, expand only where the interval is too broad. Report engine-relative results only; do not call them official CCRL ratings.

## Artifact outputs
Keep per-candidate directories with a preregistration manifest, UCI options file, binary/net/openings hashes, raw game logs/PGNs, summary and a decision file. Never overwrite source PGNs or prior SPRT logs.


## Addendum — controls clarified by independent static review (2026-12-17)

### Teacher-budget cross-test
- For every paired position, start from an equivalent cold search context: fresh engine per FEN, or `ucinewgame` plus verified hash/history reset before each arm. Counterbalance which budget runs first.
- Store the *actual* nodes, elapsed time, depth, seldepth, UCI score including bound type, PV, teacher executable SHA-256 and teacher-network SHA-256. A `go nodes N` request may stop at an iteration boundary and must not be reported as exactly N actual nodes.
- Freeze source-game split, selection seed, duplicate/fingerprint filtering and the complete dataset manifest. Keep train and validation disjoint at the source-game level, not just by FEN hashes. A8F/A9 comparisons remain descriptive if any teacher/data/training factor differs; only matched student arms with identical initialization/order/seed/optimizer/steps and sole label-budget change support causal attribution.

### IIR 10+0.1 independent confirmation
Before launch, freeze and log:
- H0/H1 Elo hypotheses, alpha and beta (and derived LLR boundaries);
- 400-pair maximum, opening-set hash, seed, color swap/pair policy;
- draw adjudication, forfeits, crashes, timeouts and retry rules;
- exact binary/net hashes and all UCI options, differing only in IIR=0 versus IIR=1.
Use real clock time, one thread, equal hardware conditions, Move Overhead=0. IIR changes search behavior, so equal node counts/signatures are not expected. Stop on a valid boundary; if 400 pairs finish without one, report **INCONCLUSIVE**, not a pass.

### Queue option guard
The queue now rejects option spelling that differs from the engine's exact UCI declaration. Correction-history dimensions are only tested cumulatively over `CorrHist=1`; standalone toggles are rejected as inactive configurations. All prepared candidates remain unrun until the authorized CPU window.
