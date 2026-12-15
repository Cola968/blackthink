# N6 H512 RC1 — controlled selectivity candidate screen (2026-12-15)

Scope: isolated experimental branch, no production defaults changed. Original H512-25M network SHA256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`. Base telemetry commit `00b9acb0f0bc12c28ed93a9aba8749254defb201`, G++ 14.2 C++20 O3 DNDEBUG pthread, candidate binary SHA256 `ea9c2067a63910eb70cd3239dc45c76d6bd77b94c8696da44e9db13a2cabf3bd`.

All 504 suite searches: nodes=25000, Threads=1, Hash=128, Move Overhead=0, OwnBook=false, RootTrace=0, fresh game before every FEN. All 504 baseline moves reproduced the original official Windows RC1 run. Scope: compare on an existing dev suite, not a held-out test. The complete original SF19 judge is unavailable; official direct cache scores retained only for confirmed position/move pairs with the RC1 reference context. Supplemental SF11 (binary SHA256 `c3736d3eea3a860631db2b419b3ed97f3f9abae38b2318525e378548315abe1f`, 200k nodes, Threads=1, Hash=32) with archived exact ref/forced-move scores on identical FENs, plus 46 newly forced moves. Gross definition on supplemental judge: reference >= -150 cp and loss >= 150 cp. Do not equate SF11 gross with official SF19 gross.

## Independent candidate screens

New default-neutral UCI options: QuietLMRRelief=1 reduces r by one only at internal nodes in the first eight ordered moves when r>=2 (the existing quiet-only LMR condition still determines eligibility); EvalScalePct=80 or 85 scales raw static eval at every main and qsearch evaluation site, preserves mate and draw scores, does not alter network weights. Default scale 100 and relief 0. RFPMargin already configurable. Test one factor first, then three combinations. No tuning to an individual FEN.

| Arm | Supplemental gross /504 | Saved/new vs base | Mean capped loss cp | Official known gross / unknown | Official gross interval |
|---|---:|---:|---:|---:|---:|
| base | 12 | 0/0 | 29.15 | 24/0 | 24 |
| rfp100 | 14 | 2/4 | 30.50 | 17/28 | 17–45 |
| rfp120 | 15 | 1/4 | 30.45 | 18/32 | 18–50 |
| lmr_early | 12 | 0/0 | 29.27 | 24/9 | 24–33 |
| scale80 | 14 | 1/3 | 30.30 | 17/36 | 17–53 |
| scale85 | 15 | 1/4 | 30.10 | 18/32 | 18–50 |
| rfp100_lmr | 15 | 2/5 | 30.93 | 17/32 | 17–49 |
| badcap2_rfp100 | 13 | 3/4 | 30.02 | 17/42 | 17–59 |
| badcap2_lmr | 11 | 2/1 | 28.32 | 18/46 | 18–64 |
| badcap2 (archived same baseline) | 11 | 2/1 | 28.21 | 18/42 | 18–60 |

4,536 fresh 25k node searches (nine arms) plus the archived 504-position BadCaptOrder=2 screen. All candidates fail the official <=8 gross target even with every unknown favorable. The official pending file contains 107 unique FEN/move pairs across the tested arms, not 107 known errors. No blanket RFP/scale change supported. BadCaptOrder=2 is the least complicated top supplemental candidate, not an accepted fix; same error count and lower mean capped loss than BadCaptOrder=2 + early internal LMR. Two saved/one new errors are too few to establish a reliable aggregate improvement.

## History-preserving 100k practical/control screen

120 historical practical cases and 107 matched controls; full UCI move histories, same node/hash/thread settings as above. Reference agreement counts, NOT all correct moves or gross errors. Reused archived exact baseline and ran 908 fresh searches. Replayed BadCaptOrder=2 on 120 practical histories: move and depth parity 120/120 (mate score represented as +/-10000 in compact output rather than internal mate value).

| Arm | Practical exact ref /120 | Matched control /107 |
|---|---:|---:|
| base | 47 | 36 |
| rfp100 | 52 | 35 |
| lmr_early | 50 | 36 |
| badcap2 | 55 | 43 |
| badcap2_lmr | 54 | 40 |

These are selected, clustered positions, not independent samples. RFP100 improves reference agreement on practical cases but not controls, and worsens supplemental gross count at 25k. The extra LMR adjustment does not improve the standalone BadCaptOrder=2 at this budget.

## 500k practical/control screen

Additional 334 fresh searches: full history, same fixed settings. BadCaptOrder=2 practical results reused from archived exact run; controls freshly measured. The combo was freshly evaluated on both cohorts.

| Arm | Practical exact ref /120 | Matched control /107 |
|---|---:|---:|
| base | 70 | 46 |
| badcap2 | 78 | 47 |
| badcap2_lmr | 72 | 54 |

The LMR combination loses six practical reference moves relative to BadCaptOrder=2 alone, while gaining seven control references. This is a tradeoff, not a population-wide verdict; given the primary practical error objective and no supplemental gross gain at 25k, do not advance it as a release candidate.

## Paired match smoke test

24 games (12 existing opening lines, each color swapped), base and BadCaptOrder=2 only, both using the identical experimental binary and frozen H512 network, 1 thread, 128 MiB hash, 25k fixed nodes per move, no time control and no adjudicated wins/draws apart from rule-based chess outcomes; max 360 plies, no capped games. All games finished normally. Candidate W/D/L = 5/14/5, score 50%, relative point estimate 0 Elo. Descriptive paired-opening bootstrap 95% score interval 37.5%–60.4% (approximately -89 to +73 Elo); 12 pairs are far too few for an equivalence or SPRT claim. This fixed-node comparison does not establish wall-clock Elo or preservation of the earlier H512-vs-H256 +52 result.

## Decision

5,778 fresh fixed-budget candidate searches across the 25k/100k/500k stages, plus 46 newly forced SF11 scores and 24 completed games. All proposed global-margin, scale, and simple LMR combinations fail the official <=8 gross target in the known-label lower bound; no release or production change. BadCaptOrder=2 is worth further independent evaluation, not acceptance. Reuse 107 unique official pending pairs if a valid original judge is available; prioritize only viable candidates. A separate exact-alpha root verification arm is being investigated using the prior causal branch (not part of these results).

## Reproduction

The provided scripts accept arbitrary paths; exact H512 and SF11 binaries are not bundled. Compile the normal project with the three diagnostic option changes. Example:
```sh
python tools/n6_candidate_screen.py --engine <binary> --net <net> --manifest diagnostics/n6-selectivity/suite.jsonl --output candidate25.jsonl
python tools/n6_candidate_judge.py --judge <sf11_binary> --cache diagnostics/n6-selectivity/judge-cache.jsonl --screens candidate25.jsonl --new-scores fresh-judge.jsonl --summary screen-summary.json --worklist official-pending.jsonl
```
For combinations pass `--arms '{"rfp100_lmr":{"RFPMargin":100,"QuietLMRRelief":1},"badcap2_lmr":{"BadCaptOrder":2,"QuietLMRRelief":1},"badcap2_rfp100":{"BadCaptOrder":2,"RFPMargin":100}}'`.
Practical high-budget manifests contain exact historical positions. The archived practical JSONL contains previously measured baseline/BadCaptOrder=2 decisions; fresh outputs may be compared with the summary script. See the summary JSONs and CSVs. The side-swapped match uses existing 12 opening lines from Blackthink's own test harness and Python chess for rule adjudication.
