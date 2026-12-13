# Experimental full-selfplay speed trial (not a production approval)

The observed owner-host rate of 661 raw TRAIN rows/s is not interchangeable
with the earlier ~2k replay-label projections. Unstored moves, validation,
variable game lengths and actual nodes per stored record all matter.
These experiments use the archived N3 H512 net on Linux, four workers,
not the accepted N5.1 teacher or the Ryzen 5700X. No running campaign changed.

## New profiles

- `spike-yield`: predictive 7k profile, may stop a stable unprotected capture
  from depth 5, after 3k nodes; captures cannot enter quiet BTD samples.
- `spike-rapid`: same yield rule, 4.5k soft target and 3k forecast floor.
  Existing 20k cap, king/check/score instability safeguards retained. This
  is not an exact-quality guarantee; the changed game history matters.
- `spike-forced`/`spike-rapid-forced`: when precisely one legal move exists
  and the current position is in check or the move captures/promotes, play
  it without search. No score/row is produced. Track forced skips explicitly;
  independent replay checks the count and legal trajectories. Other moves
  use narrow/rapid respectively. TT state later in game can differ.
- `BT_EXPERIMENTAL_BSCAN`: optional bit-scan slider masks, independent of
  PEXT. No default changes. 2,399,744 exact attack comparisons passed;
  four alternating replay runs produced byte-identical 1,792-row TSVs.
  Median wall time 4.972s baseline vs 5.087s BSCAN; **not a speed win**.

## Same-position replay, 20 archived development games (1792 rows)
| Mode | Mean nodes | CP MAE vs fresh40 | Severe CP/mate changes | Replay rows/s |
|---|---:|---:|---:|---:|
| narrow | 14214 | 11.16 | 17 | 358.5 |
| predict | 11825 | 11.43 | 20 | 412.3 |
| yield | 11529 | 12.38 | 23 | 442.9 |
| rapid | 9532 | 12.73 | 18 | 585.8 |

Severe = >=150 cp or changed mate value; not game blunder rate. Inputs
are correlated development games, not a holdout. Rapid needs a real teacher
replay and a trained-net test before production. No proven zero-loss claim.

## Actual native selfplay (64 games/mode, two alternating 32-game runs)
| Mode | Median raw train rows/s | Median nodes/row |
|---|---:|---:|
| narrow | 186.80 | 31399 |
| rapid | 205.81 | 27131 |

Only ~10.2% higher actual raw train throughput, despite ~49% higher replay
node efficiency. One seed had almost no speed gain. The second showed a
larger gain. Independent replay of all 128 games passed. Not a unique row
rate. For perspective, one extra 32-game trial each, with forced skip, gave
173.89 and 198.36 rows/s respectively; independent replay 64/64 passed.
Neither forced mode is a demonstrated throughput improvement. Original
narrow profile stayed byte-identical over eight selfplay games after changes.

## Run the actual hardware comparison before choosing a larger campaign
```powershell
python tools/n6_speed_trial.py --engine PATH/NEW-DRIVER --net PATH/VERIFIED-TEACHER --out PATH/NEW-SPEED-TRIAL --workers 16 --games 512 --block-games 64 --repeats 2 --profiles spike-narrow spike-predict spike-rapid --replay-games 128 --exclusive-cpu-confirmed --owner-approved-datagen
```
Include the exact `--teacher-param NAME=VALUE` switches from the match
receipt. Real rate and later exact dedup decide, not the 40k replay ratio.
For new or intentionally resumed broad campaigns only, `n6_pilot5.py
--first-raw 4500000` can try the first dedup checkpoint at 4.5M rather than
5M. It still requires 4.25M unique broad rows and automatically extends
if needed. If retention is >=94.45%, up to 500k raw rows may be spared
(roughly 12.6 minutes at 661/s); no guaranteed saving. Existing run remains
untouched. Do not combine old and new profile receipts in one raw root.
