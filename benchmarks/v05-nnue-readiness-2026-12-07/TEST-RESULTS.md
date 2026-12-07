# Supporting test results

- Exact source snapshot for NNUE WP1-4: commit `7180a66d217ac9a6f166e8f8768cd4ecec737e8f`; all 50 fetched GitHub blob identifiers matched.
- Unmodified upstream Windows build: blocked by `std::aligned_alloc` and hard-coded `python3`.
- Isolated portability-fix validation copy: Windows Clang Release build succeeded; CTest 6/6 passed. The fixes were not applied to Claude's branch.
- Parallel NNUE data generator copied into this folder: 7/7 tests passed in the QA venv, including exact-engine integration, deterministic output across worker counts, resume, duplicate prevention, failure recovery, replay verification, and export validation.
- Throughput command: `python tools/benchmark_selfplay_windows.py --engine <SEEQ binary> --source-commit 8b3ed66a83bcc50960bb40589b2a62865c8a02c1 --out <new-output> --games 6 --repeats 1`.
- CUDA verification used `torch.cuda.is_available()` and device enumeration only; no training was started.
