# N6 independent external match of correctness RC – 2026-12-14/15

## Scope and reproducibility

Read-only retrieval of Claude RC commit `1b665bf05f8c52f27bd58d92c457ddda4d253460` versus original H512 `4e362dbc7bc46daf894ace680e2f42e33888a8b1`. The only changed engine sources in the comparison are position.cpp, search.cpp, see.cpp (local files matched GitHub text except terminal newline). Linux x86-64-v3 with identical compiler flags, unchanged H512 SHA256 38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9. Both arms Threads=1, Hash=64, Move Overhead=20, TM07=0, NodeTM=0, HistGravity/Futility/SEEPrune=1, ThreatOrdering/ThreatLMR=1; other tunables default. No SMP-cache patch in these matches. Not a Windows build, no official acceptance, no production changes and no workload on the owner's PC.

Independent quick regression (Claude's tests): 16 failing checks on base, zero failing on RC. Warmed-TT regression baseline false mate in 5 (b2c1), RC genuine mate in 3 (d5f3), passed. This is focused regression evidence, not complete correctness certification.

External engines locally compiled: Weiss 1.0, Weiss 1.3, Laser 1.3, Stash 27.0, Stockfish 11. Six new opening lines (ids 6–11 from earlier calibration; Laser first two only), each color and both arms; randomized arm order (seed 78431). Each game pinned to one logical CPU. 10+0.1s: 104 games, 103 scored; max 360 plies, one unscored RC game excluded rather than adjudicated as draw. 60+0: eight games, one opening each, paired colors both arms vs Weiss 1.0 and Stash 27.0. All games ended legally or with explicit terminal reason; no Blackthink timeout, crash or illegal move. One opponent time forfeit benefited RC. No arbitrary evaluation adjudication; python-chess claim_draw=True. Fixed 8 opening plies excluded from quality audit.

## Results

| 10+0.1 opponent | baseline W/D/L | RC W/D/L |
|---|---:|---:|
| Weiss 1.0 | 5/6/1 | 4/6/2 |
| Weiss 1.3 | 4/4/4 | 3/4/4 (+1 unscored) |
| Stash 27.0 | 3/6/3 | 7/3/2 (one opponent timeout) |
| Stockfish 11 | 0/2/10 | 1/1/10 |
| Laser 1.3 | 1/2/1 | 3/0/1 |
| Total | 13/20/19 (44.23%) | 18/14/19 (49.02%) |

Conditional external anchor fit using previously documented historical anchor points (Weiss 1.0 2896, Weiss 1.3 3138, Stash 27.0 3049, SF11 3564). Laser excluded for lack of compatible anchor. Only complete four-game (both versions and colors) blocks; 23 blocks, 46 scored games per arm. Baseline 3073.5; RC 3094.3; paired difference +20.8. Opening-cluster bootstrap conditional sample intervals (1500 resamples): baseline 2998–3147, RC 2958–3226, difference −138 to +150. Not CCRL ratings, not a superiority/non-inferiority proof, no further anchor uncertainty in intervals. Hardware/time control differs from external rating list.

Real bullet (60+0): baseline 2/2/0, RC 2/1/1. Neither arm lost on time. Sample too small for a bullet rating or guaranteed time stability. No 60+0 rating interval quoted; only one opening.

## Game move-quality audit

7,454 own moves from 111 scored games. Stockfish 11, 1 thread, 32 MB hash, fresh history/clear per search; 50k nodes unrestricted and actual move restricted (reuse if same move); 266 suspects ≥100 cp rechecked at 500k, 24 potentially practical cases with loss ≥150 and relevant value band rechecked at 2M. Last deeper valid estimate used. Zero recorded judge errors or duplicate observations per stage. Forced moves counted as zero loss. Mate converted only to ±10000 for classification. Gross = loss ≥200 cp. Practically relevant = gross, best > −300 cp and played < +300 cp; descriptive thresholds, not standardized blunder labels. Excludes unscored game. Judge scores are estimates and positions played differ between arms.

| Control/arm | own moves | gross | practical | practical-free games |
|---|---:|---:|---:|---:|
| 10+0.1 base | 3473 | 23 (0.662%) | 4 (0.115%) | 48/52 |
| 10+0.1 RC | 3377 | 40 (1.184%) | 8 (0.237%) | 45/51 |
| 60+0 base | 275 | 0 | 0 | 4/4 |
| 60+0 RC | 329 | 1 (0.304%) | 0 | 4/4 |
| Combined base | 3748 | 23 (0.614%) | 4 (0.107%) | 52/56 |
| Combined RC | 3706 | 41 (1.106%) | 8 (0.216%) | 49/55 |

Gross loss rate increased in this sample despite modestly better match score. In complete four-game 10+0.1 blocks including Laser: base 21/3325 gross, 4 practical; RC 40/3315 gross, 8 practical. Paired difference +0.575 percentage points gross, +0.121 pp practical. Opening-cluster conditional bootstrap (10k, 6 opening clusters) intervals gross +0.282 to +0.839 pp, practical −0.064 to +0.338 pp. Small number of opening clusters; different games induce different position distributions. Not proof that the patch caused a general increase, and **not evidence of improved practical move quality**. Three of the RC's eight practical losses occur in one game against Stash (short-077), which RC still won. Four RC practical losses occurred in won games. Focus on the losing/drawn cases first.

### RC practical cases, 2M judge

| game | ply | played | best score -> played | result (RC) |
|---|---:|---|---|---:|
| short-023 | 35 | Nc6 | +416 -> +176 | 0 |
| short-073 | 81 | Qd7 | 0 -> -504 | 0 |
| short-050 | 42 | Nh4+ | +300 -> +93 | 1 |
| short-077 | 29 | Rhe1 | +640 -> +117 | 1 |
| short-077 | 71 | a5 | +349 -> +133 | 1 |
| short-077 | 73 | Bd4 | +689 -> +45 | 1 |
| short-027 | 34 | Na5 | -33 -> -728 | 0 |
| short-010 | 153 | Rd6 | +396 -> +80 | 0.5 |

## Recommendation

Preserve the verified focused correctness fixes, but do not declare N6 fully accepted. RC improved focused rule correctness and did not lose significant measured external Elo in this small sample; short-clock gross losses increased. Investigate these actual game cases and isolate changes rather than assuming all rule fixes together improve positional quality. Use the existing frozen H512 and paired regression gates, no threshold relaxation, no new training. The eight bullet games support feasibility, not zero-forfeit guarantees. Coordinate any new tests with Claude/Codex; do not interrupt their Windows runs. No holdout used here.

Evidence: full PGN and game-level CSV, independent regression logs, build info, per-arm move-quality CSV and practical-case FENs in artifacts.
