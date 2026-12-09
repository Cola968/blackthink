# Frozen V11 source handover for N3 integration

This branch is the exact source snapshot used for the V11+N2 local calibration and subsequent V13/V14/V15 experiments before applying candidate changes. Original base commit 02c2c0fe5803cfbd639863331df35bb05d8fb265 plus FastSearch V3, experimental Lazy SMP, SMP prefetch/diversity, and atomic TT/root vote patch chain. No V13/V14/V15/V16 speculative behavior enabled. All tuning options retain their tested defaults; use Threads=1 for baseline and match the original measured parameters. All 24 files under src/ independently compared with original tested snapshot by Git blob hash. Whitespace at EOF confirmed when applicable. SHA256SUMS.txt covers the exact snapshot for an independent local verification. Preserve LF or compare Git blob hashes if Windows autocrlf causes byte conversion.

## Windows Codex task
1. Fetch this branch to a NEW worktree, not the live Lichess process checkout. Do NOT overwrite V0.4, N2, or N3.
2. Build with the already verified Windows LLVM/MinGW C++20 toolchain, AVX2 Release configuration. CMakeLists.txt is inherited from the pinned original base. Verify the source manifest, UCI options, perft/search/UCI/NNUE, scalar-vs-AVX2 and network load.
3. N2 SHA256 9fe615fa94f1223695732da05c576895a416fb277692ac3a7d6e3cd286982b22. Owner's local N3 SHA256 ae2d213b2d46d3b0f65d48f6efab96b28331aa8779d62c928195678da00b995e. Do not copy weights to GitHub. Load N3 via EvalFile in the new V11 binary. V11 has unchanged evaluator/network source compared with the original base except EOF whitespace. This should preserve H128 support but actual load must be tested on Windows.
4. Resume the incomplete 10+0.1 N3-vs-N2 match only with exactly the original binary/net/options/opening/runner settings; do not combine V0.4 and V11 match samples. New V11 A/B comparison uses separate new match run with same V11 binary for both N2 and N3. Run direct external calibration on V11+N3 against verified anchor engines as requested, after CPU load is cleared.
5. Keep live Lichess bot and active games intact. No second instance; no main changes. No claims of Windows build, N3 load or measured Elo until verified independently. Source reconstruction alone is not a production release.

V14 and later experiments are separate candidates, not part of this source.
