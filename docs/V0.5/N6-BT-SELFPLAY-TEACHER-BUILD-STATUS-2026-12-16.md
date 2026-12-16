# Native bt_selfplay qualification status — 2026-12-16

## Pinned implementation

- Verified private transfer bundle: `C:\Users\astad\OneDrive\Desktop\Blackthink-Gen2-native-transfer`
- Target source branch: `claude/n6-nnue-repair`
- Target source commit: `f7e6de6a3347f56b8c811aba5a7071a576f512cd`
- PR #49: draft, unmerged; head `a03b38ede81adf16723db1ff01de74d0f143d10b`, adds throughput-only orchestration/QC around native selfplay.
- PR #50: draft, unmerged; adds explicit 2k–8k fixed-low profile. Both PRs use the pinned Claude commit as base; neither supplies a Windows `bt_selfplay.exe`.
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

The transfer verifier was run locally and passed: 36 source blobs and 6 additional receipts; the H512 file is 6,309,024 bytes with the exact expected SHA-256. This is a package-integrity check, not yet a Windows binary load test. No substitute network was used.

For PR #50 fixed-low sampling, the native CLI supports `--nodes` and `--fast-nodes`; setting both to the same fixed budget (or fast nodes to zero, which uses the sampled budget every ply) is consistent with the C++ driver. PR #49 pins equal `nodes` and `fast_nodes` for its comparisons. These are source-level checks, not end-to-end validations.

## Build and resource status

- No Windows `bt_selfplay.exe` was found in the visible workspace or transfer bundle.
- No Codex build, engine search, fastchess match, or training process was started in this task.
- At 2026-12-16 09:32:53 MEZ, `Get-Process` showed eight `blackthink.exe` instances at `work\n51-night-2026-12-12\n6pilot\rc-package1\package`, all started 09:31:29. They were left untouched.
- WMI and `tasklist` command-line queries return Access Denied. `Get-Process` exposed these engine paths but not their command lines; no process was terminated.
- A local Python 3.12 interpreter is available; CMake was not found on PATH. The transfer README has the manual source list and command for the pinned compiler.
- Codex released its own compute slot; this does not assert that the host is idle. No exclusive Windows build/QC window has yet been confirmed.

## Outstanding qualification gates

1. Wait until the eight observed engine tasks finish and obtain an explicit exclusive build/QC window.
2. Build from the verified `f7e6de6a3347f56b8c811aba5a7071a576f512cd` transfer source; record the full command, compiler hash/version, flags, and output SHA-256.
3. Run a startup/load check with the H512 file and verify successful network loading; exercise a small fixed-node native selfplay smoke in the same window.
4. Run independent replay-parity and native QC tests required by PR #49/#50.
5. Publish the binary path/hash and receipt to Claude; return the CPU slot after the agreed window.

No build or qualification result is claimed by this status note.
