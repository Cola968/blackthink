# N6 H512 RC1 — controlled causal search experiments (2026-12-15)

Scope: diagnostics only, no release candidate, no Elo test. Frozen RC1 and exact H512-25M network SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`. Base telemetry commit `00b9acb0f0bc12c28ed93a9aba8749254defb201`. G++ 14.2 C++20 O3; subtree diagnostic executable SHA-256 `3062a5a6f9b9e1fe2e4836a1bfddaac05820c771b9d25b692151aef6884a8f49`. All searches: one thread, hash 128 MiB, fresh engine, full historical UCI position where available, BadCaptOrder=0.

## Design

Select from archived baseline traces only late quiet reference moves (natural root reduction >= 2), with completed first null-window search <= alpha, no confirmation, not selected in baseline. 145 root events: 46 practical at 100k, 28 practical at 500k, matched controls 33+33, dev 5 at 25k. Repeated positions and budgets are NOT independent. Verify all preceding aspiration boundaries, root events, move order, history, target alpha/beta, root node prefix, original reduction and exactly one intervention. The manifest includes SHA-256 fingerprints of complete archived prefixes, and precise target context; portable replay validates them. A halt trial stops directly after the target first child result before normal PV re-search. Its final bestmove is intentionally NOT interpreted. Returned null-window bounds are not exact CP evaluations.

Three root interventions (145 each): full-depth halt; cap reduction at 1 halt; full-depth intervention continued at original node budget. Halt trials allow up to max(2M,4*original) total nodes, not a 2M-node child. Further masks change only the target first full-depth child, restore old parameters immediately and halt. One-factor masks: 0 replay, 1 RFP, 2 NMP, 4 main futility, 8 main SEE, 16 main TT cut, 32 internal integer LMR, 64 qsearch SEE skip, 128 qsearch TT cut. Mask 33 combines RFP and internal LMR. All options off by default. Fractional LMR and correction history off in the frozen config. The main TT-cut intervention does not disable qsearch TT or TT move ordering.

## Results

Root full-depth halt: 12/74 practical cross alpha (6/46 at 100k, 6/28 at 500k), vs 6/66 control and 0/5 dev. Cap-1 halt: 12/74 practical (9 overlap with full-depth, 3 exclusive each), 4/66 controls and 0/5 dev. Median cost of full-depth first child vs old reduced child: 19.7x/19.9x at 100k/500k; cap-1 4.5x/9.3x. Same original budget: 5/74 final reference moves selected (3/46, 2/28); 6/74 first trials censored, 9/74 cross alpha. Controls 2/66 final reference selected. No general fixed-budget LMR change justified.

675 single-factor subtree trials on the 75 residual targets at <=100k after full-depth root search failed. All zero-mask child scores/costs identical to archived full-depth replays; all prefixes verified, all children completed.

| Mask | Practical 40 | Control 30 | Dev 5 |
|---|---:|---:|---:|
| 0 normal | 0 | 0 | 0 |
| 1 RFP off | 7 | 2 | 0 |
| 2 NMP off | 0 | 0 | 0 |
| 4 futility off | 0 | 0 | 0 |
| 8 main SEE off | 0 | 0 | 0 |
| 16 main TT cut off | 1 | 0 | 0 |
| 32 internal LMR off | 5 | 3 | 1 |
| 64 qsearch SEE off | 0 | 0 | 0 |
| 128 qsearch TT cut off | 0 | 0 | 0 |

Counts are alpha crosses, NOT solved positions. Practical rows are 40 events/35 unique FENs. RFP 7 events/6 unique FENs, internal LMR 5/5, union 10/9. Three practical events react to both RFP and internal LMR. Controls union 4 events/4 unique FENs out of 30 events/28 unique FENs. Median first-child nodes on 40 practical events: 978 normal full-depth; 2494 RFP off; 8678 internal LMR off. The effect identifies conditional search-bound sensitivity; it neither proves faulty static evaluation nor that a single internal cutoff is wrong. Compare against original absolute alpha, not exact score changes. Since controls also respond and cases are clustered, the counts are descriptive, not a population-wide statistical claim.

## Higher-budget replication

22 practical residual events at 500k (20 unique FENs), four masks, 88 trials. All prefixes verified. Zero-mask reproduces normal full depth 22/22. Counts: RFP off 4 crosses, 0 censored; internal LMR off 5 crosses, 3 censored; RFP+LMR off 5 crosses, 7 censored. Seven distinct event IDs cross in at least one mask; the combined mask produces no exclusive cross in these trials. RFP 4 events/3 unique FENs, LMR 5/4. Median completed first-child nodes: 6,952 normal, 17,939.5 RFP off, 185,219 internal LMR off, 238,534 combined. Censored rows are unknown, not failures (especially for combined masking). The 500k events are a budget replication, not an independent holdout of positions. The 1,198 intervention trials in total support RFP and LMR as priorities, not a population-wide single mechanism or a release candidate.

## Regression and interpretation

12/12 diagnostic-off replays identical to archived baseline root trace (all old event fields, all aspiration boundaries, final nodes, depth, score, bestmove and ponder). Three portable fingerprint checks also passed. Network identity verified. The official SF19 Judge remains unavailable; no official grobfehler reduction, no Elo change, no acceptance of BadCaptOrder=2. H256 calibration comparison pending.

Next experiment: keep all other mechanisms frozen; trace specific RFP cutoffs in the positive children, measure cutoff slack and static-eval vs searched bound, plus controlled RFP margin increases and selective LMR cap only when indicated. Check real final move under the original node budget with completely independent official scoring and matched controls, then STC SPRT. Do NOT disable RFP/LMR globally based on these results.

## Reproduction

From repo root, compile diagnostic build (normal build instructions). Use exact H512 network (not included in this branch). Then:
```sh
python tools/n6_causal_replay.py --engine <binary> --net <network> --targets diagnostics/n6-causal/targets.jsonl --output halt-replay.jsonl --mode halt
python tools/n6_causal_replay.py --engine <binary> --net <network> --targets diagnostics/n6-causal/targets.jsonl --output subtree-replay.jsonl --mode subtree --prior-halt halt-replay.jsonl
python tools/n6_causal_replay.py --engine <binary> --net <network> --targets diagnostics/n6-causal/targets.jsonl --output fixed-budget-replay.jsonl --mode same-budget
python tools/n6_causal_replay.py --engine <binary> --net <network> --targets diagnostics/n6-causal/targets.jsonl --output cap1-replay.jsonl --mode cap1
python tools/n6_causal_replay.py --engine <binary> --net <network> --targets diagnostics/n6-causal/targets.jsonl --output high-budget-replay.jsonl --mode subtree --prior-halt halt-replay.jsonl --min-budget 500000 --residual-budget 500000 --role practical --masks 0,1,32,33
```
The exact original archived trace comparison was done for every trial. Replays use canonical SHA-256 prefixes instead of including >100MB of original log files. Results from all trials are in trials.csv, grouping and censoring in summary.json, full halt records in halt.jsonl (input for the subtree experiment). 
