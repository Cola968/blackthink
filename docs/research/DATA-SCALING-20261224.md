# Data scaling study, night of 2026-12-23/24 (RESEARCH_ONLY)

Arch BT-A3 H512 (unless stated), MAX-A2 engine options, cloud CPU, classical teacher at 2000 nodes,
feste ungerade Sampling-Schrittweite 3. Matches: paired openings with colour swap, fixed 5000 nodes
unless stated. Elo intervals are 95 %. Nothing here is a champion candidate.

## Data
- 200,000 self-play games, 4,660,193 rows in the pool; every training pack passes the holdout filter
  and the data audit. The local sealed holdout lists are still missing here: re-check before acceptance.

## Data curve, equal epochs (16), 2 seeds, 800 pairs (1600 games) per step
| step | Elo | 95 % |
|---|---|---|
| 250k -> 500k | +151.3 | [+136.7, +166.5] |
| 500k -> 1M | +124.5 | [+109.8, +139.6] |
| 1M -> 2M | +96.9 | [+82.3, +111.8] |
| 2M -> 4M | +65.2 | [+50.7, +80.1] |

## Superseded: curve at a fixed budget of 16M positions seen (3 seeds, 1200 pairs)
+140.9 / +113.9 / +63.2 / +31.2. Biased: 250k got 64 epochs, 4M only 4. Do not use.

## Epochs and diversity (1200 pairs; 4M comparison 800 pairs, 2 seeds)
| comparison | Elo | 95 % |
|---|---|---|
| 1M: 16 vs 4 epochs | +147.9 | [+135.4, +160.7] |
| 1M: 64 vs 16 epochs | -110.6 | [-123.1, -98.3] |
| 4M: 16 vs 4 epochs | +56.5 | [+41.8, +71.4] |
| 500k spread over many games vs 500k from few games | +32.1 | [+20.0, +44.3] |

## Continued training and H768-V4 (parent: 4M net at 4 epochs; 2M rows; lr 4e-4; 3 seeds)
| comparison | Elo | 95 % | pairs |
|---|---|---|---|
| H512 continued vs parent | +30.8 | [+19.4, +42.2] | 1200 |
| H768-V4 vs H512 continued | -18.4 | [-29.4, -7.5] | 1200 |
| H768-V4 vs H512 continued, 4+0.04 | -12.7 | [-39.8, +14.1] | 150 |

The parent was under-trained (4 epochs), and the 2M continuation rows are drawn from the same pool.
No H768 advantage at this amount of data; this does not answer 10M+.

## Recipe (this setup)
batch 8192, lr 1e-3 (pilot: 5e-4 / 1e-3 / 2e-3), final lr ratio 0.1, QAT, wdl_lambda 0,
about 16 epochs (4 is too few, 64 overfits; the optimum between has not been located),
positions spread over as many games as possible.

## Reproduce
`tools/research_scaling/`: `gen.sh`, `pool.py`, `run.py`, `recipes/*.json`, `night.sh`.
Summaries and logs: `docs/research/scaling-20261223/`.
