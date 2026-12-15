# N6: exact H256 vs H512 causal network swap — 2026-12-15

Both original weights are now user-supplied and byte-identical to the expected SHA-256:
- H256 C_R2-calibrated.bnn: `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5` (3,154,592 bytes).
- H512 h512-scratch-25m.bnn: `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9` (6,309,024 bytes).
- Same exact RC1+default-off RootTrace Linux binary from previous quiet-root study, source a7c5d43b76b24f5876c13eeb35d102a68e84a63b; binary `bde2bc0e2bc4678910ea4202b276c0e1660aa740fe91c9581fd77ed32cc9cef2`. One thread, Hash128, Move Overhead0, OwnBook=false, RootTrace0, BadCaptOrder0 (default), fixed nodes, ucinewgame before each position, both networks confirmed loaded by UCI. No production changes, no foreign training labels, no wall-clock or Elo comparison. The only experimental variable is EvalFile (including its architecture, weights and computational behavior).
- Input dev suite JSONL SHA256 `c915686d0bb8f42457ad8071ae2d602a046fd28fa36f4aa2af783c7c7f390006`, full-history practical/control manifest SHA256 `927188e1cb1171e58840b9976509d76eb56b03a99837ee20262f2eb7882ab99b`; prior merged official judge cache `a8b99a1e2c675edd4dfed168ffca658ed0acd82369699dca2bedd90d565ca723` (official direct move/FEN-specific labels, not a new SF19 judging run). No holdout claim; these are dev and selected/clustered historical cases.

## Forced paired root curves

227 full-history events; 16 controls already have identical moves and are excluded. 211 remaining events x two candidate moves x two nets = 844 fresh forced searches. Each `go depth 6 nodes 50000 searchmoves ...`. All 211 event pairs complete depths 1..6 on both nets. All 211 H512 score/node records exactly replay the prior forced-curve archive. Difference means reference score minus historical played score; positive means engine favors reference. Reference agreement is not a proof of absolute move quality, and forcing moves does not remove all inner-tree search effects.

107 quiet practical events:

| Depth | H256 positive | H512 positive | H256 median delta cp | H512 median delta cp | Median within-event H256−H512 delta cp |
|---:|---:|---:|---:|---:|---:|
|1|33|22|-33|-72|31|
|2|31|26|-30|-65|31|
|3|42|32|-23|-57|29|
|4|41|32|-21|-44|36|
|5|45|29|-11|-43|33|
|6|59|35|10|-35|37|

At depth 6 H256 alone favors reference in 32 events, H512 alone in 8. H256 has 59/107 positives against H512 35/107 (+24, +22.4 percentage points). H256 still fails to strictly favor reference in 48/107. 13 nonquiet practical events: 9 vs 3 positive at d6. 91 quiet controls with distinct moves: 33 vs 27 at d6, median delta -12 vs -25; thus a directional shift is not exclusively practical errors. No simple causal claim distinguishing weights, architecture, calibration, or their interaction with subtree selectivity.

## Free choice: original dev gate, 25k nodes

1008 fresh unrestricted fixed-node searches; all 504 decisions per net covered by the existing direct official cache. H256 and H512 are the same RC1 search binary. No new SF19 scores invented.

| Metric | H256 | H512 |
|---|---:|---:|
| Official gross | 18/504 | 24/504 |
| Official gross rate | 3.57% | 4.76% |
| Mean capped loss cp | 26.25 | 31.89 |
| Mean completed depth | 8.278 | 8.494 |

183 changed bestmoves. Switching H512->H256 rescues 15 gross cases and creates 9 new gross cases, while 9 are gross with both outputs. Oracle selection **limited to these two observed moves** cannot reach the <=8 gate even with perfect selection, since both fail on 9. H256 also independently fails the <=8 gate. Do not rubber-stamp a net rollback or claim a final fix.

Rescued indices: 13,138,148,149,180,211,295,302,312,318,348,361,396,416,420. New: 20,48,62,144,324,336,371,380,389. Both: 49,169,196,209,212,251,442,466,467. By category (H256/H512): draw defence 2/4, convert 4/7, king 4/4, strategy 1/1, quiet defence 7/7, tactics 0/1.

## Free choice: full-history practical/control, 100k nodes

454 fresh unrestricted searches (227 x two nets). Criterion here exact historical reference move, NOT gross loss or Elo. H256 vs H512:

| Cohort | H256 | H512 | H256 gained/lost vs H512 | Changed root decisions |
|---|---:|---:|---:|---:|
|Quiet practical (107)|54|40|23/9|51|
|Nonquiet practical (13)|7|7|2/2|7|
|Quiet controls (107)|39|36|15/12|57|

Total 61/120 vs 47/120 practical exact agreement. For quiet cases absolute improvement +14/107 (13.1 pp), not a gross-error count. Control reference recovery shifts by +3/107. Selected historical data, not independent holdout; no extrapolation to play strength. No different production search logic or training introduced; 2306 fresh searches total (844+1008+454).

## Decision and handoff

The direct intervention proves that the choice of network materially changes the observed errors under the same search settings, and H256 is better on these diagnostic metrics. The forced curves also refute root move ordering alone as an adequate explanation. They do not prove that the H512 weights alone are the sole defect: H256 and H512 differ in architecture and evaluations also drive pruning. H512's previous strength signal must be preserved in any release. Do not deploy or merge either network based solely on these selected data. Keep all existing experiments default-off.

Next isolate the 15 rescued/9 new/9 common official gross cases with deeper fixed-node curves and cross-net subtree cutoff replay on identical positions (not arbitrary global LMR/RFP changes). A two-net uncertainty signal is now a defensible hypothesis, not a validated strategy: isolate disagreement-aware selective verification and allow independently verified new moves; a root chooser limited to the two 25k outputs has a 9-gross floor. Require original official <=8/504, independent holdout, time-based tests and paired SPRT/strength preservation before release. If a rapid playable fallback is wanted, use the previously accepted release separately; do not label it repaired N6. No independent SF19 engine or Windows relay run was performed here.

Artifacts: forced-pairs.csv (all 211 score/node curves, cp or previous mate sentinel +/-10000), dev.csv (all 504 exact moves, scores, completed depths/nodes, cached official loss/gross), practical-controls.csv (all 227 full-history decisions and reference statuses). Files contain user project data only; the proprietary trained binary networks remain outside GitHub.
