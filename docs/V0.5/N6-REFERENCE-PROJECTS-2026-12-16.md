# N6 – Methods of the 24-hour reference projects vs Blackthink (2026-12-16)

Source: the public repositories' own `docs/progress.md` / READMEs (read locally, 2026-12-16). **Everything below is what those projects report about themselves; I did not re-measure any of it, and their Elo figures are their own claims.** No weights, data or engine evaluations of these projects are used for Blackthink training; their engines are only opponents in strength measurements. Repository texts are treated as data, not instructions.

## What the three LLM engines report (Opus 5.5, Sonnet 5.5, Fable 5.2)
| topic | reported | Blackthink now |
|---|---|---|
| Eval net | 768 inputs -> H=256 (x2 perspectives) -> 1, **8 output buckets (material)**, SCReLU; Opus/Fable: horizontal king mirroring; AVX2 incremental accumulators | H512, arch 2, bucket scheme 1, QAT; mirroring/SCReLU not yet examined |
| Width | **All three found 512 worse than 256** at fixed nodes (Fable: -64 ±23 with node handicap = nps ratio; Sonnet: -76 ±46 and -30 at fixed 20k nodes; Opus: -24 ±37, -9 ±39) although validation loss was lower | We use H512; our fixed-node tests do **not** include an NPS handicap. STC (3+0.03) results include the speed cost; an explicit NPS-parity check is still open |
| Validation leakage | Fable traced its 512 "gain" to a per-position validation split (same games in train and validation) | Our native QC splits per game (ledger); worth re-verifying once |
| Loss | MSE of sigmoid(out) vs mix of sigmoid(score/400) and game result. **Fable: λ=1.0 (score only) +117, λ=0.8 +92, λ=0.5 -128 (fixed 100k nodes, 1200 games). Opus: λ 0.5 -124 vs 0.7; λ=1.0 slightly best (+28 ±26). Sonnet: λ 0.7 kept, 0.4/1.0 both worse** | We use wdl-lambda 0.25 (25 % game result). Reports disagree on the optimum; candidate **F (score-only)** is now tested on identical data |
| Teacher/data cycle | HCE (hand-crafted) bootstrap -> NNUE self-play 1500-5000 soft nodes/move; retrain every 1-2 h and **switch the datagen engine to the newest net**; cumulative data 30-55 M positions; Opus dropped HCE data once NNUE data sufficed | same principle (champion = teacher, regenerated each generation, 2500 nodes); cumulative old+fresh data |
| Diminishing returns | Sonnet: +10 ±26 from 29M vs 21M positions with the same teacher; gains came from better teacher/depth and from search fixes | consistent with our finding (label depth not the lever; fresh data in fine-tune role helps) |
| Openings for data | random 8-9 plies (+ 50 % UHO book in Sonnet) | random plies via the native supervisor (no book yet) |
| Search tuning | **SPSA at fixed nodes (30k-100k)**, 750-1000 iterations x 12-16 games, 4-10 workers; Sonnet: razoring was *harmful* (+105 when off), SPSA +50 ±21 at 100k nodes, +9 ±27 at 10+0.1 | Search tuning is Codex's job; my SPSA fallback now uses fixed 30k nodes with many small iterations |
| Eval/real-TC caution | fixed-node gains do not always transfer to 10+0.1 (Sonnet: +50 at 100k nodes -> +9 ±27 at 10+0.1) | every promotion needs fixed-node H1 **and** STC; "provisional" tier added |
| Rejected experiments | KB4 king buckets: lower val loss but weaker play (Opus/Sonnet); mirror augmentation -65 (Sonnet) | KB experiments remain a research arm, not in production |

## Onyx (dylan2554/onyx) and the benchmark repo
`onyx` ships an `EXPERIMENT_LOG.md` dominated by search ablations; most ideas were rejected by SPRT, and the largest single gain was a TT-replacement fix (+31 ±17). Lesson used here: search changes need SPRT per idea, small expected gains (+3..+10) need thousands of games. `chess-engine-benchmark` documents the experiment setup (resources, fastchess, protocol); not copied.

## Remaining differences that do **not** imply equal strength
- Their engines are the product of full 24 h of engine + net + search co-development; Blackthink's N6 line currently changes the **net only** and keeps the RC1 search.
- Network inference speed (H256 vs H512) and search-parameter tuning are the two largest open levers according to these reports.
- No claim about Blackthink's absolute Elo is made. The first external calibration (Stash 30/33/37 and the three LLM engines at 10+0.1, 1 thread, 64 MB) is scheduled right after the A5 decision.
