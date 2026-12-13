# Scout replay experiment (2026-12-13)

Opt-in selected-replay policy, not an accepted production teacher.
No change to the running pilot, default Narrow policy, search parameters,
or fresh selfplay. No training/release approval.

Scout uses a minimum 2,200 nodes and two stable completed transitions
(depth >=5), quiet non-check bestmove, abs(score)<=850, and no existing
risk alarm to stop early. From depth 5, score instability >=85cp,
fail-low, or changed move with >=45cp jump triggers deeper search.
Otherwise retain Narrow's conservative 7k soft target / 20k cap.
Rapid is exposed for direct comparison, not adopted by default.

## Evidence
24 archived own development games, two disjoint batches (8+16 games),
2,472 selected requests, 4 workers, archived N3 H512 net on Linux.
Reference is 40k warm replay, with independent TT state for each profile.
No real N5.1 teacher or Ryzen data.

| Profile | Accepted rows (both splits) | Wall seconds | Accepted/s | Nodes | Severe errors among accepted | Reference-rejected but accepted |
|---|---:|---:|---:|---:|---:|---:|
| Narrow | 2103 | 7.9381 | 264.9 | 38012257 | 32 | 52 |
| Rapid | 2084 | 5.5788 | 373.6 | 30430956 | 35 | 53 |
| Scout | 2097 | 6.4269 | 326.3 | 34354382 | 30 | 51 |

Severe = >=150cp or changed mate score, not a game blunder.
Scout saves ~9.6% nodes and is ~23% faster in this small native search
benchmark; the two batches both show a throughput improvement, but
quality differences are too small and correlated to establish equivalence.
Rapid saves more time but has more severe accepted deviations overall.
Scout remains experimental. Timing excludes PGN preparation, packing and
dedup; throughput includes both train/validation accepted rows. Do not
multiply this ratio into a production result or claim 2k accepted/s.

## Host handoff after CPU is free
Use the frozen N5.1 teacher and its exact UCI search options. Prepare a
separate plan from own training-only PGNs and verified holdout exclusions.
```
python tools/n6_replay_profile_trial.py --engine PATH/blackthink.exe --net PATH/teacher.bnn --plan PATH/plan --games 128 --workers 16 --exclusive-cpu-confirmed
```
Repeat with actual worker count/affinity, exact teacher parameters and
a representative development sample. Use --profile scout in
n6_selected_relabel.py prepare only for a separately approved bounded
label experiment, not the current campaign. Compare full unique train
rows/sec, CP/mate deviations, teacher rejection mismatch and student
time-match quality. Historic WDL quarantine remains mandatory.
