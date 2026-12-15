# N6 / RC1 exact-H512 quiet-root study — 2026-12-15

## Provenance and methodology

- Original H512-25M file recovered from the project workspace; SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9 (exact original network).
- RC1 + opt-in RootTrace source a7c5d43b76b24f5876c13eeb35d102a68e84a63b; Linux g++ 14.2.0 C++20 -O3 -DNDEBUG -pthread, executable SHA256 bde2bc0e2bc4678910ea4202b276c0e1660aa740fe91c9581fd77ed32cc9cef2. No search policy changed during this study.
- Threads=1, Hash=128 MB, Move Overhead=0, OwnBook=false, other options default; fresh process per telemetry case/arm/budget, ucinewgame before each screen position. Arms 0 and 2 differ only in BadCaptOrder. Fixed nodes, no time control, no Elo claim. Local isolated compute, no Windows CPU/GPU work.
- 2,072 H512 searches: 150 dev traces (25 × 3 budgets × 2 arms), 220 FEN-only practical traces (55 × 2 × 2), 480 full-history practical traces (120 × 2 × 2), 1,008 504-position untraced screen searches and 214 full-history matched control traces (107 × 2 × baseline only). All completed.
- The 120 practical cases come from 1,508 unique scored SF11 500k confirmations of suspects selected from actual games; 107 quiet references (neither capture, promotion, nor check) vs 1,107/1,388 in other selected cases. Practical criterion unchanged: loss >=200 cp, reference > -300 cp, played < +300 cp, not forced. Mate scores mapped to +/-10000 for selection only. This is a selected, game-clustered population, not an independent holdout. Full history reconstructed from original game moves; every FEN and reference legality checked. The 25 dev trace cases were preselected prior failures; dev quiet means non-capture/non-promotion (includes quiet checks).
- Matched controls: 107 distinct non-practical, non-forced quiet-reference cases from the same selected suspect population, nearest-neighbour by piece count and bounded SF11 reference score with small arm/opponent penalties, deterministic ID tie-break, not the same game as target. Measured baseline only, not a population-wide inference. Reference agreement does not imply other moves are wrong.

## 504 suite (25k nodes): no acceptance

All **504/504** baseline moves exactly match the published official RC1 Windows run (SHA256 d6420047..., correct H512, same 504 suite). BadCaptOrder=2 changes 60/504. Direct official RC1 cache covers 462 candidates, with 18 known gross, 42 unknown; base 24/504, two known rescued, zero known new, four baseline gross among unknown. Thus the official candidate count can be 18–60/504, and even the optimistic lower bound fails <=8. Additional 11 candidates have secondary older-score matches with identical reference cp (two gross), not automatically interchangeable. No release, no SPRT strength claim.

Supplemental SF11 200k, Threads 1, Hash 32, binary SHA256 c3736d3eea3a860631db2b419b3ed97f3f9abae38b2318525e378548315abe1f: previously cached results for 502 matched pairs from same configuration; freshly scored both arms and unrestricted reference on remaining 2 (indices 132 and 300; exact cached reference reproduced). Gross rule ref >= -150 and loss >=150 cp. Full 504: 12 -> 11, 2 saved, 1 new. Supplemental only, not SF19. Prior 29 missing official pairs + new RC1 42 = 46 unique FEN/move pairs (25 overlap, of which 23 same reference value). Worklist preserves both contexts. The original SF19 binary/cache for these missing decisions remains unavailable (SHA256 45bc8e4969147db9c2eb533810637994619bff0eacc81ccfd9854394901bcbd0); do not substitute SF11. No GitHub Actions workflows/artifacts available to dispatch a Windows relay here.

## Exact reference recovery and search coverage

| Set | Budget | Base exact ref | BadCaptOrder=2 | Gained/lost |
|---|---:|---:|---:|---:|
| Dev 25 | 25k | 1 | 2 | 1/0 |
| Dev 25 | 100k | 9 | 8 | 2/3 |
| Dev 25 | 500k | 12 | 13 | 3/2 |
| FEN-only 55 | 100k | 25 | 27 | 4/2 |
| FEN-only 55 | 500k | 30 | 36 | 8/2 |
| Full history 120 | 100k | 47 | 55 | 12/4 |
| Full history 120 | 500k | 70 | 78 | 12/4 |

The 220 FEN-only vs full-history matched runs have zero different bestmoves and zero different total node counts. This does not disprove GHI elsewhere. On 21 quiet dev references at 25k median last completed visited rank 7 ->12, r>=2 6 ->10, under 1% node share 3 ->8. On 107 quiet practice references at 100k, median rank 6 ->4 and r>=2 47 ->37; reference exact recovery 40 ->48. At 500k median rank 1 ->1 and r>=2 29 ->22; exact recovery 62 ->69. The 120 practical cohort shows a positive reference-recovery signal, but not a proven gross-error or Elo effect. No use of exact-reference agreement as a release criterion.

## Matched-control finding: simple root starvation does not explain the whole failure class

| Budget | Practical quiet, under 1% | Control quiet, under 1% | Practical r>=2 | Control r>=2 | Practical median ref node share | Control median |
|---|---:|---:|---:|---:|---:|---:|
| 100k | 16/107 | 16/107 | 47/107 | 35/107 | 12.86% | 9.69% |
| 500k | 11/107 | 12/107 | 29/107 | 34/107 | 46.29% | 17.34% |

At 100k practical median rank=6 vs 5 control; at 500k 1 vs 3. Undercoverage exists in individual traced failures but is not enriched by this simple <1% measure in the matched set. Do not blanket allocate minimum nodes or infer a single root-order defect. At 100k the r>=2 association is worth isolating, but not causal (search dynamics, multiple acceptable moves, selected game clusters).

## Static NNUE delta diagnostic (no code change)

107 practical quiet-reference positions + 107 matched controls; 6,586 legal quiet moves evaluated. For each FEN, raw UCI eval is from side to move; delta = -eval(after) - eval(before). Rankings use all legal quiet alternatives, with tie-aware within-position AUC (probability reference delta beats another quiet, ties count 0.5). No search result used as an evaluation input. This measures raw evaluator, not corrected search score.
- Practical: median rank 10, mean within-position AUC .614, 26/107 guaranteed top-five. Among 89 distinct historical played quiet moves, reference delta higher in 32 and lower in 57; median reference delta minus played = -22 cp.
- Controls: median rank 8.5, mean within-position AUC .663, 42/107 guaranteed top-five.
- Reject a naive unconditional positive static-eval-delta move-order bonus as a next patch. Reference ordering signal across all quiets is weak and, on this practical-error subset, favors the historical error over the reference in 57/89. This is not a proof about all other safe uses of NNUE ordering.

## Decision

Keep BadCaptOrder=2 experimental, no merge; modest positive large-budget practical-reference signal, weak official screen and supplemental gross counts. Next isolate first reduced-search score vs alpha, full-depth confirmation and per-attempt bound, stratified by matched controls, and run any candidate on independent positions and original judge. Do not rerun generic NoLMR / global scaling / static eval bonus without a new hypothesis. Official worklist must be run with original SF19 settings on the authorized Windows side, reusing original reference context. No new rating or release claim.

## Artifacts

Summary JSON and row-level CSVs report final decisions, node share, last completed **visited** rank/reduction, and aborted-child details; last visited successful aspiration attempt may precede the final iteration. Both incomplete and complete child nodes are counted. Manifests include the full UCI position command for history-preserving replay. Static-delta JSONL contains the per-move raw deltas. Replay with original RootTrace tool and matching UCI options, not timed searches.
