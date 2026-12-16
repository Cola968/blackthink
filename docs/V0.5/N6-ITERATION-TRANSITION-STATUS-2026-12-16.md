# N6 iteration-transition work: status 2026-12-16

## Scope and source

- Diagnostic branch: `codex/n6-iteration-transition-trace-20261216`
- Branch base: RC1 source commit `ce2c46a22b145a1c72c045e2d48e13d146b188cf`
- Reference study: `a9dacee37c42ef70e69918b8a70fd59ea637a8aa`
- Abort replay source: `docs/V0.5/artifacts/n6-deep-research/abort-replay-summary.csv` at the pinned reference-study commit above.
- CPU: no explicit handoff was present in the latest Claude campaign status. No build, engine search, match, or training job was started.

## Work added

The branch contains:

- `tools/n6_iteration_transition.py`: offline extractor and raw UCI/RootTrace normalizer. It accepts a depth only when an explicit `RootTrace ... status complete` marker exists, preserves unknown moves as unknown, refuses mixed run contexts, and labels causality `not_established`.
- `tests/test_n6_iteration_transition.py`: five unit cases for transition detection, unknown classification, incomplete iterations, mixed run contexts, and raw UCI parsing.
- `docs/V0.5/N6-ITERATION-TRANSITION-DIAGNOSTICS.md`: input contract, run instructions, and trace limitations.

Commits on the diagnostic branch:
- `cc85ab414f5f729ccb0ecfc07989e3c670a6105f` extractor
- `49c9a97bfeb693cf14c8e4dfa6feb7e62e64a9d5` tests
- `ce214423c3968d27c3369f1db5525ee0eeaf6e9e` documentation

The five offline unit tests were run using the workspace Python 3.12 interpreter and all passed (`Ran 5 tests in 0.001s`, `OK`). The `py` launcher still has no registered interpreter. No engine build/search or causal intervention was run.

## Evidence available for the nine H512 cases

The compact 294-replay CSV confirms all baseline bestmoves and last-completed-iteration agreement for its sampled node limits; it does not contain every UCI iteration line, full root ordering/node allocation, per-move PVs, PVS windows, or TT/pruning provenance. Therefore it is enough to prioritize targeted capture, but not enough to claim a causal event or produce the complete transition manifest.

The entries below are **sampled complete-iteration checkpoints**, not a reconstructed full iteration history. Scores are the CSV's reported root scores; no inferred verdict is added.

| Case | Example earlier sampled checkpoint (the row's `earlier_completed_cache_good` flag is true) | 25k checkpoint | Status |
|---|---|---|---|
| 13 | d6, 3,375 completed nodes, +551 cp, `b7g7` | d7, 17,082 nodes, +361 cp, `f5g7` | Sampled good-to-gross change is visible. Exact preceding iteration log and inner cause absent. |
| 169 | d5, 5,443 nodes, +239 cp, `g4g5` | d8, 22,095 nodes, +258 cp, `b1d1` | Earlier good cache is recorded; 100k selected move is marked gross in the CSV. Need authoritative move verdicts and full iteration records. |
| 251 | d4, 1,330 nodes, -80 cp, `d8c8` | d7, 20,503 nodes, -177 cp, `e6b3` | Intermediate d6/`d8d1` appears at 10k. Need original verdict map to identify the first bad iteration. |
| 295 | d5, 8,646 nodes, +509 cp, `e3e1` | d6, 19,758 nodes, +464 cp, `g5g4` | 100k move `h6h5` is explicitly unclassified in the CSV. |
| 312 | d5, 4,640 nodes, -196 cp, `b2a1` | d6, 11,726 nodes, -185 cp, `d1e1` | 100k move `f3f4` is explicitly unclassified. |
| 318 | d3, 685 nodes, -132 cp, `d4c4` | d7, 14,483 nodes, -154 cp, `d4a4` | 100k `d4c4` is marked non-gross in the CSV; the intervening root iterations are missing. |
| 361 | d3, 1,626 nodes, -159 cp, `c3d4` | d8, 21,503 nodes, -107 cp, `c7e7` | 100k `c3d4` is marked non-gross. Joint qSEE witness is prior evidence, not proof of this transition's cause. |
| 416 | d4, 4,660 nodes, -89 cp, `f6e6` | d6, 23,290 nodes, -99 cp, `f6f7` | 100k `c6d5` is marked non-gross; per-iteration root details absent. |
| 467 | d5, 7,538 nodes, +10 cp, `c6a5` | d6, 11,208 nodes, 0 cp, `c6a5` | The sampled 25k checkpoint does **not** show a move change. d7 `d8c8` appears only at 33,305 completed nodes; the move is unclassified. This needs reconciliation against the original nine-transition claim before treating it as a 25k transition. |

## Causal status

No new engine defect or successful correction is established here. The data show iteration-level move changes for several cases, but do not expose the earliest relevant inner-node decision. In particular, a lower root score, high LMR, or TT event alone would not prove causation.

The next required capture is a one-thread, frozen-binary run per fully adjudicated case that records *every completed iteration* and, for the transition pair, root move order, per-move nodes, full PV, bounds, reduced/effective depth, all PVS re-searches, TT provenance, and pruning events along both candidate paths. Any intervention must replay the same prefix/history and remain within the original total node budget. Root-move substitution alone is diagnostic and cannot count as a free-search repair.
