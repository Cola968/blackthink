# N4 25M boost (2026-12-09)

Isolated research branch based on claude/n4-dev. No change to the live V5
generator, production watcher, game server, main or the N3 reference.
The planned campaign target remains 25,000,000 verified positions (train +
validation); 5M is an intermediate milestone, not the final dataset.
The extra experiments are separate from the existing milestone automation.

## What is new
- Port PR17's preallocated shard loader (hashes bytes read), skip unused
  classical evaluation for pure NNUE, and reuse the exact seeded CPU
  permutation once per epoch rather than regenerating per batch.
- Corrected SPRT runner with actual threefold/100-halfmove adjudication,
  version-bound state and clock forfeits counted.
- Frozen recipes and commands, own labels only, final campaign marker, D1-D6
  report and exact pack hash, WDL coverage, immutable input hashes, disjoint
  screen/confirmation openings including transpositions.
- Explicit local exclusive-resource requirement, nonblocking inter-process
  lock for this experiment root, nvidia-smi guard, no automatic promotion.
  These do not replace the production lock; coordinate with the existing
  watcher and never take over an active GPU run.
- Existing N4 architecture, QAT and exporter are preserved. No foreign labels,
  Syzygy, opening book or experimental rule50/geometry in these matches.

## Run order
At the final 25M milestone, retrieve this branch into a separate worktree.
Use the same approved final pack, quality-gate.json from 25m-final, N3
checkpoint and BNN, a Release AVX2 engine built from this worktree.
Before any production-size GPU run, run the focused tests below on the actual
Windows Python/Torch environment; also run the existing scalar/AVX2, QAT,
Pairwise and factorization export tests and a tiny CUDA train/export smoke.
The added six CPU fixture tests passed in this cloud environment;
the six ported PR17 PyTorch tests could not run here (Torch unavailable).
GPU throughput and strength of this port have not been measured.
Fix any failed parity/smoke test before proceeding.

    python -m unittest discover -s tests -p test_n4_boost_plan.py -v
    python -m unittest discover -s tests -p test_nnue_train_efficiency.py -v

Freeze the core plan (PowerShell example; variables are actual local absolute
paths, not placeholders to pass literally). Screen and confirmation require
separate opening lists with >= max-pairs distinct positions each, no overlap.
Do not recycle openings previously used for tuning in the confirmation set.

    python tools/n4_boost_plan.py --pack "$pack" --quality-report "$quality" --engine "$engine" --n3-net "$n3net" --n3-checkpoint "$n3checkpoint" --screen-openings "$screen" --confirm-openings "$confirm" --out "$boost" --stage core

Run one arm at a time in a genuinely exclusive resource window (bot paused,
no other GPU trainer, no competing timing-sensitive CPU jobs). First train
A2-widen as a quick reference in terms of risk, then the scratch controls and
H256/material arms. The default 40 epochs is a budget, not an ETA: 25M x 40
is roughly a billion positions before the train/validation split. Measure
actual throughput and budget any further experiments accordingly.

    python tools/n4_boost_execute.py --plan "$boost/core/plan.json" --arm A2-widen --phase train --exclusive-resources
    python tools/n4_boost_execute.py --plan "$boost/core/plan.json" --arm A2-widen --phase screen --exclusive-resources
    python tools/n4_boost_execute.py --plan "$boost/core/plan.json" --arm A2-widen --phase confirm --exclusive-resources

For later arms, substitute names from the plan. Train listed references first.
For further stages, regenerate the planning command with --stage features,
wdl, seeds or width, keeping all other options identical in the same output
root, so completed hash-verified controls can be reused. If changing recipe
budget or pack, use a new output root. WDL is allowed only if both splits
actually have known game outcomes; if score-only, do not invent outcomes.
Record the known fraction. Lambda 0 remains the control; .10/.25 are experiments.

| Stage | Controlled comparison |
|---|---|
| core | N3 vs A2-widen; A1 scratch vs A2 king buckets; H128 vs H256; material buckets |
| features | H256 material SCReLU vs Pairwise and folded Factorization |
| wdl | same H256 material control, lambda 0 vs .10 vs .25 |
| seeds | same H256 material recipe, seeds 2/3/5 |
| width | H256 vs H512, same non-material output scheme |

Every arm exports through n3_train.py and is compared to N3 and its available
paired control. Fixed-node screen is not a promotion criterion. After an
inconclusive completed screen or accepted H1, real-clock SPRT is allowed.
H0 or forfeits in screening blocks that match's confirmation. Accepted
H1 and zero candidate forfeits at real time are necessary but not alone
sufficient: compare survivors head-to-head, then recalibrate against an
independent reference pool. No rating is claimed until measured.
Compare validation curves, NPS, eval fidelity and tactical/endgame holdouts,
but never select a net solely by validation loss.

## Deferred
Threat/Pawn-pair inputs change the feature contract; keep them on N5 research,
not in the already-generated N4 labels. Adaptive teacher node budgets and
opening-diverse self-play are the next data generation experiment, with frozen
high-node label audit and independent holdout. Do not mix with this 25M pack.
Do not apply blind board mirroring: BTDATA1 omits castling/EP/history, so
equivalence must first be established in the encoder/export contract.
