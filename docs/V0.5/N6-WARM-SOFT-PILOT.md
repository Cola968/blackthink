# Warm TT / 7k soft node replay experiment

Diagnostic only. Parent ce8e6cb3c279c6bf7a2720cd294e71f866c93224.
Existing UCI search, selfplay, label commands and production settings are unchanged. No promotion or training export.

## Implementation

`label-soft-pilot NET HASH MODE OPENING_PLIES` reads game-ID and a sequence of legal UCI moves from startpos per line. It validates the full sequence before scoring it, reconstructs actual repetition history, and resets search state at each game start. All five modes replay identical fixed move trajectories; they do not choose the game moves, so these results do not establish selfplay strength or WDL quality. Fresh40 clears search state before each scored position, while preserving game history. Warm40 retains game-local TT and history. Warm7 stops after a completed iteration at/above 7000 nodes (hard cap 14000). Hard7 uses a hard 7000 node cap. Spike tries a 6500 soft limit with a 20000 hard cap, extending for checks, king-ring pressure, forced moves, small endgames, near Rule-50, instability, capture/promotion, or mate scores. Once extended it does not resume the soft stop. Hard-cap searches can abort an unfinished iteration and retain the last completed result. The actual work can therefore be much higher than the soft target.

No assumption is made that warm TT doubles effective depth: state changes also affect scores, history and search order. Warm replay must never be treated as an independent fresh label or imported into the fresh cache. The test corpus is not an independent holdout; no external-engine labels are used.

## Measured development pilot

12 internally generated development trajectories, 814 scored positions, archived N3 H512 net SHA-256 56eefb475c877a40394226038d57ef249630abe16ac60301feb30aad1fa500f0. Four concurrent game workers, 32 MiB hash per worker, GCC x86-64-v3 on Linux. Not production N6 network or Ryzen hardware. Fixture is tests/data/n6-soft-pilot-games.tsv. The development games were produced by the existing N6-threat-v2 native selfplay executable with 12000 hard nodes per move, starting after four opening plies. No claim to actual game result integrity or training data suitability.

Second isolated replay of all five modes (third overall timing run):
| mode | mean nodes | median depth | CP MAE vs fresh40 | >=150 cp or changed mate score | rows/s |
|---|---:|---:|---:|---:|---:|
| fresh40 | 39918 | 8 | 0 | 0 | 128.8 |
| warm40 | 39921 | 9 | 11.48 | 11 | 136.6 |
| warm7 | 11695 | 7 | 12.76 | 7 | 467.8 |
| hard7 | 6999 | 6 | 18.86 | 14 | 726.1 |
| spike | 16288 | 7 | 9.45 | 4 | 316.4 |

Spike: 286/814 explicit extensions, 345 soft stops; other rows reached cap or never completed an eligible soft iteration. Not the assumed 10% spike rate. Scores and all node counts matched across repeat runs. The first isolated run measured 2.67x spike vs fresh40; final isolated run 2.46x. The hard 7k mode saves more nodes, but incurs more large discrepancies including one changed mate score. None has demonstrated zero quality loss. Fresh40 is a comparative teacher, not ground truth.

At 27M aggregate NPS (unverified on target), simple node-cost arithmetic for these average budgets gives approximately 1658/s spike, 2309/s warm7 and 3858/s hard7 before overhead. The proposed 3300–4000/s for spike is not supported. At a 20M NPS baseline, the respective projections are 1228/s, 1710/s and 2857/s. These are not observed hardware rates. A warm TT across an arbitrary shuffled FEN corpus does not reproduce game-local reuse.

Smoke test: all five modes reproducible, resetting per game gives exact same results when inputs are split or combined, illegal moves and non-increasing game IDs rejected. Reference and candidate used identical scored row IDs. CP MAE excludes mate comparisons; changed mate scores are separately counted as severe.

## Next decision gate

Run on the actual frozen N6 teacher on a large game-level training-only calibration set using independent game blocks and target hardware. Do not equate any of these labels to 40k. If the candidate passes a separately frozen label-error gate, run a small pure-data training comparison against the native 40k labels and independent blunder + time-SPRT tests. Only promote if the label policy actually improves the network under equal time. Keep targeted king/defense/conversion/endgame labels at 40k until evidence supports a change.

```sh
python tools/n6_soft_pilot.py --engine ENGINE --net NET --games tests/data/n6-soft-pilot-games.tsv --out pilot.json --hash 32 --workers 4 --training-only-confirmed --exclusive-cpu-confirmed
```

The report never authorizes training or release.
