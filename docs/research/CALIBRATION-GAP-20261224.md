# Why the research net calibrates ~500 Elo below the champion (2026-12-24, ~18:20 UTC). Calibration still running

Interim (not final): n8000-e8-s1 about 2840-2870 [95 % about 2610..3000] after 42-48 games against Drofa 4.1.0, Cadie 2.1,
Stash 33; 0/10 against Stash 37. Reference points: Mirror AVG3 3341 [3328;3354] (2108 games, same references among others);
MAX-A2 3373 (670 games, broader pool, less strict protocol). The two champion numbers are not comparable with each other.

## Checked, no fault found
| check | result |
|---|---|
| search sources vs MAX-A2 `39f631be` | only `nnue.cpp/.hpp` differ (AVX2 tiling, widths up to 1024); tests in CMakeLists |
| options | the 11 MAX-A2 options, Hash 64, Threads 1 |
| net loaded | "EvalFile loaded: hidden 512"; NNUE and classical eval differ; net SHA-256 3df8d09e... |
| Python vs engine | 28,460 positions (26,841 distinct, both sides, castling, ep, promotions, king buckets): 0 eval mismatches, 0 accumulator mismatches |
| time | 0 time forfeits on either side |
| speed, depth (0.4 s, 8 openings, 3 games running) | ours 1.55 Mnps depth 13.6; Drofa 1.97 / 15.4; Stash 33 2.60 / 15.8 (engines' node counts are not comparable) |
| build | Release -O3, AVX2 kernels by function attribute; no PGO, no LTO (MAX-A2: PGO) |
| losses (first 37) | 36 show a lasting material deficit of >= 2 pawns, first at median move 37.5; 31 of them between move 16 and 50 |

## Confirmed differences from the champion
| | research net | Mirror AVG3 |
|---|---|---|
| label teacher | classical evaluation, 2,000 nodes | own NNUE of the previous generation, typically 2,500 nodes |
| history | one generation, cold start | Gen6-16 chain, warm start |
| training rows | 8 M | pool of 56.7 M |
| match conditions | cloud, 4 cores, 3 games at once | owner PC, 8 cores, 2 games at once |

## Hypotheses (not proven)
1. Main cause: the net learned to imitate a hand-written evaluation at shallow depth.
2. Smaller: 7x less data, no iteration over generations.
3. Smaller: no PGO (speed only).
Not excluded: a weakness of this build or environment common to all nets. The clean test (same build with AVG3 net) needs
the AVG3 net, which is not available in the cloud.

## Consequences
- Data-scaling results (+151/+125/+97/+65, +83) are relative, at ~2,400-2,900 level with classical labels. Transfer to the
  champion is unproven.
- No 40k-label net has an external number.
- A warm start from the champion is not possible here (no checkpoint). Cold start is not wrong, but one generation from a
  classical teacher cannot be expected to reach the champion.
- Cloud path without the champion net: further generations with our own net as teacher (n8000-e8 -> gen 2 labels), measured
  externally each time.

## Final result (20:28 UTC, 800 games, 0 time forfeits)
n8000-e8-s1: **2808 [95 % 2755..2849]** on the three main references (600 games, W/D/L 18/38/544); against Stash 37 alone
2743 [2560..2849] (200 games, 1/6/193). Data: `calibration-n8000e8-20261224/`.
