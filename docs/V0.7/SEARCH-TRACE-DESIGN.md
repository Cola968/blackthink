# Search Trace Design

Status: design specified; deep inner-node implementation and runtime checks are NOT RUN / NOT YET IMPLEMENTED. Existing DiagRootTrace is root-move ordering/effort output only; it is not a trace of inner pruning decisions.

## Goals

Trace one requested root position/iteration and a bounded set of paths without affecting normal builds. Default production build should not compile trace hooks. Diagnostic output must be capped by record and byte count, and report dropped records.

## Build and selection

Use a dedicated compile-time switch, proposed BT_ENABLE_SEARCH_TRACE. In that build, add selectors for root Zobrist key (required; no wildcard by default), optional UCI move sequence or key path prefix, min/max ply and depth, iteration, maximum records (proposed 20,000) and bytes (proposed 4 MiB). The test harness owns output sink; do not stream large JSON in UCI info strings.

## JSONL v1 event schema

Each event should include schema/version, run id, iteration, node and parent ids, position key, canonical move path, ply, depth, node type, event type, move/rank, alpha/beta, raw and corrected eval, TT hit/depth/bound/score/move, individual history components, SEE, initial/final reduction, searched depth, extension/singular flags, decision/cutoff reason, returned score/bound and node delta. Not-applicable values are null, not zero. Node ids are per run; position key and path align separate runs.

Event types: node, move, prune, tt, research, return. Decision strings include searched, re-searched, cutoff, and pruned with a named rule.

## Causality protocol

For a reference move, produce baseline trace at target budget and one controlled intervention trace. Match root, iteration, path, key, ply/depth, window and TT state. First divergence is a candidate event; only intervention that makes the free root search choose an acceptable move under the original node/time budget can support a repair claim.

Report separate outcomes: local score changed; forced reference-move search changed; free root search changed. No reference move or suite ID is embedded in production code. Independent judge/annotation provides accepted moves.

## Python analysis output

Comparer should validate schema and bounds; align by canonical run/path/node signature; identify first divergent signature and ancestor chain; detect when reference move is generated, ordered, searched, preferred then displaced across budgets; summarize prune/LMR/TT/QSearch without causal labels; classify findings as correlation, suspected, intervention-supported or unknown; emit CSV and a compact Markdown report while preserving raw traces.

Synthetic tests: schema validation, path matching, budget progression, missing events, event caps, truncation/drop counts and non-causal language. Trace-off parity, bounded memory, diagnostic-build compilation and overhead are NOT RUN until a lease is granted.



## Tool implementation status — 2026-12-20

- Added tools/analyze_search_trace.py. It validates schema-v1 JSONL, caps each input at 100,000 records, 16 MiB and 64 KiB per JSONL record, checks core and TT field types, protects both inputs from output overwrite, and summarizes root ranks and prune counts.
- Alignment preserves baseline record order and repeated signatures (to retain re-search occurrences). Missing candidate records and changed aligned fields are structural/correlational differences only. Budget mismatch is surfaced as not controlled. The tool does not infer a root reference move's first appearance/preference, ancestor chains, drop counts, CSV, or Markdown reports yet.
- Added tests/test_search_trace_compare.py for alignment, duplicate and missing records, divergence, root ordering, input protection, schema/object validation, record cap and byte cap; registered CTest search_trace_compare. All are **NOT RUN**.
- The C++ inner-node emitter still does not exist; the tool consumes the schema specified above and must not be presented as a completed end-to-end diagnostic pipeline.


## Comparer guard added 2026-12-20

`tools/analyze_search_trace.py` now reports unambiguous root position keys for each input and marks `same_root_verified` only when both traces contain exactly one empty-path, ply-0 root event with the same key. The comparer continues to emit structural divergence data but explicitly warns that missing/multiple root identities or mismatched budgets/settings do not establish comparability. A small unit test covers single, missing, and ambiguous root identities.

Commits: comparer `b3cd90c3fb4c3e91aeec4836e55d6150676c78eb`; tests `f0ab30b8b2955c32096e4ef3fc4d59227eb12f01`. Status: implementation present; Python test **NOT RUN** because Python is unavailable in the current sandbox. This does not implement the C++ inner-node trace emitter; the design remains **NOT YET IMPLEMENTED** end to end.
