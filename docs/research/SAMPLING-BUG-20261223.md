# Single-colour sampling bug: history and scope (2026-12-23)

**Mechanism.** The generator keeps ply `random_plies + k * sample_every`. With 8 random plies and an even step, every kept position has White to move.

## Timeline (git)

| Date | Commit | Event |
|---|---|---|
| 12-07 | `300ec05e` | `tools/nnue_data.py` introduced with `--sample-every 4` as default |
| 12-07 | `7c498169` | noticed in `docs/V0.5/N1-RESULTS.md` (all rows White to move) |
| 12-08 | `e5dd4e4d` | `nnue_datagen.py`: default 3, even steps refused; packs record `stm_black_fraction`; gate D6. C++ `bt_selfplay` default 3 |
| 12-22 | `329f1cca` | `tools/n7_testset_job.py` uses step 8 (does not pass through the guard) |
| 12-23 | `ea2ff680`, `ed131d6d` | `nnue_data.py` default 5; guard in trainer and supervisor; test set step 7; `tools/data_audit.py` |

## Data sets

**Proven affected**

| Data | Rows | Evidence |
|---|---|---|
| Claude N1 (`n1-pack3`) | 109,782 | `docs/V0.5/n1/dataqc.json`: black fraction 0.0 |
| Codex N1 | 152,539 train | `N2-PLAN.md` (in `artifacts/n2-2026-12-08/08-…zip`): "N1 every-4 lieferte ausschliesslich Weiss-am-Zug"; its QAT checkpoint `4262b958…` **warm-started N2** |
| Cloud function test of 12-23 (A/B, H768 v4 route) | 31k per arm | measured 0.0; only a function test |

**Affected by code, data not available here**: the independent test set of 12-22/23 (step 8, White only). Whether it was generated is unknown; audit it on the PC before any use.

**Proven not affected** (measured on the data or committed QC)

| Data | Black to move | Source |
|---|---|---|
| N2 pack, 913,178 train | 0.497 | counted from `codex/n2-data-2026-12-08` archives |
| N3 mixed pilot pack, 770,000 train | 0.495 | counted from `claude/n3-data-pilot` |
| PCR ladder B0, P3, D2000, D8000 | 0.495-0.499 | `docs/test-logs/v0.5/pcr/dataqc_*.json` |
| 25M self-play pack, 25,108,039 train | 0.499 | `actual-25m-pack-audit.json` (commit `fffd2c06`) |

**Not affected according to the committed scripts; the data themselves are only on the PC**

| Data | Step |
|---|---|
| N4 campaigns, rapid cycles | 3 |
| N6 generations (Gen2 to Gen16, `n6_gen2_auto.py`), SCALE100, pilot5, DataForge runs | 1 (some 3) |
| Pools used for Mirror AVG3 and H768 (`pack-auto-14-train-p4`) | built from these generations |
| Human-game pack (`n6_human_pack.py`) | every 4th ply, phase drawn per game: balanced overall, one colour within a game |

Ram: self-play configuration with step 3, reserve selection `ply % 5`. Not affected according to the code; packs not checked by me.

**Possibly affected**: any run that called `nnue_data.py generate` without `--sample-every` outside the committed pipelines, and every local-only pool until `data_audit.py` has run on it.

## Does perspective handling compensate?

In the experiment below, yes. The inputs are side-to-move relative, so a colour-mirrored position is the same input. The label means do differ
(side to move about +62 cp with White to move, about -55 cp with Black), and I first concluded that a White-only pack would teach a tempo bias of
that size. **That was wrong:** the White-only net's mean error on Black-to-move positions is +9.6 cp against +8.0 cp for the balanced net. The net reads
the difference from the placement.

## Controlled experiment (cloud, CPU)

One set of 10,000 self-play games (every position, 2,000 nodes, classical teacher), BT-A1 H128, 139,929 rows per arm, 20 epochs, three seeds; common
validation of 38,176 positions from separate games searched at 30,000 nodes; matches at 5,000 nodes per move, 900 pairs per comparison.
Numbers: `sampling-20261223/summary.txt`; scripts: `tools/research_sampling/`.

| Arm | Sampling | val MSE x1000 (White / Black to move) |
|---|---|---|
| A | step 4, White only (old default) | 2.769 / 2.885 |
| B | step 5 | 2.744 / 2.811 |
| C | random keep (same row count) | 2.781 / 2.859 |

| Match | Elo (95 % CI over game pairs) | per training seed |
|---|---|---|
| A vs B | +0.4 [-13.0, +13.8] | -20.9, +24.4, -2.3 |
| C vs B | -21.8 [-35.3, -8.5] | -32.5, 0.0, -33.1 |
| D (start from A, then B data) vs F (start from C, then B data) | +12.6 [-0.6, +25.8] | +33.1, -7.5, +12.2 |
| D vs E (start from B, then B data again) | +53.7 [+41.0, +66.5] | +71.0, +40.7, +49.6 |

- **A vs B:** no difference demonstrable. The interval over pairs does not include training-seed variance, which is large here; differences below
  roughly 25 Elo cannot be excluded.
- **Warm start (D vs F):** no lasting harm from a White-only origin.
- **D vs E is not about colour:** E trains twice on the same rows, D sees two different selections. It shows that at this size the amount of distinct
  data matters far more than the colour question.
- **C vs B:** pure random thinning did not beat a fixed odd step. Likely reason (not tested): random selection keeps neighbouring plies, which are
  nearly redundant. Three seeds are too few to call the gap certain.
- **Limits:** tiny net, about 0.14 M rows, classical labels, fixed nodes. The later generations used 8 M rows and more; this does not measure them.

## Sampling method

Use an **odd fixed step** (3 or 5) or record every position. `tools/thin_pack.py` (random thinning) stays available but is **not** the recommendation
after the result above. A variant with one random ply per window (keeps spacing) would need generator support and is untested.

## Guards

- `nnue_train.py` refuses a pack with black share outside 0.4-0.6 (`--allow-single-colour` for experiments).
- `tools/data_audit.py` (exit 2 on failure): side to move, score perspective per colour (material correlation, agreement with result), legality,
  mirrored duplicates, train/validation overlap, holdout manifest, degenerate scores; reports phase, material, score and result distributions, mate
  positions, king buckets, active features. `kaggle_h512_ab.py` runs it before training.
- On the real N2 and N3 packs it passes these checks except the holdout gate: 2,575 and 1,372 train rows coincide with positions of manifest
  tiers A+B (about 0.2-0.3 %, data older than those matches). Nothing was discarded.
