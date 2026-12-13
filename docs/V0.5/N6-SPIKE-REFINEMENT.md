# N6 narrow and predictive soft-node spikes
Parent af2f68788c7e09469ed4f974c5e861afc4ea1f99. Replay-only, opt-in. No production settings, baseline UCI, or active jobs changed.

## Two new candidates
- spike-narrow: 7k soft, 20k hard. Preserve checks, forced moves, small endgames, near Rule-50, mate/promotion protection; king-ring threshold 4 instead of 3; score jump >=120 cp, fail-low with >=60 cp jump, or changed best move with >=80 cp jump. Ordinary captures or one unstable iteration no longer automatically spend the spike.
- spike-predict: same narrow rule plus a bounded cost forecast (growth factor from recent iteration costs, clamped to 1.5–4). After a stable completed depth >=6, at >=4.5k nodes, finish early if predicted next iteration exceeds 12.5k cumulative nodes and no protection is active. The threshold is a heuristic, not a proven quality bound. Hard cap remains 20k; explicit extensions stay active once chosen.

The original spike policy remains unchanged. Explicit spike flags do not measure all hard-cap work: a search that crosses the soft target only in an incomplete iteration can consume the cap without ever setting the flag. Use measured mean node count, not the explicit spike rate, for capacity estimates.

## Development experiment
Same 814 positions / 12 game trajectories as parent, then a separate 1,792 positions / 20 newly generated internal game trajectories (fixture tests/data/n6-soft-pilot-fresh-games.tsv, 12k-node selfplay, 4 opening plies, archived N3 H512 net). Both are development data, not independent engine-strength holdouts; games/positions are correlated. The new rules were defined before replaying the second sample. Linux executor, 4 game workers, 32 MiB hash per worker, GCC x86-64-v3. All modes replay identical game trajectories. Fresh40 clears search state each scored row but preserves actual repetition history; candidate TT stays warm by game. CP MAE excludes mate comparisons. Severe = >=150 cp or changed mate score, not a verified game blunder.

| fixture | mode | mean nodes | CP MAE | severe / rows (mate changes) | explicit spikes | rows/s |
|---|---|---:|---:|---:|---:|---:|
| old | original spike | 16288 | 9.45 | 4/814 (0) | 286 | 318.9 |
| old | narrow | 14163 | 9.93 | 8/814 (1) | 50 | 364.4 |
| old | predict | 11444 | 8.97 | 5/814 (1) | 44 | 449.1 |
| new | original spike | 16429 | 11.46 | 21/1792 (2) | 688 | 326.7 |
| new | narrow | 14214 | 11.16 | 17/1792 (2) | 154 | 346.7 |
| new | predict | 11825 | 11.43 | 20/1792 (4) | 150 | 424.8 |

Fresh40 on new fixture 39,841.2 nodes/row and 121.4 rows/s. Predict has 3.50x observed replay throughput vs cold 40k, 1.30x vs original spike on this machine; mean node saving vs initial spike 28%. Narrow has fewer severe changes than original on second fixture, but more on first. Predict shows more mate-score discrepancies on new data. No zero-loss proof and no training authorization. A 40k teacher is a comparison point, not ground truth.

Using unverified 27M NPS, new-fixture mean budgets project 1643 original, 1899 narrow, 2283 predictive labels/s before overhead; at 20M NPS ~1217, 1407, 1691 respectively. Actual Ryzen performance depends on network width, thread scaling, game distribution and filter rate. These are replay labels, not accepted BTD training rows; selfplay itself costs additional work depending on pipeline. A million fresh samples from 40k labeling cannot automatically be treated as a million useful selfplay training records.

Smoke: all seven modes deterministic, reset by game, split/combined outputs identical, reject illegal moves/out-of-order IDs. No changes to existing search behavior.

## Recommended next action
On the actual frozen N6 teacher, run the replay pilot on at least 1000 distinct own training-game trajectories, with frozen separate validation games, verify per-game split and label perspective, then train a small equal-count comparison from 40k vs predictive vs narrow. Keep targeted king-safety, quiet defense, conversion and endgame cases at 40k and never reuse holdout rows for training. Do not select solely on CP MAE, especially given mate discrepancies. Train with exact native label provenance and judge on independent game and position suites plus equal-time matches. Only a measured quality/strength and throughput win warrants a 3–5M production pilot, then scale 25M. No automated launch or release.

```sh
python tools/n6_soft_pilot.py --engine ENGINE --net NET --games tests/data/n6-soft-pilot-fresh-games.tsv --out pilot.json --hash 32 --workers 4 --modes spike spike-narrow spike-predict --training-only-confirmed --exclusive-cpu-confirmed
```
