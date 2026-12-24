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
Nine CPU fixture tests and four adjudication regression tests passed in this cloud environment;
the six ported PR17 PyTorch tests could not run here (Torch unavailable).
GPU throughput and strength of this port have not been measured.
Fix any failed parity/smoke test before proceeding.

    python -m unittest discover -s tests -p test_n4_boost_plan.py -v
    python -m unittest discover -s tests -p test_n4_adjudication.py -v
    python -m unittest discover -s tests -p test_nnue_train_efficiency.py -v

Freeze the core plan (PowerShell example; variables are actual local absolute
paths, not placeholders to pass literally). Screen and confirmation require
separate opening lists with >= max-pairs distinct positions each, no overlap.
Do not recycle openings previously used for tuning in the confirmation set.

    python tools/n4_boost_plan.py --pack "$pack" --quality-report "$quality" --engine "$engine" --v11-engine "$v11engine" --n3-net "$n3net" --n3-checkpoint "$n3checkpoint" --screen-openings "$screen" --confirm-openings "$confirm" --out "$boost" --stage core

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

## 5M pilot before the final pack

The current target is not changed. The 5M pilot requires a real passing 5M
quality-gate.json, hashes of dataqc.json and sanity.json, own labels and verified
shards. It writes under a separate pilot-5m root and cannot pass the final
25M gate. Default training budget: 3 epochs at 5M, 40 at 25M. Run the existing
small CUDA smoke/export parity tests before the pilot. Do not start it during
another GPU job or CPU timing-sensitive workload.

    python tools/n4_boost_plan.py --pack "$pilotpack" --quality-report "$pilotquality" --engine "$engine" --v11-engine "$v11engine" --n3-net "$n3net" --n3-checkpoint "$n3checkpoint" --screen-openings "$screen" --confirm-openings "$confirm" --out "$boost" --stage pilot
    python tools/n4_boost_execute.py --plan "$boost/pilot-5m/pilot/plan.json" --arm A2-mat-h256-scratch --phase train --exclusive-resources
    python tools/n4_boost_execute.py --plan "$boost/pilot-5m/pilot/plan.json" --arm A2-mat-h256-scratch --phase screen --exclusive-resources

Pilot arms are H256 material SCReLU, H256 material Pairwise, H256 material
Factorization, WDL .10 and .25 (same H256 material SCReLU control). The WDL
arms are excluded automatically if either split lacks real known outcomes.
Score-only training (lambda 0) is not evidence that outcome labels are absent.
The separate D1-D6 gates remain mandatory. Three epochs are a pilot budget,
not proof of the best final architecture. If results are inconclusive, expand
the match or training budget in a fresh root; do not mistake a point estimate
for a confirmed winner. Combining factorization, Pairwise and WDL still
requires a direct controlled test; individual effects are not additive.

The fixed-node screen automatically runs a serial NPS benchmark against N3
and the available paired control first. The NPS-only phase is also available
as --phase nps. Each side is run in a fresh UCI process at identical node
budget and hash, with alternating order. Raw paired positions, nodes, UCI
time, wall time, depth, hashes and median speed ratio are recorded in matches.
Evaluation of NPS is separate from fixed-node game strength and actual
real-clock game strength. The local same-binary/same-N3 null smoke ran with
four positions, two repeats and a 1M node budget (16 samples); median NPS
1.709M versus 1.738M, median paired ratio 0.9505. This demonstrates that it
runs, not that it can resolve tiny speed differences on a loaded cloud CPU.

### Baseline bridge

The N4 branch search.cpp differs from codex/v11-frozen-source (deferred legal
generation, TT plumbing and SMP lifecycle). Do not assign the branch-N3
baseline the calibrated V11 2487 Elo without testing. All NNUE comparisons
use the same N4 binary and change only EvalFile, with equal hash/thread
settings. The bridge is a *separate* N3-on-both-binaries NPS and real-clock
match; use the exact calibrated V11 binary and N3 net.

    python tools/n4_boost_execute.py --plan "$boost/pilot-5m/pilot/plan.json" --arm N3-bridge --phase bridge --exclusive-resources

After pilot review, the final 25M pack can be planned for just one measured
pilot configuration, by replacing --stage core with --stage selected
--winner-arm NAME (one of the five pilot arms). This is an explicit operator
selection, not automatic promotion. It rechecks final WDL labels and trains
again on the verified 25M pack, then tests against N3; use fresh independent
confirmation openings for this final campaign. No combining untested arms.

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

## Direct overnight 25M training (priority)

If the verified final pack is ready, do not wait for pilot SPRT, opening lists or V11 bridge. The single-arm launcher `tools/n4_night_train.py` uses H256, BT-A2 king/material buckets, SCReLU, QAT and lambda 0, not an already proven winner. It freezes hashes, audits WDL, runs the existing regression suite and real disposable CUDA QAT smoke training, verifies pack and sanity, and trains/exports with n3_train.py. No automatic promotion. On the local machine coordinate the existing watcher and GPU before launching; never interrupt a valid ongoing job or overlap trainers. If the watcher is already training the desired final arm, let it finish and do not duplicate. If a valid 25M report is missing, let the existing production pipeline complete it; this launcher never fabricates gates or generates data. Use actual absolute paths and a separate output directory.

```powershell
python tools/n4_night_train.py --pack "$pack" --quality-report "$quality" --engine "$engine" --n3-net "$n3net" --out "$overnight" --execute --exclusive-resources
```

Without `--execute` it only freezes the plan; rerun identical arguments for checkpoint resume. The default 40 epochs is a budget, not an ETA. The new two launcher fixture tests and existing thirteen tests pass in the Linux environment; real CUDA smoke and six PyTorch tests must execute on the owner machine. Do not count this commit as a started training run.
