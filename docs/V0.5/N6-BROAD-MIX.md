# N6 broad selfplay + targeted labels

Experimental data preparation on top of the scale100 native selfplay pipeline.
No training or release authority follows from a generated pack.

* Freeze teacher binary, net and search flags first. If N5.1 C_R2 is the teacher,
  existing N5 WDL15 raw labels are **not** interchangeable. Recompute the target
  pool with N5.1 before combining. Native selfplay and UCI teacher executables
  have different hashes; verify search/build configuration equivalence and
  identical network SHA-256. The CLI confirmation is manual, not a proof.
* Run and replay-audit a 3–5M production pilot of the selected soft profile;
  compare its labels and its trained network against the deep baseline. Do not
  confuse raw positions/s with unique accepted training rows/s.
* Mix 85% broad selfplay and 15% targeted labels (or 90/10 in a separate arm),
  sampling without replacement after exact network-key deduplication and
  holdout exclusion. Both original validation splits remain validation;
  validation takes priority over training during dedup. The targeted source
  gets its own game-ID namespace; sources must be genuinely disjoint games,
  not duplicate trajectories with different IDs. Assert this in provenance.
* Targeted rows retain original WDL results, which may be weaker historical
  labels. Prefer a matched score-only pilot and evaluate WDL weight separately.
  Do not normalize the stronger teacher to N3 scores.
* All selected rows are interleaved into bounded mmap shards with a deterministic
  seed. The manifest includes source split counts, hashes, dedup and exclusions.
  A short source pool fails instead of silently recycling records.
* Preserve an external never-trained holdout. The internal validation mix
  contains both source populations and is not the independent blunder test.
* Train H256 then H512 on the exact same pack and sample budget. Compare Q3,
  blunder transitions, independent holdout and time-SPRT, not validation loss
  alone. Try H768 only on the next scale after H512 has demonstrated value.

Example (paths illustrative; run only after CPU is free, teacher provenance
validated and pilot approved):

```powershell
python tools/n6_mix_packs.py --broad D:/bt/broad-pack --targeted D:/bt/target-pack --campaign D:/bt/native-campaign/campaign.json --exclude D:/bt/frozen-holdout.hex --out D:/bt/n6-mix-10m --total 10000000 --percent 15 --seed 6 --same-teacher-confirmed --exclusive-cpu-confirmed
```

| Training rows | Broad 85% | Targeted 15% |
|---:|---:|---:|
| 3,000,000 | 2,550,000 | 450,000 |
| 10,000,000 | 8,500,000 | 1,500,000 |
| 25,000,000 | 21,250,000 | 3,750,000 |
| 50,000,000 | 42,500,000 | 7,500,000 |
| 100,000,000 | 85,000,000 | 15,000,000 |

The 2.25M old targeted pool cannot fill 25M+ at 15%, even before dedup.
Generate diverse new targeted positions as needed. Do not train on the
504/515 evaluation cases or their exact network keys. At 100M 32-byte rows,
training alone is 3.2 GB; input/validation/temporary partitions and checkpoints
need substantially more. The builder checks a conservative disk reserve.

Testing: `tests/test_n6_mix_packs.py` splits a native smoke corpus by game and
checks the 85/15 quota, exact position isolation, game namespace, holdout
exclusion and teacher mismatch rejection. That is a smoke integration test,
not a real full-scale or N5.1 dataset validation.
