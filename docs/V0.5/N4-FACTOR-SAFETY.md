# Independent N4 factorization / pairwise verification

Base claude/n4-dev at bfd513abba2ebd7c7ed955cda91624b825c908fa. This candidate does not change generator settings, the existing owner GPU campaign, main or Lichess.

* Factorized weights: the pre-fix trainer clipped bucket and shared factor separately, allowing their folded weight to reach 3.96 (1010 after QA quantization). The independent extreme-weight test failed at export with "accumulator overflow bound violated". The fix constrains the effective weight while preserving the original factor and already-legal bucket weights. Both SCReLU and pairwise extremes now export; the QAT grid equals the export grid in the test. This changes training only if the effective weight exceeds the clip.
* Pairwise reference test: random_state allocated 2H output weights for pairwise (which requires H). The actual test failed at tensor copy H32 versus 64. Use the activation-specific expected dimensions and assert them; no engine assertions were removed. The full A2 Python training/export/engine suite passed 7/7 with a freshly compiled AVX2 engine. Eight C++ width/scheme/activation combinations each showed zero incremental-refresh and scalar-AVX2 differences.
* Python format validation: malformed H16 pairwise and A1 pairwise networks were accepted by QNet.check_bounds despite differing from the C++ contract. The new test reproduces it. Enforce A2 and H divisible by 32 on quantization and loading; both invalid cases are now rejected. No valid-format or network inference behavior changes.

Local Python torch 2.15.0+cpu, C++ Release -march=x86-64-v3. Focused factor/format tests 2/2; previous A2 suite 7/7, C++ KB tests passed. CMake registers the new tests and existing A2 suite. No playing-strength gain or GPU speedup is asserted.

**Final verification:** after the Python format change and CMake registration, CTest -R 'nnue_kb$|nnue_kb_train|nnue_factor_bounds' passed all 3/3 targets (52.43 s), including all seven A2 Python tests and both new factor/format regressions.
