# N6 error severity audit (2026-12-13)

Read-only extension of the existing paired 504/515 report. Neither a new
training set nor a new Stockfish run. No Windows process changes.

A lower gross-error count may hide a catastrophic new regression, for
example rescuing a 160cp loss while introducing a 600cp loss elsewhere.
This tool audits actual stored move losses, in each budget separately:
- 100, 150, 300, 500cp thresholds with old/new/rescued/new errors;
- winning to nonwinning, nonlosing to losing, winning to losing score
  crossings (CP proxies, not calibrated WDL probabilities);
- median, p90, p95, worst and capped mean loss, per-arm, with already-lost
  positions kept separate rather than silently removed;
- all new or substantially worsened gross errors, their FEN and moves;
- category severity and no-completed-PV counts;
- validates counts, distinct positions, budget pairing, and report hashes.
It does not prove a reduction in live-game blunders or absolute Elo.
The existing independent holdout provenance audit and time-SPRT remain
mandatory. Never select/train on the held-out suite.

```
python tools/n6_error_audit.py --report PATH/n6-dev.json --candidate N6_H512_5M --out PATH/n6-severity.json
```

Use the actual candidate key. Older reports with missing row-level data
or inconsistent counts cannot be audited with this tool; do not infer
severity. Store output separately, never replace the frozen report.
Five synthetic unit tests passed, including equal gross counts with
one new 600cp error, already-lost positions, a worsened existing gross
error, bad inputs and full report consistency. No production N6 scores.

## Current decision
As of the 18:48 local campaign monitor: 5,007,687 raw train rows,
4,873,840 unique train rows; broad pack complete in quarantine. 750k
targeted source, training/export and new independent tests still pending.
Do not start a parallel test or overwrite the teacher. Existing
finish-pilot flow must make the 85/15 mix, then GPU training/export,
then CPU acceptance. No claim that H512 or Scout improves playing
strength based on these code tests.
