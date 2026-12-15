# Exact-alpha reduced-root verification — additional exploratory arm

Motivation from prior exact-prefix causal experiments: all 12 practical crossings in the cap-1 trial came from first reduced scores exactly equal to alpha. Among 74 practical events, 32 had exact equality and 12/32 crossed with cap 1; among 66 controls, 20 had exact equality and 1/20 crossed. This is post hoc, clustered and conditional on selection of previously missed reference moves (some repeated FENs). No claim of independent predictive accuracy.

A prior historical challenger experiment used a broader near-alpha band (20 cp), up to two trials/pass, node cap 512 and one ply less reduction. This arm instead requires exact alpha, at most one trial per root aspiration attempt, depth >=6, r>=2, quiet noncheck with no extension, first trial <=1024 nodes, enough remaining fixed-node budget for 8x the first trial's cost (eligibility heuristic, not a hard bound), then retries at cap 1 rather than r-1. If this crosses alpha, ordinary full-depth confirmation and PV re-search remain mandatory. No change to internal reductions, RFP, global scale, or ordering. Default off.

Binary SHA256 `fe998bdf725b3d7b6ab1f592894e9cec236a85e32a9f3770abf056ea43be2693`; same exact H512, compiler, frozen options and harness as parent commit. Diagnostic-off move, depth, score and reported-node parity on all 504 FENs with parent experiment.

## 25k node screen

1,512 fresh searches (baseline, RootTieVerify=1, BadCaptOrder=2 + RootTieVerify=1) and one additional SF11 forced-root-move score. Supplemental 200k judge, same exact cache and configuration.

| Arm | Supplemental gross /504 | Official known gross / unknown | Notes |
|---|---:|---:|---|
| base | 12 | 24/0 | baseline |
| RootTieVerify | 12 | 24/2 | only 2 moves change from base |
| BadCaptOrder=2 | 11 | 18/42 | archived |
| BadCaptOrder=2 + RootTieVerify | 11 | 19/41 | one extra changed move count vs base, not an improvement |

The new precise trigger does not reduce gross errors at 25k. Official <=8 target fails even under best-case unknowns. No strength claim, no production change.

## 100k practical/control screen

454 fresh history-preserving searches on the same 120 practical and 107 matched controls. Exact reference agreement (not gross errors):

| Arm | Practical /120 | Control /107 |
|---|---:|---:|
| base | 47 | 36 |
| RootTieVerify | 51 | 35 |
| BadCaptOrder=2 | 55 | 43 |
| BadCaptOrder=2 + RootTieVerify | 56 | 44 |

The additional exact-alpha verification gains only one net practical and one net control reference on top of standalone BadCaptOrder=2. Standalone RootTieVerify gains four practical references without losing any, but loses one net control reference. This is a small exploratory signal, not a confirmed improvement; no extra 500k or SPRT claim. Retain the option default off for later research, don't merge. The parent branch had 5,778 fresh candidate searches and 46 new SF11 judgments; this additional experiment adds 1,966 fresh searches and one judgment, for 7,744 candidate searches total and 47 newly forced SF11 scores. 24 paired games on standalone BadCaptOrder=2 are in parent commit. Official judge remains unavailable. All configurations fail the <=8 gross target on known official scores alone.

## Reproduction
```sh
python tools/n6_candidate_screen.py --engine <binary> --net <net> --manifest diagnostics/n6-selectivity/suite.jsonl --output tie25.jsonl --arms '{"tie_baseline":{},"root_tie":{"RootTieVerify":1},"badcap2_tie":{"BadCaptOrder":2,"RootTieVerify":1}}'
python tools/n6_candidate_screen.py --engine <binary> --net <net> --manifest diagnostics/n6-selectivity/practical-controls.jsonl --output tie100.jsonl --budget 100000 --arms '{"root_tie":{"RootTieVerify":1},"badcap2_tie":{"BadCaptOrder":2,"RootTieVerify":1}}'
```
