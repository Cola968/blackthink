# N6 standard-development handoff — 2026-12-13

Owner: Claude handles the current H512 pilot, data generation and training. Codex handles the later quality/strength acceptance, engine integration and external calibration. This document follows the latest user direction and supersedes conflicting older 5M targeted/spike-profile plans for the next campaign. No changes to main, release, or Lichess activation.

## Current pilot and resource custody

- Claude's Windows build branch is `claude/n6-pilot5-winbuild`, current head observed at `dcafba68ada8903c9179a981c0e40af23c80a49f` (Windows C++20 shared_ptr::unique build fix).
- The user states H512 pilot training is running. Codex has not interrupted it, started any build/search/SPRT, or attempted to free CPU/GPU.
- The local Codex handoff manifest is `_n51-live-package-prep/N6-5M-HANDOFF.json`, still `status=waiting_for_claude`, `cpu_release_confirmed=false`; the idle watcher is waiting at PID recorded in `_n51-live-package-prep/watcher.pid`. Claude must populate exact paths, hashes, commands and set `cpu_release_confirmed=true` after the pilot is done. Until then Codex starts no CPU-heavy work.
- No current pilot loss/step count, percentage, throughput or ETA is claimed without Claude's durable training log/checkpoint.

## H512 pilot gates Codex will run, serially after handoff

1. Reuse final checkpoint and matching pack for Q3 export; verify exported NNUE against production inference.
2. Score the complete frozen 504 suite at both 25,000 nodes and 12 ms using an independent Stockfish judge. Target: at most 8 gross errors in each budget.
3. Audit exact packed train/validation keys against all 515 holdout keys and all 504 test positions before opening the holdout; the current prospective 515 manifest says `training_overlap_verified=false`.
4. Score the independent holdout only after the exclusion audit passes. Report rescued, newly introduced and remaining blunders separately.
5. Run one paired SPRT against the frozen N5.1 reference, using pre-registered settings and raw games/PGN. Inconclusive is not a pass.
6. Run external calibrated-strength preparation only with verified opponent versions/licenses and dated ratings. Report relative engine SPRTs separately from CCRL-calibrated estimates.

No extra recovery training is planned if the pilot misses 8/504. Preserve its artifacts and proceed with the standard data scaling after the pilot gate.

## Next data campaign — standard recipe only

After the pilot is closed, Claude owns a resumable campaign for 25 million **unique** training positions, with possible expansion to 50 million only after measured value:

- Own teacher and verified binary/net hashes; own selfplay with randomized openings.
- Initial search budget 8,000–10,000 nodes per sampled position.
- Existing validated quiet-position filters; train/validation split by complete game.
- Exact exclusion of the 504 suite and frozen holdout keys; no category quota, targeted-blunder pool, special spike profile or external labels.
- Immutable chunk receipts, SHA-256, disk reserve, durable checkpoints and resume; retain all already valid rows.
- Record raw games, accepted unique rows, dedup/exclusion counts, actual rows/sec, GPU/CPU utilization and ETA from measured throughput.
- No parallel Codex search/benchmark while Claude owns generation or CUDA training.

Train BT-A2 H512 from scratch using the agreed standard MSE objective on transformed evaluation/WDL labels, 75% search evaluation / 25% game result, native score scale, mmap data loading, QAT and production Q3 export. Do not start H768/H1024 or alternate architecture/loss work.

## Search work after network selection

Codex will take the strongest confirmed network, then test one already implemented mechanism at a time: Correction History, Singular Extensions, Continuation History, Threat Awareness, IIR, then other existing candidates. No bundled patch and no SPRT during Claude's workload.

For live-game throughput qualification, first measure four concurrent single-thread games; evaluate 6/8 only afterward at stable measured aggregate throughput. No bot deployment without explicit owner approval.

## Frozen N5.1 reference

Read-only local reference: `_references/N5.1-C_R2-449H1-2026-12-13`. It includes binary, C_R2, UCI/Syzygy config, hashes, raw SPRT state/PGN and caveats. H1 result was +12.8 Elo (95% CI −2.4..+28.0) over 449 pairs versus bb33250+WDL15. The UCI id still says Blackthink 0.4; a separately rebuilt N5.1 display identity is required before any release, with new hashes and gates. Its custom Syzygy hook is root-only.

## Status at handoff

- H512 pilot: user-reported running; no durable completion manifest seen yet.
- Codex tests/SPRTs: not started; no CPU/GPU competition.
- N5.1 reference: copied to a separate read-only folder; files have read-only attributes and SHA-256 manifest.
- Main, tags, live Lichess and CCRL submission: untouched.
