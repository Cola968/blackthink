# N6 H512 25M: safe overnight resume

Snapshot: 2026-12-13 22:41 Europe/Berlin  
Branch: `codex/n6-h512-25m-acceptance`  
Inspection was read-only. No campaign process, data, lock, pack, or training output was changed.

## Live campaign

- `chain25m.sh` orders datagen → 512-game replay → pack → H512 CUDA training → Q3 export. Each stage exits the chain on error. Datagen uses 16 workers.
- At the snapshot, 16 `bt_selfplay` processes were visible; `owner.lock` existed, and `chain25m.log` was advancing. Latest observed row: train 9,139,565; validation 1,014,716; 126,976 games; 7 unfinished; 715.88 raw train rows/s. This is roughly 35.2% of the 26M raw train-row target; it is not an ETA for replay, packing, training, or export.
- Two bash processes (PIDs 10764 and 19372) started at 21:04:34, immediately around the progressing run. Windows denied access to their command lines/parents, so direct PID-to-script attribution is not proven. Do not terminate them.
- No 25M pack, H512 run directory/checkpoint, Q3 network, or Q3 report existed yet. No downstream stage had started.
- CPU ownership remains with Claude. Codex started no compute-intensive work.

## Reporting monitor

Claude’s existing monitor is working. Branch `claude/n51-night`, commit `8ec657a8e971adaedd28d9a337d3a21607948109`, updated `docs/V0.5/N6-CAMPAIGN-STATUS.md` at 22:36:48 Europe/Berlin. No additional monitor was started. The runner itself does not push status; the existing monitor is the reporting path.

## Storage and power

- C: 23.4 GiB free; D: 528.1 GiB free at inspection. Active campaign paths are on C:. Do not move active files. Data/pack stages have reserve checks; recheck free space before packing/training.
- Balanced power plan: AC standby 0 seconds and AC hibernate 0 seconds (both disabled). DC standby is 600 seconds. No power settings were changed.
- No lock was removed. `owner.lock` has no owner PID/lease metadata; age alone cannot prove its owner inactive.

## Resume safely by phase

Do not restart or modify the live chain. Use this sequence only after the current phase has ended and Claude has handed off ownership.

1. **Datagen:** Resume from validated committed `chunk-*` receipts with the exact existing campaign config and teacher hashes. The generator ignores incomplete `.attempt-*` directories and schedules missing chunk IDs. Obtain positive owner-inactive evidence before any lock recovery; never remove `owner.lock` by age.
2. **Replay:** Run only after datagen completion and explicit CPU handoff. Preserve the existing replay outputs and inspect their provenance before rerunning.
3. **Pack:** The current 25M target `pilots/teacher-.../broad-25m-try1` was absent at this snapshot. If it exists on resume, do not call pack blindly: inspect the manifest, source/config hashes, train/validation counts, holdout/exclusion hash, duplicates/exclusions, record size, each shard's row count/size, and SHA-256. Reuse an exact valid pack and skip packing. If invalid, preserve it and select a new unique sibling output directory after handoff. The packer refuses an existing output path and publishes a complete temp-built pack by rename.
4. **Training:** Before resuming, compare the trainer config with the exact pack manifest SHA, device type `cuda`, Torch version, and all hyperparameters. Reuse a checkpoint only if these match. Checkpoints are atomically replaced and fsynced every 1,000 steps and at epoch boundaries. Use a new run directory on any mismatch; preserve old checkpoints. The command uses `--device cuda --owner-approved-gpu` and is expected to fail closed rather than fall back to CPU.
5. **Q3/export:** Before any export retry, hash and inspect existing network/report outputs and verify their checkpoint, pack-manifest, and engine provenance. The exporter writes requested paths directly; if provenance is missing or different, keep existing files and use fresh unique output names.

The outer chain is not phase-resume-safe: it exits on errors, and a full rerun may collide with an existing pack directory before reaching a resumable trainer. Do not edit the live script. Resume manually from the last verified phase only after handoff.

## Earlier artifacts

A separate `broad-rawtarget-5000000` pack exists, but this session was denied access to its manifest/shards. Its hashes are therefore unverified here. It is not the 25M output; do not assume it is reusable or overwrite/move it.

## Handoff state

This is an operational snapshot, not completion. Datagen is still active; replay, pack, H512 training, Q3, and final hashes remain pending. CPU is not released to Codex. After the whole chain completes, Claude should provide a timestamped handoff with phase logs, pack/train/export hashes, QC/parity results, remaining free space, and explicit CPU release.
