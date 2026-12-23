# Persistent NMP sparse independent counterexample gate (isolated)
These three finite mate proofs are frozen from original Dot independent oracle seed 2026122351. Every legal defender move allows an immediate mate, whereas hypothetical null does not allow immediate mate. This is a bounded tempo-sensitive proof, not a complete tablebase WDL proof. The C++ regression checks actual false-cutoff correction and state restoration on targeted internal null-window probe, while preserving full-window root mate proof in all three modes.
- Add tests/test_nmp_sparse_regression.cpp, tests/test_nmp_sparse_oracle.py, tests/nmp_sparse_oracle.json to isolated NMP research branch only.
- CMakeLists.txt is pinned original MAX blob 23b1c2e92763017c95096ca9adac6c50c0b3ca91 plus append-only opt-in gate. Feature default remains OFF; CTest registration opt-in `BT_ENABLE_NMP_ORACLE_TESTS=ON`, no effect on existing pipeline by default. No production source changes. If future baseline legitimately fixes counterexample without candidate, explicit test re-audit required rather than silent change.
- Direct C++ build/run verified 9/9 mode-fixtures, Python-chess independent proof 3/3. CMake runtime not available on Dot; CTest integration prepared, not executed.
- On approved isolated branch with CMake and python-chess available:
```bash
cmake -S . -B /tmp/bt-oracle -DCMAKE_BUILD_TYPE=Release -DBT_ENABLE_RESOURCE_TESTS=OFF -DBT_ENABLE_NMP_ORACLE_TESTS=ON -DBT_PYTHON=/path/to/python
cmake --build /tmp/bt-oracle --target test_nmp_sparse_regression -j2
ctest --test-dir /tmp/bt-oracle -R '^(nmp_sparse_regression|nmp_sparse_oracle_proof)$' --output-on-failure
```
No training, no weights, no main modifications. No broad Elo claim. Full original oracle and proof evidence retained locally.
