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

## Warm start with new positions (1M net, then 1M disjoint positions, lr 4e-4, 3 seeds, 1200 pairs)
| comparison | Elo | 95 % |
|---|---|---|
| warm 1M+1M vs 1M cold | +79.7 | [+67.8, +91.7] |
| warm 1M+1M vs 2M cold (8 epochs) | +6.7 | [-4.7, +18.0] |

The warm path saw twice as many positions as the 2M cold net. Against 2M cold at 16 epochs it was not
matched directly; indirectly (+80 vs +97 over the 1M net) warm start shows no gain over retraining.

## Totals
44 training runs (10.5 h summed run time), 39,500 match games in the listed comparisons (2.7 h),
about 11 h wall clock. Nets and the data pool exist only in the cloud container.

## Not done
Mixing old data with new 40k-teacher data, teacher-quality comparison, 8M step, width test beyond
H768, time-control confirmation of the data curve. No comparison against the MAX-A2 champion net.

## Strategy for 10M / 25M / 50M / 100M (proposal; estimates, not measurements)
| rows | generation here (classical 2000 nodes, ~2M rows/h) | 16 epochs, this CPU, per seed | 16 epochs, one T4 at 112k pos/s (Ram's figure) |
|---|---|---|---|
| 10M | ~3 h beyond the 4.66M pool | ~1.4 h | ~0.4 h |
| 25M | ~10 h | ~3.4 h | ~1 h |
| 50M | ~23 h | ~6.7 h | ~2 h |
| 100M | ~48 h | ~13.5 h | ~4 h |

1. First mix this pool (4.66M) with Ram's ~5M 40k-teacher rows: 10M total without new generation.
   Arms at equal budget: old only, new only, mixed, pretrain old then finetune new.
2. Then H512 8M against 4M at equal epochs, and 8 / 16 / 32 epochs at 4M.
3. Go to 25M+ only if 8M still gains clearly; train those on GPU. Gain per doubling fell
   151 -> 125 -> 97 -> 65; values beyond 4M are not measured and are not extrapolated here.
4. Re-test H768 against H512 at 10M+ from the same starting point.

## Recipe (this setup)
batch 8192, lr 1e-3 (pilot: 5e-4 / 1e-3 / 2e-3), final lr ratio 0.1, QAT, wdl_lambda 0,
about 16 epochs (4 is too few, 64 overfits; the optimum between has not been located),
positions spread over as many games as possible.

## Reproduce
`tools/research_scaling/`: `gen.sh`, `pool.py`, `run.py`, `recipes/*.json`, `night.sh`.
Summaries and logs: `docs/research/scaling-20261223/`.

## Preregistration: 4M vs 8M (written 2026-12-24 ~12:15 UTC, before any 8M training)
- A: 4M x 16 epochs (existing nets n4000-v64m, seeds 1,2). B: 8M x 8 epochs. C: 8M x 16 epochs.
- 8M = the exact 4M rows of A plus 4M further rows (canonical-position disjoint) from the enlarged pool.
- A and B: 7,808 updates each, batch 8192, same per-step LR schedule, same seed (identical initial weights), same
  teacher and validation set. C: 15,616 updates.
- Primary: B vs A. Secondary: C vs B, C vs A. 5,000 nodes, 800 colour-swapped pairs, two seeds pooled, paired 95 %
  interval, no early stop. Time control 4+0.04 for B vs A and C vs A, 200 pairs.
- Training wall time is recorded per run (2 parallel runs x 2 threads, as for A).

### Amendment ~14:05 UTC, before any 4M/8M match (finding by Ram, BT-RAM-20261224T134026Z-QC)
Until now every seed played the same 400 opening lines, so "1200 pairs" were 400 distinct starts. Re-analysis with the
opening as sampling unit (`tools/research_scaling/cluster_ci.py`, output `scaling-20261223/cluster-ci.txt`) changes the
interval widths by a factor of 0.93 to 1.05; no conclusion changes. From now on seed 1 plays balanced_8ply (400 lines)
and seed 2 the 386 lines of balanced_8ply_confirm not in it: 786 distinct pairs instead of 800 for the 8M comparisons.
Openings are not deduplicated against the training rows.
