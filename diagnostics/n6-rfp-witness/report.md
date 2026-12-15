# N6 H512 RC1 — cutoff-level RFP witnesses (2026-12-15)

Scope: isolated diagnostics only; exact H512-25M SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9, base causal commit 6570b25743c9fb1fb0b99f7b0cc923f0adffa19d; G++ 14.2 C++20 O3 DNDEBUG pthread. Single-cutoff diagnostic binary SHA256 07220e1d338319ec17f41a62a7076029645f823440790df5fc1a79c93114b3fc; extended filter binary SHA256 aefc32b1aba7c2fe2afba02fe0ae8133ab79b174433920123f29bd9696e1438c. Default-off parity with exact original move, score, depth, nodes 12/12. The extended filter build also replays witness event 83 exactly.

## Design

16 selected targets from previous full-root-depth RFP mask trials: nine practical RFP-responsive (six 100k, three 500k, deduplicated by FEN and budget), two responsive controls, three unresponsive practical and two unresponsive control. Not a random population sample. Some FENs occur at two budgets. Fixed nodes, Threads 1, Hash 128, exact full historical UCI position, max(2M,4*original) total node budget for halted trials. Root prefix SHA256 and all context checked before one target child; full nominal root child depth, null-window, halt on return. The halt is NOT a game result. Baseline full-depth score and first-child node count match archived trials 16/16.

Logged all legal RFP returns in each full child (24,839 events). Examine sample of 24 per target (low ply, low slack and deterministic random remaining) and exhaustive 127 original RFP events in target 500-382:34 at 100k. Suppress one exact RFP return, leave all other search options unchanged, verify every preceding cutoff and entire root prefix, observe local returned bound and child root bound. A local false cutoff means completed search after suppressing the single return produces score < beta, although baseline RFP returned >= beta. It is not an exact material/evaluation score. First prototype reset diagnostic tracking too early inside descendant calls; discarded all its results, fixed scope, reran and verified all results reported below.

## Results

384/384 sample prefix verified, all completed; one local false cutoff and zero root crosses. Exhaustive target 127/127 verified, all completed; seven local false cutoffs, one root alpha cross. Exhaustive and sample overlap (24 events), so do not sum them as independent observations. One locally false cutoff may be irrelevant to the root outcome. Single-event suppression can also modify downstream search trajectory, so a local false bound requires the local return comparison, not just root score.

### Direct witness event 83 (target 500-382:34, root move g7g6, baseline b4c3)

At root fixed-node budget 100k, original reduced trial began at node 99845, spent **one node**, returned 163 <= alpha 243. Full-root-depth diagnostic child (without other changes, but extra diagnostic node budget) spent 514 nodes and returned 243. With RFP disabled in whole child, first score 245, 8164 nodes. At its 83rd actual RFP cutoff, node 100266, ply 5, depth 5, side-to-move White; alpha -244, beta -243, raw static +260, margin 80*5=400, returned -140, slack 103, improving true, prior reduction 0, no TT hit. Exact FEN: `r4k1r/1pqb1B2/p3p3/3n2B1/PbNn4/5N2/2Q2PPP/R4RK1 w - - 1 20`. Suppressing only this return gives local fail-low bound -256 at the same window and root first score 244 > alpha 243, child cost 2930. Replicated with filter build. This is a true causal witness for the counterfactual full-depth child, not proof the actual original 100k final move is rescued: it occurs after original 100k budget and before PV confirmation. The original root child also received only one node, so coverage is a separate failure factor.

Standalone FEN checks (history not reproduced) are additional evidence, not the causal replay: H512 1M nodes -705 cp, SF11 1M nodes -1200 cp. Enemy knight d4 attacks White queen c2 and knight f3, a concrete fork hazard. This symmetric cheap threat shape motivates a targeted guard, not a proven general diagnosis. Of seven false cutoffs in the exhaustive target only the root-crossing one has this narrow pawn/knight major+nonpawn fork pattern; rare elsewhere (72/17798 RFP events in responsive practical targets, 0/1484 unresponsive practical; controls 50/4180 responsive and 14/1377 unresponsive).

## Conditional group interventions

192/192 trials with identical root prefix, complete; all-off filter reproduces archived whole-child score and cost for all 16. Counts below are alpha crossings, not solved positions. Practical responsive denominator nine selected events (three other practical negative controls); controls denominator four including two RFP-responsive. Median cost ratio is across all 16 compared with normal full-depth child.

| Filter | Responsive practical crosses /9 | Unresponsive practical /3 | Control crosses /4 | Median cost ratio |
|---|---:|---:|---:|---:|
| Normal | 0 | 0 | 0 | 1.00 |
| Odd ply (opponent) | 9 | 0 | 2 | 2.60 |
| Even ply | 0 | 0 | 0 | 1.21 |
| Depth <=2 | 3 | 0 | 1 | 2.01 |
| Depth >=3 | 5 | 0 | 0 | 1.32 |
| Slack <=32 | 4 | 0 | 0 | 1.11 |
| Slack <=96 | 7 | 0 | 1 | 1.56 |
| Not improving | 2 | 0 | 0 | 1.28 |
| Improving | 8 | 0 | 2 | 2.72 |
| Prior reduction >0 | 5 | 0 | 0 | 1.59 |
| Prior reduction =0 | 2 | 0 | 0 | 1.65 |
| All | 9 | 0 | 2 | see summary |

Odd-ply result localizes optimistic opponent bounds in these selected branches. Do NOT disable only opponent RFP in a game-playing engine: that would bias the root search. Depth and slack filters are symmetric and retain the original accepted fail-soft score; simply changing RFPMargin changes both threshold and the returned score, an important distinction. No claim these diagnostic filters improve final decisions or Elo. Candidate screen uses symmetric depth cap, cutoff slack independent of return, and rare fork guard.

## Reproduction (exact network required)
```sh
python tools/n6_rfp_witness.py --engine <binary> --net <net> --targets diagnostics/n6-rfp-witness/targets.jsonl --output baseline.jsonl --mode trace
python tools/n6_rfp_witness.py --engine <binary> --net <net> --targets diagnostics/n6-rfp-witness/targets.jsonl --output sample.jsonl --mode skip --baseline baseline.jsonl --per-case 24
python tools/n6_rfp_witness.py --engine <binary> --net <net> --targets diagnostics/n6-rfp-witness/targets.jsonl --output exact.jsonl --mode skip --baseline baseline.jsonl --only-id 500-382:34 --only-budget 100000 --exhaustive-id 500-382:34
python tools/n6_rfp_witness.py --engine <binary> --net <net> --targets diagnostics/n6-rfp-witness/targets.jsonl --output event83.jsonl --mode skip --baseline baseline.jsonl --only-id 500-382:34 --only-budget 100000 --event 83
python tools/n6_rfp_filter.py --engine <binary> --net <net> --targets diagnostics/n6-rfp-witness/targets.jsonl --output filters.jsonl
```
Raw full traces (7.9MB) can be regenerated; embedded baseline digests and complete target context verify exact replay. CSVs preserve decision-level measurements and selected cutoff FENs. No production changes, no Elo or official judge claims. Original H256 and SF19 judge not found in accessible files or GitHub searches.
