# N6 H512 search-trace diagnosis — 2026-12-14

## Scope and reproducibility

This is a diagnostic-only run against the prepared branch `codex/n6-h512-search-diagnostics`, head `3766e53e91d1f878ee994a7dec39b5e8b1d5135b`. The source snapshot used for the build was taken from that branch. No production binary, N5.1 reference, or network was modified.

- Compiler: LLVM-MinGW clang++ 23.1.7, target `x86_64-w64-windows-gnu`.
- Build: C++20, `-O2 -DNDEBUG -Wall -Wextra -pthread -static`.
- Diagnostic binary SHA-256: `39a118895d4806fd7c27ee4eb1480ae53bec72e34105d28b012ba4fcf3e27a96`.
- H512-25M network SHA-256: `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; the engine confirmed `EvalFile loaded: hidden 512`.
- Search: one thread, Hash 128 MB, default search parameters, fixed `go nodes 25000`. The engine returns at the last completed iteration; actual counts are therefore below the requested ceiling. The trace is opt-in, exact-root matched, selected-root-move filtered, and capped at 10,000 events. The independent Stockfish reference/forced-search results are Claude’s already-published data; no Stockfish analysis was repeated here.

## Instrumentation and behavior checks

With diagnostics disabled versus exact-root tracing enabled, all five positions produced identical bestmove, ponder, score, depth, seldepth, node count and PV:

| Suite index | bestmove | score | completed depth | nodes |
|---:|---|---:|---:|---:|
| 138 | f7f5 | +398 cp | 5 | 20,320 |
| 149 | e6f7 | +239 cp | 7 | 24,144 |
| 251 | e6b3 | −119 cp | 7 | 19,107 |
| 396 | c7e6 | −82 cp | 10 | 16,747 |
| 13 | f5g7 | +361 cp | 7 | 17,077 |

The output filter matched the requested root move in each reference and miss trace. Full unfiltered traces hit the 10,000-event ceiling, so I added root-event reservation and a selected-root-move filter; these diagnostics-only changes preserve a bounded trace while keeping root decisions. Selected subtree traces were complete for both arms at 138, the reference arm at 149/251/396 and the miss arm at 13. The other selected subtrees reached the cap; their capped portions are not used to make causal claims. Root move order, reduction, child depth and completed root results remain available.

Fractional-LMR switch check used `LmrFrac=1`, depth 8, and a selected root subtree:

- `DiagNoLMR=0`: 1,017 LMR trace records, 633 with positive reduction.
- `DiagNoLMR=1`: 774 records, **zero** with positive reduction.

This verifies the previously identified fractional-LMR diagnostic gap is closed in this branch. It does not imply the no-LMR search is stronger.

## Root-search evidence

The Stockfish reference moves below are from Claude’s existing MultiPV analysis; these runs did not regenerate labels or re-evaluate Stockfish.

| Index | Stockfish reference / H512 move | Observed root search | Interpretation |
|---:|---|---|---|
| 138 | b5d3 / f7f5 | b5d3 was examined, but by depth 5 was move index 25/35 with LMR reduction 2 (child depth 2); reduced fail-highs caused re-search. f7f5 was index 3/4 at depth 5 and the completed root result was +398 cp. | Strong move-order/LMR sensitivity signal; the reference was not omitted, and the logged re-searches mean this alone does not prove a faulty reduction. Claude’s existing RFP-off rescue makes this a pruning-sensitive case, not a confirmed RFP bug. |
| 149 | e6h3 / e6f7 | At depth 7, e6h3 was index 12, reduction 1, child depth 5, with no logged reduced fail-high re-search. e6f7 was index 11 and did trigger reduced fail-high re-search; completed result +239 cp. | Candidate received a confirming re-search while the reference did not. This is a concrete selective-search difference, but no code defect is established; the miss-arm trace hit the event cap. |
| 251 | d8c8 / e6b3 | d8c8 was move index 14 at depth 7 with reduction 2 (child depth 4). e6b3 was index 1/0 at depth 7 with no reduction. The completed root result chose e6b3 at −119 cp. | Clearest root-order/LMR suspicion in this set. The reference was still searched; there is no evidence of an illegal move, broken re-search condition, or other implementation fault. The miss-arm trace was capped. |
| 396 | c7a6 / c7e6 | c7e6 became index 0 from depth 2 onward and was searched without root LMR. c7a6 was later in order, but at depths 8–10 had reductions of 0 and was searched at full child depth. | Root pruning/LMR does not explain the final choice. This is more consistent with downstream selective search, horizon, or evaluation, still unresolved. The miss-arm trace was capped. |
| 13 | b7g7 / f5g7 | b7g7 was index 0/1 through depth 7 with no root LMR. At depth 7 it first returned +493 cp against aspiration [350, 488] (fail-high); after widening/re-search the completed result selected f5g7 at +361 cp. | Not a simple ordering or LMR omission. The root choice changed across aspiration passes; this is search instability evidence, not proof of an aspiration bug. The reference-arm trace was capped. |

RFP, Futility, SEE, TT, NMP, QSearch and alpha-beta event types appear in the selected subtrees. Their presence identifies the actual branches where those rules fired, but a rule firing in a subtree is not proof it caused the root miss. In particular, the RFP-103 test was already negative and was not repeated.

## Regression checks

Passed on this source snapshot:

- Perft suite: all positions passed, including start position depth 5, Kiwipete depth 4, en-passant/pin and promotion cases.
- Search suite: passed, including TT halfmove/bounds in main search and qsearch, mate distance, zugzwang, rule-50 resets, stop/time controls and legal PV.
- Futility/check regression: passed; the quiet-check mate is found with Futility enabled.
- UCI suite: passed, including handshake, legal bestmove, PV/score, searchmoves, stop, ponderhit 10/10 and time controls.

The first Search-test executable used the toolchain’s default PE stack and exited with `0xC00000FD` (stack overflow). Rebuilding the **test executable only** with an 8 MiB stack made the full Search suite pass; this is a test-runner stack setting, not an engine-source correction. The production-style diagnostic engine itself completed the UCI and search checks.

## Findings and next gate

No general search implementation bug is confirmed by these traces. The strongest leads are the late/reduced reference moves in 138 and 251, and the missing re-search for the reference move in 149. Position 396 points away from root pruning/LMR; position 13 points to a completed aspiration re-search changing the root result. Treat these as hypotheses pending isolated rule ablations and deeper selective-vs-less-selective comparison, not as confirmed causes.

No search rule was changed, so the 504 suite, untouched holdout and strength SPRT were not rerun. H512 still has the previously reported 25/504 and 24/504 miss counts (against the ≤8 goal); no acceptance or Elo claim is made from this diagnostic build. The confirmed H512-vs-N5.1 result remains +52.6 Elo, H1 at 426 games.

The diagnostic executable, test executables and JSON trace results are local under `_n6-acceptance/diag-src/build/`; the frozen net/binary remain unchanged. No release, Lichess deployment, training or datagen was started.
