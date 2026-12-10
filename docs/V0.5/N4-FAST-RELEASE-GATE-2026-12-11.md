# N4-Fast release gate — working record (2026-12-10/11)

Source: `origin/research/n4-quality-safety` @ `2e3288e` (contains `claude/lazy-legal` c2ce73f, the S2-S5 search options default off, and four always-on safety fixes). Built locally with LLVM-MinGW clang 23, `-O3 -march=znver3 -flto -static -Wl,--stack,16777216`.
Net: N4 H256 `f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1` (frozen). Binary sha256 `934188139d054da403a4cab55dac44adfa5ec4fc3e2e248ead06cf92ede91192`.

## Measured
- Imports: only KERNEL32 + UCRT api-set DLLs; no libc++.dll / libunwind.dll (checked with llvm-objdump).
- Regression groups with the real N4 EvalFile, Windows: perft, search (7003 checks), uci, nnue_kb, n4_safety (15 PASS) — all rc=0.
- Default bench depth 8: 363,165 nodes; LazyLegal=1: 361,401 nodes (identical to the branch documentation).
- QMateGuard stays default 0 (not enabled). Guard example position: both settings find mate in 1 (Bxg7#) from depth 4.
- `TTEval`: no such option exists in any inspected branch (n4-combo, n4-test-bed, lazy-legal, n4-dev, research/n4-quality-safety); nothing to enable.

## Finding fixed in the build
Default Windows stack (1 MiB) makes `test_search` and `test_n4_safety` crash with 0xC00000FD (the branch tests were run on Linux, 8 MiB). Linking with `--stack,16777216` fixes it. The same flag is used for the release candidate so deep searches cannot overflow the search thread.

## Not yet done / not claimed
- Windows NPS (needs an idle machine; the N4b night run owns the CPU), thread scaling (the engine has no `Threads` option: Lazy SMP is not part of this line), PGO, AVX2-specific variants, Syzygy inside the engine (no SyzygyPath option; bot-side probing only).
- Strength: LazyLegal +97 Elo (cloud, 10+0.1) is not yet reproduced locally.
