# N6 completed-iteration transition extractor

This offline helper identifies the earliest transition from a move explicitly
adjudicated acceptable to one explicitly adjudicated gross across two completed
root iterations. It preserves unknown labels as unknown and marks every result
`causal_status=not_established`.

## Input contract

`iterations.jsonl` must contain one object per root iteration and preserve the
original output order. Required fields: `run_id`, `case_id`, `net`, `budget`,
`depth`, `nodes`, `bestmove`, and `completed: true`. Include `score`,
`score_bound`, and full `pv` when available. Do not mark an interrupted depth as
complete. Keep each network, binary, option set, TT context, and run in a unique
`run_id`; this tool refuses mixed case/network/budget rows within one run.

`verdicts.json` maps case IDs to `acceptable` and `gross` UCI move lists. Populate
it only from the original official judge. Omitted moves remain unclassified.

Optional `root-events.jsonl` rows are joined exactly by `run_id`, `depth`, and
`move`; useful fields include root order, nodes spent, LMR, PVS/confirmation
counts, bounds and TT metadata. The join does not establish that an event caused
the final choice. Full inner-node traces need an event/path identifier and must
be separately replayed with matching pre-root history and TT state.

## Run

```powershell
python tools/n6_iteration_transition.py `
  --iterations iterations.jsonl --verdicts verdicts.json `
  --root-events root-events.jsonl --output transitions.jsonl
python -m unittest work/n6-iteration-transition-diagnostics/test_n6_iteration_transition.py
```

The tool is analysis-only: it does not run an engine, modify search behavior, or
claim a causal repair. It cannot reconstruct missing per-iteration data from a
final bestmove or the compact 294-run summary CSV.

