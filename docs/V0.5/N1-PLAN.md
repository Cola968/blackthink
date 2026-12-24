# N1 — first own network: plan and pre-registered criteria (written BEFORE any N1 data exists)

Owner decisions of 2026-12-07 (this session): **seeq (`916d339`) is accepted as the V0.4 base**; N1 = about 100,000 filtered positions, H = 128; the owner approves local GPU training on their
RTX 4070 (one GPU process at a time, no cloud GPUs, no cloud cost); afterwards N1 is tested against V0.4 seeq; scale to 1 M positions only if the quality is sufficient; negative results are documented in full.

## What runs where
- **Data generation and N1 training in this cloud VM (CPU).** The cloud session has no GPU and no attached computer (`list_computer_folders` is empty), so Claude cannot start a job on the RTX 4070. At 100 k positions
  a CPU epoch takes seconds (71.7 k positions/s measured at H=128), so N1 does not need the GPU; this is not a way around the approval, it is simply the cheaper route. The GPU is for the 1 M step and beyond:
  the ready-to-run procedure for the owner's PC (one GPU process at a time, explicit `--owner-approved-gpu`) is `docs/V0.5/GPU-RUN.md`.
- Engine for data and for the V0.4 baseline: the frozen accepted `seeq` build, source commit `916d339144f12a8317fc1aa330f6355280ac1936`, binary SHA-256 `8e54ebefa9a13ef5dfa053354aae10ff516c73c79cda9b958c14e70688f9dff7` (bench 5 = 55472).
- Candidate engine: `claude/nnue-v05` (search identical, bench 5 with `EvalFile` empty = 55472) with `EvalFile=<N1>`.

## Data (frozen before training)
Generator `tools/nnue_datagen.py` (parallel driver around Codex's `nnue_data.py`), seed 4242001, 2000 nodes, 8 random opening plies, sample every 4 plies, hash 16 MB, 1 thread per game;
export with the Codex exporter (10 % validation by game, 8 shards, |score| <= 1000 cp, no check, no tactical best move, mate dropped, de-duplicated); pack with `tools/nnue_pack.py` (own labels, no teacher).
Games are added (resumable) until the filtered row count is >= 100,000; the exact number is reported (no trimming). The validation split is never used for anything but model selection reporting.

## Data-quality gate (`tools/nnue_dataqc.py`, report committed)
Pass requires: (D1) pack verifies (checksums, no game and no position in both splits); (D2) no train position equals any position of the opening sets used for strength tests; (D3) labels are sane:
mean game result rises monotonically with the score bin (Spearman >= 0.9 over the bins) and there is no unknown-result row; (D4) piece-count/bucket coverage reported; a bucket with < 500 training rows is flagged as
"weak" (reported, does not fail the gate, because 8 output buckets on 100 k rows cannot all be dense); (D5) duplicates inside train = 0.

## Training protocol (fixed before looking at results)
H = 128, batch 1024, AdamW, cosine learning rate to 1 % of the start, 60 epochs, seed 1, `--wdl-lambda` and `--lr` swept over lr in {1e-3, 3e-3, 1e-2} x lambda in {0.0, 0.25} (6 runs); the run with the lowest
**validation loss** is N1 (all six are reported, including the bad ones). Learning-curve runs with the same recipe on 25 % / 50 % / 100 % of the training rows (hash-sampled shards) decide scaling.

## Export/quantisation gate
(Q1) `nnue_export.py` writes a BTNN file that the engine loads; (Q2) engine == Python integer reference on the 6 check positions (0 mismatches); (Q3) float-vs-quantised error on the validation split:
mean |error| <= 5 cp and max |error| <= 60 cp (values above are reported and fail the gate; they would send us to a smaller clip/regularisation, not to a looser threshold).

## Strength test
N1 vs seeq with `tools/sprt.py`, 3+0.03, `--min-pairs 30`, H0 0 / H1 +10 Elo, <= 400 pairs, `balanced_8ply.txt` (run N1), then replication on `balanced_8ply_confirm.txt` (run N2) if N1 is not a clear loss.
Result is reported as measured (relative Elo, one decimal, 95 % CI), also if N1 is much weaker; a 100 k-position net is expected to be far from the tuned classical evaluation, and no claim of improvement is made without a pass.

## Scaling rule to 1 M positions
Scale (generate 1 M filtered positions, train on the GPU) if all of D1-D5, Q1-Q3 hold **and** the learning curve is still improving: validation loss at 100 k is at least 5 % lower than at 50 k.
The strength result of N1 is reported but is **not** the scaling gate (a net trained on 100 k positions is not expected to win; the question for scaling is whether the pipeline is sound and data-limited).
If a gate fails, the failure is analysed and documented first; no scaling.

## Amendment 1 (2026-12-07, before any N1 data was exported or looked at)
The first generation run (`n1-run`) failed at game index 131 (engine omitted search score at 2000 nodes, `PIPELINE-REVIEW.md` item 10). No row of that run was exported or inspected. Change: the data engine is
**seeq + node-limit fix** (`claude/nnue-v05` search, built to `blackthink-seeq-916d339-nodefix`, SHA-256 `3b1c6c9fa8b6471d5e4a903023466c7a0a129359690ee284266c4be6d00fce34`), seed/nodes/filters unchanged, the whole
run is regenerated (`n1-run2`). Equivalence on games 0-199 (minus 131): byte-identical game content. The baseline for the strength test stays the frozen seeq binary (`8e54ebef...`); the fix cannot influence timed games.

## Amendment 2 (2026-12-07, after export/pack/QC, before any training; nothing here changes the training protocol)
Data set built from `n1-run2` (6,500 games, all played by the patched binary): 109,782 filtered positions (train 99,023 / validation 10,759; 5,785 / 640 games; 8 shards), pack manifest
`71e5701657b80cc5a82572f50f63f11b37b19b01aeb280e8361d74c9e1722e6b`. Full report: `docs/V0.5/n1/dataqc.md` / `.json`. Gate result as pre-registered:
D1 PASS, D2 PASS (0 of 3,178 opening positions in train), D3 PASS (Spearman 1.0 over 10 score bins; no unknown results), D4 PASS (no weak bucket, smallest 5,386 rows), **D5 FAIL: 4 duplicate keys inside train**.
- D5 analysis: the 4 pairs are positions of one game each (games 832, 326, 3244, 3331) with identical piece placement and side to move that differ only in castling rights (Codex's de-duplication key includes
  castling/ep, the BTDATA record and the network do not store them). 4 of 99,023 rows = 0.004 %; no train/validation leak (overlap 0). Effect on N1: none measurable; but the gate is **not passed** and it is
  **not loosened**: because the gates D1-D5 are the scaling condition, no scaling decision can be taken on this pack. Remedy before any larger run (to be pre-registered then): de-duplicate in `nnue_pack.py` on the stored key.
- New finding (not a gate): **every row is white-to-move** (`black to move 0.000`). Cause: 8 random opening plies + `--sample-every 4` samples only even plies. The network is colour-symmetric (side-to-move
  perspective), so a mirrored position is the same input; the training distribution is therefore not biased by this, but it halves the position variety per game and would hide a colour-dependent bug.
  Remedy for the 1 M run: odd `--sample-every` (3 or 5) so both colours appear; N1 keeps the data as generated.

## Amendment 3 (2026-12-07, written AFTER the stage-1 sweep, BEFORE any stage-2 run or any engine/strength measurement)
Stage 1 (the six pre-registered runs, 60 epochs, data = `n1-pack3`) is finished and was looked at. Two defects of the pre-registered protocol showed up; both are corrected here and the correction is stated openly:
1. **The trainer's `val_loss` is not comparable across lambda** (it uses the run's own target, `lambda` mixes in the game result), so "lowest validation loss" is ill-posed across the 2 lambda values. Selection metric from now on:
   **`val_score_mse` = validation MSE of sigmoid(output) against sigmoid(score/400)** (lambda 0 target) at the **final** epoch of the run (the exported checkpoint is always the final one), computed for every run by
   `tools/nnue_evalval.py` (which also prints `val_result_mse` against the game result, for information). The six stage-1 runs are re-scored with it (table in `N1-RESULTS.md`).
2. **All runs overfit**: the trainer's validation loss is lowest after 2-12 epochs and rises afterwards although the learning rate is still decaying (100 k rows vs ~100 k parameters). Stage 2 adds shorter cosine
   schedules for the best stage-1 recipe: **epochs in {8, 15, 25}** at the lr/lambda of the stage-1 winner, seed 1, batch 1024. N1 = the run with the lowest final-epoch `val_score_mse` among all nine runs.
   No other hyper-parameter (width, weight decay, batch size, seeds) is searched; the search is closed after stage 2. The winner is exported once; the net is never re-selected on strength results.
