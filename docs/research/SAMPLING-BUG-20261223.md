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

Partly. The inputs are side-to-move relative, so a colour-mirrored position is the same input: no part of the input space is missing.
The **labels** are not compensated. In balanced packs the mean score for the side to move is about +60 to +72 cp with White to move and -52 to -60 cp with Black
to move (N2: +60.5 / -59.7; N3: +65.8 / -52.2). A White-only pack therefore teaches "the side to move is about 60-70 cp better".
`N1-RESULTS.md` ("does not bias the loss") is not correct in that general form.

## Sampling method

A fixed step is fragile (parity and periodicity). Recommended: record every position (`--sample-every 1`) and thin with `tools/thin_pack.py`
(hash of position, game and seed). It balances colours in expectation, has no period and needs no generator change. An odd fixed step is acceptable;
a random per-game phase with an even step balances the total but not the single game.

## Guards

- `nnue_train.py` refuses a pack with black share outside 0.4-0.6 (`--allow-single-colour` for experiments).
- `tools/data_audit.py` (exit 2 on failure): side to move, score perspective per colour (material correlation, agreement with result), legality,
  mirrored duplicates, train/validation overlap, holdout manifest, degenerate scores; reports phase, material, score and result distributions, mate
  positions, king buckets, active features. `kaggle_h512_ab.py` runs it before training.
- On the real N2 and N3 packs it passes these checks except the holdout gate: 2,575 and 1,372 train rows coincide with positions of manifest
  tiers A+B (about 0.2-0.3 %, data older than those matches). Nothing was discarded.
