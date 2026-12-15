# RFP returned-value isolation — 2026-12-15

Parent experiment: RFP fork/slack guard branch. The causal witness event 83 had cutoff beta -243 and returned -140; actual completed search after suppressing that cutoff failed low at -256. The guard experiment was rejected (net three additional supplemental 1M errors on changed historical decisions). A separate hypothesis: excessive fail-soft returned slack propagates optimistic bounds even when cutoff eligibility is unchanged. This test isolates the direct return-value formula; downstream trajectories may still change. Clipping a wrong lower bound to beta cannot make that bound logically valid, so this is not expected to repair the witnessed false cutoff itself.

Default-off `RFPReturnMode`: 0 original `static_eval - margin*depth`; 1 return beta after the same cutoff and legal-move test; 2 return `beta + (original_return - beta)/2`. No change to cutoff threshold, margins, eval, TT, ordering, LMR, or other search options. Do not mix with other new guards. Exact H512 SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9; binary SHA256 a456bca99af12736f6f529a9b0a167ac4496f2432277c2df8f8248aef7c726a0, G++14.2 C++20 O3 DNDEBUG pthread.

2520 fresh searches: five arms across identical 504 dev FENs at fixed 25k nodes, Threads 1, Hash 128, new game per FEN. New build default-off parity with original H512 baseline for move, depth, score, nodes 504/504. Five new SF11 200k exact forced-root scores (same judge/cache methodology as parent). Not an independent holdout; official SF19 judge unavailable. 

| Arm | Supplemental gross /504 | Saved/new vs H512 | Mean capped loss cp | Known official gross / unknown |
|---|---:|---:|---:|---:|
| H512 baseline | 12 | 0/0 | 29.15 | 24/0 |
| BadCaptOrder=2 | 11 | 2/1 | 28.21 | 18/42 |
| Return beta | 13 | 0/1 | 29.93 | 23/12 |
| Return half | 13 | 0/1 | 29.69 | 23/9 |
| BadCaptOrder=2 + return beta | 12 | 2/2 | 28.97 | 16/52 |
| BadCaptOrder=2 + return half | 12 | 2/2 | 28.78 | 17/47 |

Tables round loss; see JSON for exact mean. Standalone beta/half change 17/12 moves vs baseline, respectively; combo beta/half changes 19/12 moves vs standalone BadCaptOrder=2, respectively. All variants worse than respective unchanged supplemental baseline and still fail the <=8 official target even at lower bound. No higher-budget or Elo test warranted on present evidence. Reject; leave option off. 60 unique unjudged official position/move pairs across the compared arms; no official benefit claimed. CSV/JSON preserve decisions, scores, pending labels. Reproduction: parent manifest `diagnostics/n6-selectivity/suite.jsonl`, parent candidate runner, JSON arms `{"return_parity":{},"return_beta":{"RFPReturnMode":1},"return_half":{"RFPReturnMode":2},"badcap2_beta":{"BadCaptOrder":2,"RFPReturnMode":1},"badcap2_half":{"BadCaptOrder":2,"RFPReturnMode":2}}`. Combined previous RFP guard tests (4209) and this stage (2520) total 6729 fresh candidate searches, 24 games; separate exact-prefix causal work not counted here. No production changes.
