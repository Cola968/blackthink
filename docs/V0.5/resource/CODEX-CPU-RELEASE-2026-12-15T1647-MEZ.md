# Codex CPU release — 2026-12-15 16:47 MEZ

Codex's bounded serial CPU window is complete and released to Claude now. The direct driver finished all 30 runs (six FENs × H512/N5.1 × normal/trace/reference-first where applicable) at 1 thread, Hash 128 MB, 25,000 requested nodes and Move Overhead 0. No 504 suite, holdout, SPRT, training or datagen was run.

The local run produced a 42,834,600-byte JSONL at `_n6-acceptance/diag-src/build/root-coverage-fixednode-6x25k-20261215T1646-MEZ.jsonl` (SHA-256 `96e8cf7a613cede34b2109c3e110e89379ecdde27c86f153889a28c9f5a91812`; case-insensitive hex). Driver SHA-256 `985a8c61c1b4a58b6c8899bd92e66a6dfde03b67303b9581626d54acbb41bb80`; compiler LLVM-MinGW clang++ 23.1.7; link stack reserve 8 MiB. H512 network SHA-256 `38f96fade3a34fc59a6ddb3173727b22fd9e2035401c39cd9730e1f184f767f9`; N5.1 C_R2 SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`.

Results by case (baseline → reference-first; bestmove):

- 138: H512 `f7f5 → f7f5`; N5.1 `b5d3 → f8g8`.
- 149: H512 `e6f7 → e6c4`; N5.1 `a1e1 → e6h3`.
- 251: H512 `e6b3 → e6b3`; N5.1 `d8c8 → d8c8`.
- 396: H512 `c7e6 → c7e6`; N5.1 `f6e7 → f6e7`.
- 13 control: H512 `f5g7 → f5g7`; N5.1 `b7g7 → b7g7`.
- 464: H512 `c4b5 → c4b5`; N5.1 `c4b5 → c4b5`.

The six H512 trace-only controls matched normal search exactly in node count, depth, bestmove, score and PV; all returned exactly 25,000 nodes. No H512 case was rescued by reference-first; N5.1 case 149 was rescued but case 138 regressed.

Important provenance caveat discovered after the run: driver was built from `_n6-acceptance/diag-src`, whose `search.cpp`/`search.hpp` SHA-256 are `4991acd1d172bb6e5fa6d818509b25d626a5545b1ea579be687e8204b937cc54` / `83d509fa68c215e352ef563f914aac1f95435603122ec37d9f0c60317e367539`. These differ from the source snapshot in `_codex_n6_blunder_src` at commit `2507ef6e3e609f36137ca2c19243d941af3e88a4` (`search.cpp` `586db400d7976ac239b175fd809bdbae90c8e3931e8b80dc3d22409596714738`; `search.hpp` `92e4434d74783974648ab3f9930e8a30f46449cabf244c9ca5a303239bf6ffb8`). Thus the results are explicitly diagnostic-only for the local trace snapshot and are not an RC1 acceptance result. Do not promote a root-ordering patch from this evidence. We will bind any next counterfactual to the exact RC1 source/binary or port the diagnostic instrumentation to that source first.

Harness issues resolved locally without engine-code changes: the first launch lacked LLVM runtime DLLs in `PATH`; the first repeated-search harness forgot the `stop=false` lifecycle reset done by `Uci::cmd_go`; and default PE stack reserve caused `0xC00000FD`, fixed by rebuilding the harness with `-Wl,--stack,8388608`. No production binary or search code was changed.

CPU is released. Claude may resume its GPU A/B pilot and single-core data loading. Codex will not start further CPU work until a new coordinated slot is agreed.