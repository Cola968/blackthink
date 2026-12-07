# Independent N1 selection review (2026-12-07)

Reviewed source: `a0700a878a4e753ade23b7d69c19833d2a7b0e85`.
No changes to the engine, training plan, frozen SEEQ baseline, or live jobs.

## Finding: validation losses across different lambda values are not directly comparable

The pre-registered N1 plan selects the lowest validation loss across six runs
with lambda=0 and lambda=0.25. In `nnue_train.py`, the training and validation
targets both depend on lambda: target = (1-lambda)*sigmoid(score/400)+lambda*WDL.
Consequently, the six loss values measure different objectives. For example,
a +400 cp winning record has targets 0.7311 and 0.7983 respectively.
A prediction of 0.7311 has zero loss at lambda=0, but nonzero loss at lambda=0.25.
A prediction of 0.7983 has the reverse behavior. Raw loss ranking is not a
common quality measure. It does not imply that a run with a small raw loss
has better playing strength.

Keep the pre-registered result unchanged and report a separate cross-check.
Before any results are seen, use the same frozen validation pack and common
target (0.75*sigmoid(score_cp/400)+0.25*WDL) for every exported contender.
Report the pure score-target loss and WDL Brier score separately, plus
centipawn MAE. These are diagnostic scores, not playing-strength evidence.
If a different contender wins the diagnostic, record the disagreement and
pre-register a separate direct match rather than retrospectively changing
the N1 or scaling rules. Quantization and all existing data gates still apply.

## Tool

```sh
# After the original pack's full verify and all candidate exports:
python tools/nnue_compare.py --pack data/pack1 --net nets/a.bnn --net nets/b.bnn
python -m unittest discover -s tests -p test_nnue_compare.py -v
```

Repeat --net for all six candidates. The tool needs only NumPy, streams
validation data, validates the validation shard hashes and the BTNN header,
payload checksum and overflow limits, and records the validation manifest
and network hashes. Comparisons use actual quantized inference, not the
unquantized checkpoint. When evaluating a scaling curve, always use the
same frozen validation pack across all data volumes. The training-pack hash
is exposed for provenance; this does not prove that separate packs are
leakage-free. Run the original full dataset/pack checks first. Do not use
fresh match openings or test outcomes to choose hyperparameters.

## Additional scaling concern (not changed here)

The current trainer constructs a full CPU randperm of the training split
inside **every** minibatch, even though its seed is fixed for the epoch.
This repeats identical work. For one million rows and batch 1024, that is
roughly 976 million shuffled indices per epoch, rather than one million.
Cache the permutation for the active epoch, reconstruct it once after
resume, and demonstrate bit-identical CPU checkpoint/resume before adopting
that isolated performance patch. CUDA determinism and speed need independent
measurement. N1 may proceed on the existing implementation.

## Evidence and limits

Four synthetic unit tests pass in the independent Linux NumPy environment:
common-target ranking and numerical oracle, feature orientation, corrupted
BTNN rejection and corrupted validation shard rejection. No real N1 net was
available for testing. No GPU allocated, no Elo measured, no release claimed.
