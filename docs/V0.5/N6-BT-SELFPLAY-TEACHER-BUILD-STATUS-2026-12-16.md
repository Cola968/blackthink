# Native bt_selfplay qualification status — 2026-12-16

## Pinned implementation

- Local engine workspace: `C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\blackthink-publish`
- Target source branch: `claude/n6-nnue-repair`
- Target source commit: `f7e6de6a3347f56b8c811aba5a7071a576f512cd`
- PR #49: draft, unmerged; head `a03b38ede81adf16723db1ff01de74d0f143d10b`, adds throughput-only orchestration/QC around native selfplay.
- PR #50: draft, unmerged; head from `chatgpt/n6-gen2-fixed-low-datagen`, adds explicit 2k–8k fixed-low profile. Both PRs use the pinned Claude commit as base; neither supplies a Windows `bt_selfplay.exe`.
- CMake target in pinned source: `bt_selfplay` from `src/selfplay_main.cpp`, linked to `bt_core`.

GitHub blob IDs at the pinned source commit:
- `src/selfplay_main.cpp`: `618e70ce56feddf39d05476ac0ce31ed68bb0c1c`
- `src/nnue.cpp`: `3f17bd42df9a801ef4e2c058fd92690265ca0c9d`
- `src/nnue.hpp`: `6cc383c7bfd2019b1598f858cccf26ca2080b7ba`
- `src/search.cpp`: `a52a2318c6cdc8bbf218f3f87c616b04842d972d`
- `CMakeLists.txt`: `d0a469568ebbe829d50987488942b9738ba046f7`

Compiler available locally: llvm-mingw clang 23.1.7, target `x86_64-w64-windows-gnu`, at
`C:\Users\astad\Documents\Codex\2026-12-06\du-bist-f-r-unabh-ngige\work\llvm-mingw-20261202-ucrt-x86_64\bin\clang++.exe`.
This identifies the compiler but is not a build receipt or a binary hash.

## Teacher compatibility

The pinned `bt_selfplay` source calls `nnue::load_file(--eval-file)` and exits with an explicit “teacher network rejected” error if the file is incompatible. Its loader accepts BTNN file versions 1 and 2, validates architecture/feature-set, hidden size 16–512, output buckets, quantization constants, payload length, checksum, and accumulator/output bounds. The known original H512-25M teacher SHA-256 is `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`.

The transfer bundle was verified locally using its `verify_teacher_bundle.py`: 36 source blobs and 6 additional receipts passed; the H512 file is 6,309,024 bytes and its SHA-256 matches exactly. That is a **source/package integrity check**, not yet a Windows binary load test. No substitute network was used.

For PR #50 fixed-low sampling, the native CLI supports `--nodes` and `--fast-nodes`; setting both to the same fixed budget (or fast nodes to zero, which means use the sampled budget every ply) is consistent with the C++ driver. PR #49 explicitly pins equal `nodes` and `fast_nodes` for its comparisons. These are source-level checks, not end-to-end validations.

## Build and resource status

- No `bt_selfplay.exe` was found in the visible workspace.
- No Codex build, engine search, fastchess match, or training process was started in this task.
- Windows `Get-CimInstance Win32_Process` and `tasklist` command-line/process queries return Access Denied. `Get-Process` shows Python processes, but does not expose their command lines consistently; they were not terminated.
- A local Python 3.12 interpreter is available under the workspace, but CMake was not found on PATH. The listed clang++ can be used with a manually prepared source list once the full pinned source checkout, H512 file, and exclusive CPU window are verified.
- Codex has released its own compute slot; this does not assert that the whole host is idle.

## Outstanding qualification gates

Before calling the build qualified:

1. Obtain the actual H512-25M file from Claude's staged teacher receipt; verify it matches the SHA above.
2. Stage the complete pinned source at the exact commit and record a source archive/tree hash.
3. Build `bt_selfplay.exe` in an allocated exclusive CPU window and record the full command, compiler hash/version, flags, and output SHA-256.
4. Run its startup/load check with the H512 file and verify no fallback; exercise a small fixed-node native selfplay smoke in the same window.
5. Run the existing independent replay-parity and native QC tests required by PR #49/#50.
6. Publish the binary path/hash and receipt to Claude; return the CPU slot after the agreed window.

No build or qualification result is claimed by this status note.
