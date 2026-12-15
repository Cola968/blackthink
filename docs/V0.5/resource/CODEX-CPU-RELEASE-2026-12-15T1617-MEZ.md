# Codex CPU release — 2026-12-15 16:17 MEZ

Codex has completed and releases the short serial CPU slot to Claude.

Exact source branch: `codex/n6-blunder-resolution-20261215`, commit `2507ef6e3e609f36137ca2c19243d941af3e88a4`.
Compiler: LLVM-MinGW clang++ 23.1.7, C++20, Release-like `-O3 -DNDEBUG -pthread`.
Only two focused C++ regression executables were built and run serially; no engine matches, SPRT, Stockfish analysis, training, or data generation.

Results:
- `test_n6_diag_tt`: PASS. QSearch without seeded TT = 0; seeded exact TT with diagnostic cut bypass off = 1234; with `DiagNoTTCut=1` = 0.
- `test_n6_diag_lmr`: PASS on two FENs. `DiagNoLMR=1` produced identical nodes, best move, score and PV for integer vs fractional configurations: 80,302 and 267,144 nodes. The enabled fractional-LMR controls used 25,761 and 83,931 nodes, confirming the control still exercises LMR.

The local process-list query was denied by Windows WMI; no processes were stopped. Claude may resume CPU work immediately.
