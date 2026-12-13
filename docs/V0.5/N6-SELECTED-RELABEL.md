# Selected replay: bounded hybrid data experiment (2026-12-13)

Do not interrupt the active 5M production run. This independent branch is
a proposal for the next campaign, not an accepted teacher or training pack.

Instead of playing each move again, replay existing **own training-only**
complete PGN trajectories, prefilter and deduplicate, then invoke native
search only on selected quiet plies. Preserve repetition history and warm
TT within each game. No SPRT, holdout, external games or old CP scores.
The outcome of an old game is historical WDL, not the current teacher's
outcome. All output is explicitly quarantined; a separately approved
score-only recipe and a new matched teacher quality pilot are required.
Non-terminal/adjudicated PGNs are skipped by the current bounded tool.

## Measurements (Linux sandbox, old N3 H512 net, not Ryzen/production)
64 archived own selfplay games, 9,449 plies, 6,357 selected requests,
120 duplicate/existing candidates rejected, planning 1.90 s.
5% deterministic deep selections, remainder Narrow Spike.
5,185 training and 309 validation records, 5,494 unique record keys,
all shard hashes and record counts verified. Native search replay:
16.39 s / 316.36 accepted train rows/s (4 workers; excludes planning,
Python pack verification and disk finalization).
Prior comparable local full-selfplay tests yielded 186.80 raw train rows/s
(Narrow) and 205.81 (Rapid). These metrics differ in scope; no Ryzen
extrapolation is an observed speedup. Resume verified no fresh rows and
identical pack hashes. Illegal trajectory and duplicate selection rejected.
Four Python tests passed.

Quality is **not** accepted: on 782 selected requests from 8 games,
all-Narrow vs all-40k warm yielded 754 CP pairs, MAE 24.29 cp, 19
differences >=150 cp, and 6 changed mate-involving scores. This is not a
blunder rate and is a warning against assuming label equivalence. Require
a representative independent matched comparison and a student time match.
Calibrate critical-position deep triggers before large-scale use; do not
increase the narrow fraction if these errors persist.

## Handoff (after exclusive CPU handoff)
Build the host engine using the normal release flags. Use an actual own
training PGN archive, not test PGNs. Confirm the full plan and teacher
hashes, and supply all holdout keys plus existing packs to exclude.
Example (replace paths and hashes; do not run while a match/datagen owns CPU):

```
python tools/n6_selected_relabel.py prepare --pgn own-train.pgn --exclude holdout-keys.txt --exclude-pack existing-pack --out plan --max-rows 100000 --deep-percent 10 --own-training-only-confirmed --exclusive-cpu-confirmed
python tools/n6_selected_relabel.py run --plan plan --engine blackthink.exe --net teacher.bnn --out labels --expected-engine-sha SHA256 --expected-net-sha SHA256 --workers 12 --hash 32 --block-games 16 --exclusive-cpu-confirmed --owner-approved-relabel
```

Pin the same tested teacher options with repeated --teacher-param NAME=VALUE.
Measure full accepted unique training rows/s and compare against a fresh
selfplay run on the Windows host. Historical WDL remains quarantined.
Do not merge the pack into a WDL-mixed run or count old rows as novel;
global overlap across all campaign packs must be checked. Plan max 1M.
A stale owner.lock after a crash requires an exclusive process check
before removal. Resume checks immutable block receipts and teacher hashes.
Do not change live engine, teacher or ongoing pilot.
