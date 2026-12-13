# N6 pilot: active, teacher-exact widening (2026-12-13)

Concrete training alternative, not a proven fix for the blunder rate.
The earlier zero-output widening preserves the teacher evaluation but
new feature-transform weights have zero gradient on the first update.
This is by design, not an engine correctness bug; how long specialization
takes and whether this contributed to B0's result remain unknown.

The active-pair method copies learned feature columns and biases into
pairs, then gives them opposite nonzero output weights (+/-4/64 by
default). Each pair cancels exactly at initialization; the old columns
and outputs are untouched. For nonsaturated activations and nonzero
loss residual, the two feature columns receive opposite gradients
immediately. They can specialize without perturbing the teacher's
initial evaluation. Only a trained-net test can establish a benefit.

Initialize directly from the actual pinned teacher .bnn, not an unrelated
WDL15 float checkpoint. The integer weights convert to float32 on the
existing QAT grids; every value must round-trip exactly or conversion
fails. Optimizer is fresh; no stale training state. Original output bucket
scheme retained. Works for H256/H512/H768/H1024, increasing in multiples
of 16. No architecture rewrite, no new search options.

## Evidence
- Three NumPy unit tests, including exact integer sums for six widths,
  float32 quantization-grid roundtrip, analytic opposite gradients and
  invalid width rejection.
- Native scalar and AVX2 engine parity on 1,019 positions with randomized
  make/unmake: 33,521 checks for H512->H768, and 33,521 for H512->H1024,
  zero deviations, using the existing synthetic BT-A2 H512 fixture.
- Launcher recipe and manifest/teacher pin test passed (mocked pack).
- PyTorch/CUDA not available in this sandbox. Real gradient/QAT training,
  export and playing-strength tests have NOT been run. No claim that this
  method solves the known blunders or that H512 is stronger.

## Actual 5M launch
Wait until the existing finish-pilot chain emits DATA-READY.json for the
exact 4.25M broad + 750k targeted pack and local CPU/GPU ownership is free.
The new launcher checks the actual 5M receipt, shard hashes, frozen
teacher network, engine, and existing architecture. It trains one H512
candidate for three epochs, exports and checks Q3. Default score-only
loss; optional --wdl 0.15 --fresh-wdl-confirmed only if both sources
really have current teacher game results. --resident is optional on
the RTX 4070; the existing trainer checks free VRAM and refuses fallback.

Dry run first, then append --execute with actual local exclusive CPU
confirmation and already authorized GPU use:

```
python tools/n6_train_active_pilot.py --ready PATH/DATA-READY.json --teacher PATH/ACTUAL_C_R2.bnn --teacher-sha ACTUAL_SHA --engine PATH/n6.exe --engine-sha ACTUAL_SHA --out PATH/N6-H512-5M-active --hidden 512 --epochs 3 --resident --exclusive-cpu-confirmed --owner-approved-gpu
```

The launch is separate from ongoing datagen; never modify its root or
teacher. Compare the candidate against the actual frozen N5.1 package
with identical options on dev 504, then time match and audited independent
holdout as previously agreed. Use the existing severity audit on stored
reports, without duplicate Stockfish searches. If it does not improve
quality or retain strength, do not release; retain old teacher.
This is an experimental training recipe, not automatic promotion.
