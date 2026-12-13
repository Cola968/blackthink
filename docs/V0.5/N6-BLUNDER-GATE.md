# N6 A0/B0: quality-first comparison, no extra training loop

Do not start any commands on the owner machine until the live N5.1 SPRT ends.
No Windows run, raw pack or real checkpoint has been created by this branch.
The pure teacher pack and function-preserving widening tools are in the parent
commit; use their documented required inputs. A0 and B0 are both planned,
regardless of A0's initial result. The raw labels were made by bb33250/WDL15,
not by an as-yet unaccepted N5.1 candidate.

## Identical data and training budget

After the owner-approved CUDA slot is available, audit the original raw
labels, run the pure pack builder and verify the actual WDL15-to-H512 control.
Execute these sequentially from the repository root with the *actual* paths.
Reuse the same pack and sample order. Do not warm-start B0 from A0.

```
python tools/n6_widen_nnue.py --source WDL15.pt --out WDL15-H512-init.pt --hidden 512 --seed 6
python tests/test_n6_widen.py
python tools/nnue_train.py --pack N6-A0-pure-pack --out runs/N6-A0 --hidden 256 --arch 2 --bucket-scheme 1 --init-checkpoint WDL15.pt --epochs 2 --batch 8192 --lr 3e-5 --lr-final-ratio 0.1 --wdl-lambda 0 --qat --seed 6 --device cuda --owner-approved-gpu --threads 4 --stream-chunk-rows 262144 --checkpoint-every 100 --save-best
python tools/nnue_train.py --pack N6-A0-pure-pack --out runs/N6-B0 --hidden 512 --arch 2 --bucket-scheme 1 --init-checkpoint WDL15-H512-init.pt --epochs 2 --batch 8192 --lr 3e-5 --lr-final-ratio 0.1 --wdl-lambda 0 --qat --seed 6 --device cuda --owner-approved-gpu --threads 4 --stream-chunk-rows 262144 --checkpoint-every 100 --save-best
```

The existing Q3 export pipeline must pass for actual A0/B0 nets before
playtesting. Neither loss nor parity is a playing-strength result.
The native N5 label scores are not automatically calibrated chess truth.

## Compare fewer blunders, not individual historical vetoes

Use the same frozen engine binary for A (WDL15), A0 and B0. Syzygy and all
search options must be identical across the three arms. The 504 development
suite is not a blind test. The 515 prospective suite has 515 unique game
positions, but is independently valid only after auditing ALL ancestor
training/validation packs using n51_release_holdout.py audit. Do not train on
or tune against that prospective suite. It is not the previous 515 exclusion
keys, which must separately remain excluded.

Config example (substitute actual paths, never overwrite original nets):
```json
{"exe":"n6.exe","judge":"stockfish.exe","nets":{"A":"wdl-15.bnn","A0":"N6-A0.bnn","B0":"N6-B0.bnn"},"options":{}}
```

After CUDA finishes and CPU is free, run:
```
python tools/n6_quality_gate.py --stage dev --candidate A0 B0 --config compare.json --out n6-dev.json --exclusive-cpu-confirmed
```

Both fixed 25k nodes and fixed 12ms with zero overhead are measured.
The same independent judge evaluates all distinct chosen moves once per
position and budget. Gross means at least 150 cp loss when the judge's
best score is at least -150 cp (finite-search diagnostic, not an oracle).
Historical headline counts may differ; compare the freshly measured A
in the same protocol. Reports list old/new errors, rescued positions,
new regressions, separate category results, paired exact two-sided
McNemar p-value (descriptive; not multiplicity-corrected), and missing PVs.
No check may be bypassed because the net solved Ray-bot.

### Explicit quality milestones (same 504 positions, paired baseline A)

| Milestone | Gross errors | New errors vs A | Quiet defence + conversion reduction vs A |
|---|---:|---:|---:|
| Stage 1 | <=11 | <=2 | >=50% |
| Stage 2 | <=5 | <=1 | >=75% |

All three checks must pass to report the milestone as achieved. The
category reduction is combined, not a claim of improvement in each
category; individual categories remain visible. With 15 baseline focus
errors this requires at most 7 and 3 remaining focus errors respectively.
A zero-error focus baseline has no defined percentage reduction and is
reported as unproven, not automatically passed. Use actual measured
baseline counts, never assume the historical 15/504 counts reproduce.
The primary milestone uses 25k nodes; the 12ms result is shown separately
under the same criteria. No additional engine launches are needed.
The 515 holdout has different strata and is assessed by paired reductions,
not the 504 milestone. These milestones are diagnostic quality targets;
partial success may justify further development, but not a claim that the
target has been reached. Match strength and external calibration remain
independent requirements.

Select at most one candidate for the final 515 evaluation AFTER development
screening and time-SPRT (same thread count, equal clock, exclusive CPU).
Require a genuine improvement in both development budgets; <=11/504
at 25k is the next explicit target, <=5/504 a later target; no observed
rate is promised. A fixed-node win alone does not justify H512's speed loss.
Require a predeclared match noninferiority margin, not just an
inconclusive SPRT. An unchanged/mixed result remains a research candidate.

```
python tools/n51_release_holdout.py audit --suite tests/data/n51_prospective_515.csv --pack ALL_ANCESTOR_PACK_PATHS_AND_NEW_PACK --out n6-holdout-audit.json
python tools/n6_quality_gate.py --stage holdout --candidate A0 --config compare.json --audit n6-holdout-audit.json --dev-report n6-dev.json --out n6-holdout.json --exclusive-cpu-confirmed
```

Replace A0 with B0 if B0 was selected before opening the holdout. Require
lower gross counts in both budgets and inspect new errors and confidence;
do not declare a universal elimination of blunders based on small counts.
Full technical regressions, match results and external calibration remain
mandatory before release/CCRL. If the holdout fails, do not tune against it:
keep the existing baseline and collect a fresh holdout for future work.
The gate emits no release approval and does not start a match or trainer.
Unit tests cover paired counts, exact p-value and frozen suite hashes;
real engine scoring requires the production binaries and python-chess.

## Scaling decision

Do not assume the bucket compatibility guard is a new bucket architecture:
scheme 1 is unchanged; mismatched warm starts are rejected. A0 changes
both teacher targets and the result-loss weight, so its improvement cannot
be attributed to only the removal of N3 scores. B0 vs A0 isolates width
under the same number of examples and steps (not equal wall-clock time).
The isolated synthetic H512 NPS delta is not a measured 5700X result.
If H512 is promising but the small pack is limiting, compare H256/H512
again on the same larger pack rather than assuming H512 wins.

After selecting a stable teacher, generate native-score data in staged
increments (10M first, then up to 25M if justified by learning curves).
Datagen, timed matches and CUDA training stay in mutually exclusive
machine slots. The 1,470-position C++ byte-parity claim alone does not
establish production throughput, teacher provenance or pack integrity.
Keep Search V3 as independently togglable options: one combined screening
candidate is acceptable to save time, but isolate or bisect any regressions
if the package fails. Do not describe an inconclusive match as a measured
gain. PGO and SPSA follow a stable architecture; no external calibration
or CCRL rating has been established by these scripts.

## Single launch on the owner machine (after SPRT)
Once the active SPRT has completed and the raw pack has been built and
verified, the new launcher replaces the separate widening/training/export
commands above. Use the actual paths and pinned hashes from the campaign.
The default invocation prints the commands, without starting a process.
Execute only after confirming local exclusive CPU and GPU approval:
```
python tools/n6_launch_ab.py --pack N6-A0-pure-pack --pack-sha PACK_MANIFEST_SHA --checkpoint WDL15.pt --checkpoint-sha WDL15_PT_SHA --engine n6.exe --engine-sha N6_ENGINE_SHA --out runs/N6-AB --exclusive-cpu-confirmed --owner-approved-gpu --execute
```
The launcher checks the pack/shard hashes, native-data manifest, actual
checkpoint and engine hashes, CUDA availability and fresh output paths;
runs widening tests, then A0/B0 sequentially and both exports; records Q3
fidelity and engine parity in launch-status.json. It cannot itself verify
remote Windows CPU exclusivity: the flags require the local operator's
actual process/lock check. No local execution was performed by the chat
agent. If interrupted, retain all checkpoints and resume individual
training commands only with the same config; do not overwrite the old
campaign directory. The launcher does not run diagnostic matches or
approve release. After both exports run the quality gate above.
