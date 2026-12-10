# N4 rapid-generation programme, December 10, 2026

Independent implementation inspired by the documented iterative workflow of Fable 5.2, not its source, weights or labels: https://github.com/stevemaughan/fable-5.2-chess-24hrs/blob/main/docs/progress.md

The completed 25M N3-labelled pack remains valuable. No active production campaign, live bot, supervisor, data, or main branch was modified. Do not start a parallel GPU trainer or generator. This branch is a candidate based on research/n4-25m-boost and includes the tested V6 processing changes.

## Fast stages

- Use the existing pilot A–E plan/results, not a new random architecture. The accepted arm needs correct Q3/engine checks, a complete fixed-node screen without H0, and H1 at 10+0.1 against N3 with no forfeits. Do not mistake pilot training completion for promotion.
- Train the winner on the already finished 25M pack after D1–D6 and N3-sanity. The rapid continuation recipe defaults to 6 epochs, LR 1e-4, preserving hidden width, King/Material buckets, activation, factorization, QAT and WDL policy. This is a conservative starting experiment, not a claimed optimum. Train in a fresh directory, warm-start model weights, reset optimizer and schedule. If necessary, compare 3/6/10 epochs and other learning rates on fixed data.
- The rapid runner refuses a changed engine, pack manifest, checkpoint, recipe, test code, opening suites, and stale match state. It requires fresh independent opening sets disjoint from earlier tested final opening positions, plus an exact no-overlap check of every traversed test opening position against both dataset splits.
- After export, a 1,000-row held-out sample must match the C++ integer inference exactly. The new exporter batches all UCI eval commands in a single process, measures float vs integer RMSE/MAE/p99/max and correlation, and reports accumulator clipping rates. Mandatory Q3 fidelity and applicable PTQ/DMG failures stop completion. Smaller temporary tensor batches reduce peak RAM; do not assume faster Torch throughput before measurement.
- After fixed-node and real-time SPRTs, only a confirmed H1 at 10+0.1 (zero forfeits) creates teacher-admitted.json. No syzygy, book or search changes are introduced by this tool. No automatic bot promotion. On rejection or inconclusive result, keep incumbent.
- next-generation verifies the admitted teacher again and binds new native/engine/network hashes, parameters, fresh seed and a separate campaign directory. Supply all previous campaign configs; ensure the native binary is built from the same verified source as the UCI engine. No reusing or appending to the old campaign. Only run with explicit exclusive owner-local resource window.
- New direct pack tool replays each game exactly, emits 32-byte records directly from the validated board rather than intermediate JSONL position rows; exact disk-backed dedup in original game/shard order and validation priority, raw-game SHA256 provenance sidecar. Retains raw game source and full independent pack QC. This is fused Python postprocessing of native games, NOT a C++ native search writer or a proven 12–20M positions/hour generator.

## Actual tests

Linux CPU; one timing run per comparison. No RTX 4070, no Torch runtime installed here.
- 600 synthetic legal random-play games (4,852 packed records with artificial fixture scores): older boost export+pack 4.5753 s vs fused 2.3087 s = 1.98x; V6 export+pack 1.1931 s vs fused 0.6823 s = 1.75x; four workers, every shard hash, row count and dedup counter equal. Timing includes existing source validation; neither measurement includes self-play. Small fixtures are not a production throughput predictor.
- 32 actual V11 + verified N3 self-play games, 500 sampled / 200 other nodes, 48-ply cap, 326 packed positions: identical binary shard hashes and dedup counts vs V6. Unfinished games allowed only for this fixture; not training data.
- 1,000 real V11/N3 C++ eval calls in 0.0359s in one process. Forty individual process invocations in 0.7334s; their scores match the batched first forty exactly. This is a UCI process-overhead measurement, not end-to-end float-vs-quantised or GPU throughput.
- 19 offline tests passed; one optional full self-play test skipped (no exact build source commit available). No completed GPU warm-start or real SPRT from this branch. Existing QAT export path compiled as Python syntax; full float-vs-C++ audit needs owner-local actual checkpoint and Torch.

## Owner-PC commands

For the initial 25M run, do not stop the current supervisor. For a separate, accepted pilot winner and new/complete pack, after release of exclusive resources:
```powershell
python tools/n4_rapid_cycle.py prepare --parent-plan $pilotPlan --parent-arm $winningArm --pack $newPack --qc $qcJson --engine $sameEngine --screen-openings $freshScreen --confirm-openings $freshConfirm --out $round --name N4a --epochs 6
python tools/n4_rapid_cycle.py execute --plan "$round/plan.json" --exclusive-resources
```
Only if teacher-admitted.json exists and validates, plan/start the next campaign. Include every prior campaign config (repeat flag as needed), allocate a unique seed and a new output directory; freeze node caps from accepted generation experiments, not from unmeasured guesses:
```powershell
python tools/n4_rapid_cycle.py next-generation --plan "$round/plan.json" --native $sameSourceNative --out $newCampaign --previous-config $previousConfig --source-commit $exactSha --seed $newSeed --games $games --workers 8 --nodes 4000 --fast-nodes $approvedFastNodes --execute --exclusive-resources
python tools/nnue_direct_pack.py --source $immutableCompletedSnapshot --out $newPack --exclude-openings $allEvaluationOpenings --workers 4
python tools/nnue_dataqc.py --pack $newPack --out $qcPrefix --bucket-diagnostics
```
Only test the direct pack on immutable snapshots. Run full V5/V6/direct parity and representative isolated 8/12/16-worker throughput tests on the Ryzen before promotion. Source sidecar and hashes must pass; no changing the existing data formation contract.

SPSA: use Claude's existing tuner and already measured search candidates, not a second concurrent CPU test chain. First accept speed-build on unchanged N3, establish a compatible N4 reference, then jointly tune the existing search parameter family (LMR/RFP/futility/history etc.) on fresh training openings. Validate tuned values against defaults at equal nodes and on disjoint 10+0.1 games. Adaptive-node generation and WDL experiments remain measured ablations, not defaults. No Elo or production rate assumed.

## Replay for the next accepted teacher generation

For subsequent final/rapid parent rounds, blend 20–30% of the accepted parent's
training pack with new teacher data; the first pilot-to-full-data experiment is
exempt. Start with 25% replay and 75% fresh **training rows**. This is a hypothesis
to test, not a measured Elo gain. Both source packs must pass independently;
new teacher labels take precedence for overlapping positions. The mixer preserves
label bytes, remaps old campaign game IDs, discards from validation every position
previously in the parent's train split, and retains exact source and sample metadata.
It does not read or write the live campaign, run the GPU, or change main.

```powershell
python tools/nnue_replay_mix.py --old $parentPack --old-qc $parentQC --new $newPack --new-qc $newQC --out $mixedPack --fraction 0.25 --seed 2
python tools/nnue_dataqc.py --pack $mixedPack --out $mixedQC --bucket-diagnostics
```

Include the independent opening exclusions/QC arguments for the owner's actual
test suites. A fresh complete D1–D6 report and N3-sanity are still mandatory:
the mixer never fabricates a QC pass. Use the resulting mix for rapid prepare.
The initial 6-epoch LR remains 1e-4; optionally compare 2.5e-4 against this
control if the parent scratch LR was 1e-3. Choose by equal-time strength,
not just validation loss or NPS. The mixing operation needs RAM for both packs;
test throughput/RAM on the 5700X before use. No new GPU/NPS/Elo results claimed.
