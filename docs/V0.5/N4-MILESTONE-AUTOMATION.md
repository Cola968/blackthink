# N4 local milestone pipeline

Status as of 2026-12-09. This automation is bound to the existing production run; it does not regenerate, rename, or modify its raw game records.

The per-user Windows logon task `Blackthink-N4-Milestone-Pipeline` is installed and was observed running after launch. No training has started yet because the verified 5M-position pack gate has not been reached.

## Frozen production inputs

- Generator/source commit: `f2ac4c071718cf65f2e0eecb531b11c3fb6c11de`.
- Campaign configuration hash and raw-data provenance are retained in the production root.
- Engine SHA-256: `04a4584a62f415fb2114e2425e919e9454b31aceaef2017fa6d8858e92ccfdc8`.
- Native self-play SHA-256: `d77976e381abcffc7442580b56778ed09decf0d98402802f2c3dcb991db30090`.
- N3 teacher SHA-256: `ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e`.
- Labels remain from Blackthink N3 only. No external weights or labels are used.
- The observed complete-game prefix was 121,060 when the automation config was first checked; the 5M gate is estimated at 253,081 games and is confirmed from the packed unique-row count before training.

## Restart and quality behavior

`tools/n4_milestone_pipeline.py` watches completed statistic files with the Windows directory notification API and reconciles the contiguous game prefix after restart or notification overflow. It creates immutable hardlink snapshots of completed source records. Only derived export/pack outputs may be rebuilt after a failed verifier. Production raw records remain untouched.

At 5M, 10M, 15M, 20M, and 25M packed unique positions, the pipeline verifies the dataset and pack, runs D1–D6 plus N3 sanity, and writes hash-bound quality reports before training. The 25M gate reuses the completed production pack and its passing D1–D6 report.

Training is serialized through the architecture pilot's OS lock and uses one GPU process. The first recipe is the N3-to-A2 H128 warmstart; the remaining recipes include the alternate warmstart rate, A1 control, king buckets, material buckets, H256, and H512. Each exported network must pass the Q3 engine cross-check. A candidate is eligible to become the next warmstart only when both the fixed-node and time-control SPRTs accept H1; among eligible, architecture-compatible H128 candidates the lowest held-out loss is selected. Otherwise the existing teacher remains in use. State, logs, checkpoints, SPRT JSONL, and PGNs are stored below the local campaign root.

GPU contention causes the training arm to wait and retry; it does not start a second training process. D1–D6 failure stops promotion. All stage inputs are hash-bound, and interrupted exports, training runs, and SPRTs are resumed or rebuilt from their verified source.

## Measurements and remaining work

Previously measured profiling found 97.997% of game time in the native search and 1,015 games/minute on the production setup. Therefore this pipeline prioritizes search-node throughput and training quality; the Python exporter is not replaced absent proof of byte-identical filtering and D1–D6 equivalence.

The 8/12/16-worker and TT-size sweep, equal-time 2k/3k/4k/5k-node comparison, early-adjudication label audit, strength calibration against external references, and Lichess release remain separate acceptance work. None is claimed complete by this automation file. They must use isolated experiment roots and preserve the active production dataset and current Lichess binary until their own gates pass.
