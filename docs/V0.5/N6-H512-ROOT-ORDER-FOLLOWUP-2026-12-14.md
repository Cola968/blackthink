# N6 H512 root-order diagnostic follow-up

Updated: 2026-12-14 (Europe/Berlin)

## Scope and pinned setup

This is a diagnostic follow-up to the completed No-LMR and 504-budget work. It does not change the frozen engines, networks, quality threshold, or the +52.6 Elo H512-vs-N5.1 result.

- Engines/networks: frozen N5.1 + C_R2 and unchanged H512-25M.
- Exact four-case persistent-miss set: suite indices 169, 196, 304, 442.
- Threads=1, Hash=128 MB, Move Overhead=0, nominal limit=500,000 nodes.
- Root-order intervention: exact diagnostic-only promotion of the Stockfish reference root move to order index 0. No production heuristic was added.
- Raw results: `_n6-acceptance/diag-src/build/persistent-root-order-traces.json`.
- Instrumented snapshot/binary: `_n6-acceptance/diag-src`; binary SHA-256 `39a118895d4806fd7c27ee4eb1480ae53bec72e34105d28b012ba4fcf3e27a96`.

The four cases below were still gross misses for H512 at the 500k common Stockfish judge. CP scores are engine root scores; the Stockfish reference loss is recorded separately.

## Root-move ordering intervention

| Suite idx | Net | Stockfish reference | Normal result (move / cp / depth / nodes) | Reference-first result (move / cp / depth / nodes) | Outcome |
|---:|---|---|---|---|---|
| 169 | N5.1 | g2g3 | b1b4 / +196 / 12 / 496,557 | b1b4 / +174 / 11 / 370,112 | no rescue |
| 169 | H512 | g2g3 | b1b4 / +238 / 12 / 232,117 | b1b4 / +250 / 13 / 467,510 | no rescue |
| 196 | N5.1 | d3c3 | f3d2 / +29 / 12 / 299,711 | d3d2 / +9 / 11 / 166,098 | no rescue |
| 196 | H512 | d3c3 | e1e5 / +110 / 15 / 482,958 | d3c3 / +189 / 14 / 491,594 | diagnostic rescue |
| 304 | N5.1 | e6f4 | e6f4 / +82 / 13 / 421,846 | e6f4 / +82 / 13 / 477,322 | already finds reference |
| 304 | H512 | e6f4 | e7g6 / +152 / 12 / 429,010 | e7g6 / +158 / 11 / 329,831 | no rescue |
| 442 | N5.1 | d5f6 | c5c4 / −217 / 16 / 345,302 | c5c4 / −215 / 17 / 437,154 | no rescue |
| 442 | H512 | d5f6 | d5f4 / −213 / 16 / 481,752 | d5f4 / −187 / 15 / 274,767 | no rescue |

All reference-first traces recorded the promotion event and the reference move at root index 0 with no root LMR. The intervention changes search ordering and hence the tree; it is not evidence that a production continuation-history update will have the same effect. In idx 196, both runs remained under the nominal 500k cap, but completed different iterative-deepening depths and searched different node totals (482,958 vs 491,594); this is a fixed node-cap diagnostic, not an exactly equal-node comparison.

## Trace-control and cause assessment

- On all eight net/case combinations, the unpromoted trace control matched the no-promotion run in bestmove, score, depth, and nodes. Enabling the trace without the root promotion did not alter those observed results.
- The root-first intervention rescued only H512 idx 196; it did not rescue H512 idx 169, 304, or 442. It also did not make N5.1 find the reference move in idx 196.
- Search traces show normal TT returns, SEE/QSEE pruning, futility/RFP, null-move cutoffs, aspiration retries, and LMR/PVS re-searches. This intervention does not demonstrate an invalid TT bound, QSearch omission, or faulty aspiration implementation. Counts are search-composition evidence, not proof those rules caused the misses.
- Claude's completed No-LMR study found zero cases meeting its strict criterion for an LMR-caused error. The root-order result is consistent with selective-search/order sensitivity in one case, not a confirmed general code defect.
- No production fix or reference-move heuristic is justified by these data. Do not alter the ≤8/504 goal. The official H512 quality gates remain failed; the +52.6 Elo H1 result remains preserved.

## Continuation History decision

The idx 196 result alone does not establish that Continuation History would promote the relevant move or improve the remaining error set: the intervention explicitly overrides root order, whereas ContHist scores context-dependent quiet moves. The prior 400-pair ContHist result on N5.1+C_R2 was −2.6 Elo with 95% CI [−17.7,+12.5], LLR −1.28, INCONCLUSIVE. Given no trace showing a repeatable, history-context ordering failure across these H512 cases, a new H512 ContHist test is not currently supported. Reconsider only if a concrete trace identifies a quiet move repeatedly delayed by the specific continuation-history context.

## Next step / CPU handoff

The requested 504 comparison at 25k, 100k, and 500k is already reported in `N6-504-BUDGET-COMPARISON-2026-12-14.md`; do not repeat it. No holdout or SPRT was started because no viable candidate emerged. No training or data generation was started.

Codex's compiler, engine, trace, and test processes have exited. A process listing still contains unrelated Python processes with no established ownership; none was terminated. No Codex-identified CPU-intensive process remains. **CPU is released back to Claude.** No production source, frozen reference, main branch, release tag, or Lichess deployment was changed.
