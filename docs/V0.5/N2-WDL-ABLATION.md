# N2 WDL ablation (2026-12-08)

This is an experiment plan, not a new strength measurement. Local report
supplied by the owner: 1,016,047 filtered positions, 913,178 train and
102,869 validation, 40 epochs / 2,200 steps, 58.5 s on RTX 4070, N2
net SHA-256 9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22.
Reported vs local SEEQ at 1+0.01 / 3+0.03 / 10+0.1: +74.1, +52.5,
+100.0 Elo, each 200 games; 3+0.03 inconclusive SPRT. Local summary
77f92bd not independently available on GitHub at plan time. Do not
merge or add these values to an absolute CCRL scale.

## Experiment
Freeze the *actual* archived N2 config.json, exact BTDATA pack, warm-start
N1 checkpoint, executable and trainer/exporter used by Codex. Run the
existing pack verification and D1-D6 gates first, and check that no data
generation, GPU job, live game or timed test is competing for resources.
Compare lambda (WDL fraction) 0, 0.1, 0.25. All arms share initialization,
seed, batch, epochs, optimizer recipe and equal completed steps. Keep all
results, and compare final checkpoints only (no best-of-different-loss
cherry-pick). The archived N2 best checkpoint may be used as a separate
reference opponent, not a claim that its training step equals the arms.

Use the provided runner on Windows from an isolated worktree:
```powershell
python tools/nnue_wdl_sweep.py --recipe PATH_TO_N2_CONFIG --pack PATH_TO_N2_PACK --init-checkpoint PATH_TO_N1_INIT --engine PATH_TO_N2_EXE --out PATH_TO_NEW_SWEEP --device cuda --owner-approved-gpu
```
This only prepares the plan. Inspect the frozen hashes, steps and commands,
confirm the original trainer/exporter version (use --tools PATH if needed),
and append --execute only after approved GPU time is available. Runs are
sequential. The existing trainer handles checkpoints/resume. The wrapper
checks artifact hashes before skipping completed arms, rejects an altered
plan, and verifies final export hashes and engine cross-check before
marking an arm complete. The wrapper's directory lock is not a system-wide
GPU lease. Do not remove a stale lock until its owner is verified stopped.

The older Windows exporter exports checkpoint.pt (final), not the
best_checkpoint.pt. This is intentional. Its parity check alone is *not*
the full Q3 v2 contract: independently run Q1-Q3 v2 and common-target
validation using the vetted current tools. Score MSE against sigmoid
(deeper own-engine label / 400) and game-result MSE are reported separately;
mixed objective losses cannot rank different WDL fractions. A held-out
position/game set must not overlap training, and WDL-unknown rows must be
reported. No new teacher engines or externally trained weights.

## Strength
After every arm passes data/export gates, quick paired fixed-node games
(5000 per move, use PR #11 harness) and fresh-opening timed screening vs
the same archived N2 reference, equivalent engine and Hash settings.
Report each arm, all failures, W/D/L, opening SHA, time/node control and
95% intervals. Confirm strongest promising arm vs N2 on fresh openings
at 10+0.1 and shorter time control before promotion. A neutral/negative
study does not authorize replacing N2. Do not combine reused openings
or incompatible controls. The initial reported SEEQ gain still needs
independent reproduction and a separate absolute calibration.

Claude owns the PCR/equal-node and hybrid experiments in STRENGTH-PLAN.md;
do not repeat those here. Native C++ generation should follow a profile
of current throughput, then preserve seed/provenance and legal samples.
Scale to 5M after confirming the data recipe, then measure a learning
curve before 10M/20M. No fixed Elo or date promise.

Tests: 7 standard-library tests with simulated trainer/exporter; actual
N2 assets and PyTorch are not in this cloud session. No real training,
GPU use or Elo gain is claimed by this change.
