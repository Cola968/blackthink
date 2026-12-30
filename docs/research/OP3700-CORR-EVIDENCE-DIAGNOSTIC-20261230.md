# G3-E04 CorrEvidence — measured diagnostic, no Elo claim (30 Dec)

## Scope and evidence
Frozen independent own full-history source with eight material classes, 16 starts each, 128 disjoint source game IDs and feature-orbits, known historical exclusions including UHO, previous adaptive pilots and supplied endgame/calibration exclusions. Full historical holdout completeness still unverified. All records and evaluated PV trajectories are EVAL_ONLY, no training or teacher adoption. Original fixed G3-E04 network SHA73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1, baseline executable2a63e3cdfc93e14c37e68a21bd3328d102b616c0f74df2a50b4e175c8ca1f7aa, actual isolated experimental executable e080f87241369cd3a1113b0ecfa0284432a33d61c7eebcc2e0dde1719bfb8064.
- OFF parity: all 48 queries (8 synthetic legal positions × two budgets × baseline/patch OFF diag OFF/patch OFF diag ON), 600,000 actual nodes, 1.411 s; exact root score, nodes, completed/played move, completed PV and depth matched. No isolated timed performance claim.
- Diagnostic: 128 starts ×20k/100k × OFF/ON each with diagnostic counters = 512 complete queries, 30,720,000 actual search nodes, 35.414 seconds. Every query uses same exact node budget in both arms. No game-strength test.
- Independent read-only aggregate checked original query and exclusion file hashes and exact node totals, each counter application rule OFF/ON, complete 128-source manifest, pair by source/budget. Receipts:
  - parity SHA 14b1d929c92204de7c076ed991949e5c107c334ac6c22f81aab65a069fbc749a
  - diagnostic receipt SHA 5841b147d373276a4b3e412a09eef096fb5a2616f3d1a908f136b6740cc7b117
  - raw query ledger SHA c832e84b9875d69cbf677ba83b5129482bae92ad0e30efd8842050758b20b77d
  - frozen manifest SHA 7b63fb1536f4db0a3693be7e8cb84f7d8c74ee600dd91d2cd1c48b0788ca5cbc, source GID list SHA 4f291624f767dcfc7847e0e3c1747347d8138a4253fb2d5215ea472ce5128ce4
  - diag PV/start exclusion SHA 5303eb287dbb06815271a34aa211daa76d374e1ae4d5fdf1e46498efcf96b09a, parity exclusion SHA 9097e48b3085eba909e4020d48fc8a7021db2f1b4b577427be7417075ec9287c
  - 5,184 diagnostic and 133 parity distinct exact symmetric feature keys; no intersection (5,317 union), all 128 frozen keys contained in diag exclusions. Exclude these and all 128 selected source GIDs before future use. No protected raw positions or labels in this report.

## Measured correction provenance (OFF counterfactual)
Original correction logic: 1,464,647 eligible + applied updates. Counterfactual newly rejected 33,776 (2.306%). Mean absolute residual across all old eligible 69.23 cp, across would-be-suppressed 53.92 cp. Bootstrap clusters by 128 independent source starts (each with 20k/100k; 5k resamples) gives descriptive 95% interval 1.83–2.82% and 48.49–59.53 cp for suppression fraction/absolute residual. This is a stratified diagnostic, not representative of a normal game; node updates are not IID.

| Reason of strict best score | Eligible OFF | Would suppress |
|---|---:|---:|
| Actual nonchecking quiet | 1,196,172 | 0 |
| Actual checking quiet | 234,699 | 0 |
| Actual tactical | 33,776 | 33,776 |
| Synthetic futility or unset provenance | 0 | 0 |

**The observed source-level risk is confirmed specifically for tactical fail-low, not for synthetic futility estimates.** Every rejected residual was negative, as the upper-bound directional condition requires. This is not evidence that the tactical residual itself is wrong; it may carry useful information. No synthetic affected updates observed in this cohort, do not claim otherwise.

| Node phase | All eligible | Suppressed | Fraction | Suppressed mean abs CP |
|---|---:|---:|---:|---:|
| Middle | 328,452 | 19,262 | 5.86% | 60.59 |
| End | 1,136,195 | 14,514 | 1.28% | 45.08 |
| Opening | 0 | 0 | n/a | n/a |

This material-heavy sample intentionally targets endings yet the observed effect is relatively more frequent in middle positions. No opening observations. By bound: all 33,776 suppressed were upper/fail-low (6.92% of 488,061); lower/beta cutoffs 895,656 and exact 80,930 all retained. At depth<=3, 26,074/1,095,164 (2.38%, mean abs50.77); depth4–7, 6,038/277,148 (2.18%, 57.25); depth>=8, 1,664/92,335 (1.80%, 91.33). Clock buckets <40: 33,585/1,382,816; 40–79:131/56,513; >=80:60/25,318. No claim clock-related improvement from this change.

ON actual (different search tree): 1,458,534 eligible, 1,424,280 applied, 34,254 suppressed (2.35%). All counter gate checks pass. Counts across ON/OFF are not the same nodes after interventions and cannot be interpreted as matched error corrections.

## Root output comparison (not accuracy or gameplay)
| Budget | Played move changes | Completed move changes | Completed depth changes | PV changes | Raw score changes | Aligned finite mean abs cp difference |
|---|---:|---:|---:|---:|---:|---:|
| 20k | 29/128 | 27 | 40 | 92 | 88 | 15.37 (124) |
| 100k | 38/128 | 36 | 76 | 112 | 101 | 22.10 (112) |
| Total | 67/256 | 63 | 116 | 204 | 189 | 18.56 (236) |

Both score+played move aligned 251/256; 236 were both finite under mate bound 31744. Finite score deltas median absolute6cp, mean signed ON−OFF −0.86cp. Zero opposite signs where abs(OFF)≥100cp. Three mate-code transitions on aligned pair: negative mate→finite1, finite→positive mate1, positive mate→finite1; no opposite mate sign. No adjudication, oracle or Elo comparator here; cannot infer which score/move is better. Balanced middle class mean absolute41.1cp (30 aligned finite), imbalanced middle24.84 (31), rook+pawn vs rook7.67 (30), pawn6.91 (32). This supports investigating broad search effects, not only endgame.

The previously declared screening test (nontrivial suppression >1% and residual ≥5cp) is satisfied. Root outputs materially differ at same nodes, so worthwhile later controlled 200 opening pairs /400 fixed-node games (20k, no adjudication, independent protected openings; stop if upper CI<+3; no adoption absent predeclared positive lower CI, then longer paired timed test and uninstrumented NPS). Do not use this sample for games, checkpoint selection or training. Conditional game test budget as in technology audit, not yet spent. Latest user priority is label/NNUE causes: **do not start new searches or matches now**; preserve this optional default-off patch and return to it after higher-priority data issues. Full holdout gate remains blocked. No claimed Elo gain, no trainer/network changes, no promotion, no main, no local resources and €0.

Reproducible summary aggregate: [OP3700-CORR-EVIDENCE-AGGREGATE-20261230.json](OP3700-CORR-EVIDENCE-AGGREGATE-20261230.json).
