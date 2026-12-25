# BT-A-016 – exact affine research output control (not an engine-strength candidate)

**Research-only. No matches, training, data generation, BNN export, Main/Champion change or additional transfer.** Follows A014: applying scale to quantized BNN weights caused ~10 cp MAE and up to 63 cp residual vs ideal affine score. To separate that effect from a pure affine transformation, this patch adds a small compile-time research guard only in `src/nnue.cpp`'s existing `finalize`, on the untruncated dense numerator. Every evaluation still uses the original actual weights. No option changes/transposition-table switching; each mode is a separate build, never a live setting. The default/undefined mode compiles the original exact code. Use only a separate Research build and direct NNUE (Hybrid OFF, no residual model); no deployment or games from this diagnostic.

Base MAX-A2 `39f631be163c849088ffe4aa9b77fdf59b7fd0fe`, exact `src/nnue.cpp` SHA `382b1337279250241d0f28ed111196a8b98bd60dc90c10374db898dc58b152ba`. `nnue-affine-research.patch` private SHA e961c428354372817bbcaa328adea0f69783e72930b7a9be8b62697cc137ffad. No other source changes. The fixed modes correspond exactly to A005 requests:

| compile macro `BT_RESEARCH_AFFINE_MODE` | factor | STM offset cp | purpose |
|--|--:|--:|--|
| undefined / 0 |1|0| baseline original bytes/code |
|1|0.9334|-23.9| B500 inverse affine |
|2|1.0713|+25.6| Gen13 forward affine |
|3|1|+25.6| Gen13 offset-only |

`(K*T*SCALE + O*D)/(10000*D)` where `T` is untruncated original dense sum including bias, `D=255²×64`, exact rational constants in units of 1/10000, truncation toward zero then original ±20000 clip. It **does not** apply `k*integerCp+o` after truncation: that would add a 0–1 cp difference on the tested existing technical cohort. Validated loader H/weight bound + int32 bias gives static overflow proof; invalid compile mode rejects. No quantized BNN re-rounding needed. Not a general user-facing option.

## Actual tests: all passed
- 5,632/5,632 exact C++ scalar/AVX2/Python Fraction comparisons (four real BNN identity legs, four planned affine legs, each same 704 pre-existing technical FENs). For all four identity legs **byte-identical full TSV** to prior pinned baseline. All three source BNN hashes unchanged; N7A used identity only. Pretrunc-vs-postinteger affine difference on affine legs 0.483/0.489/0.543/0.489 cp average, max 1 cp each. This is purely the choice of where to truncate, not weight-rounding noise or Elo.
- 3,072/3,072 synthetic edge comparisons scalar/AVX2/dispatch vs independent `__int128` rational oracle, incl ±128 weights, int32 extreme bias, H=16/32/256/512, saturation and negative sign, both output clip boundaries. Compile-invalid mode rejected.
- OFF object unstripped differing file symbol only (`nnue.cpp` vs `nnue.candidate.cpp`), `objcopy --strip-debug` **byte identical**, identical disassembled instructions/relocations and normalized symbol table. No speed proof needed/claimed.
- 7/7 existing engine regressions and 24/24 deterministic *OFF-vs-original* search technical fixtures, 5k actual nodes each (120k per arm), full iteration/final / PV / legal move parity + both sides `DiagVerifyAcc` zero mismatches. **No nonidentity search or match launched.**

Reproduce in the existing authorized local audit layout: `bash build.sh > BUILD.log 2>&1`, `PYTHONPATH=../../gen17-night/deps python -u run.py > RUN.log 2>&1`, `bash verify_object.sh`. All only build or read local already-present authorized fixtures/nets. `prepare.py` verifies pinned source bytes; builds store local per-mode objects, static test binaries, and ONLY OFF search executable. The genuine BNNs, FENs, raw search and per-row outputs remain on the authorized Dot computer; their receipts are in REPORT.json. No transfer or access requirement has been changed. Initial run lacked system chess module; existing project-local dependency resolved without install. No signoff for an actual affine match: wait for Claude A005 and real stop evidence; if A005 inconclusive, this exact diagnostic is available to isolate rounding confound, subject to owner constraints and separate actual prespecified independent test. No duplicate A005 match or perturbation of NodeTM.
