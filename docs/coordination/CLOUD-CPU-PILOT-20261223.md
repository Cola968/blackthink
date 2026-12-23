# Private cloud CPU pilot — 2026-12-23

Status: **prepared, not triggered on GitHub Actions**. The owner's local campaign remains paused. Do not start paid compute or increase any spending limit. This branch is separate from main and from the existing development branches.

## Measured in the temporary ChatGPT Linux environment (not GitHub Actions)
Source and C++ test blobs fetched from the private repository and verified against Git blob hashes. One unused JSON fixture acquired a trailing newline; it was not used. g++ (libstdc++ 14), C++20, -O3 -march=native -pthread, manual static-library build (CMake unavailable here), 64 MiB stack limit, no trained champion net, no self-play or matches.

| Source commit | Test | Result |
|---|---|---|
| 39f631be (MAX-A2) | perft, search, UCI, NNUE king-bucket, NNUE mirror, TT halfmove, N6 correctness | passed |
| 39f631be | futility_check | passed with -include sstream workaround for GCC 14 private macro test compile error |
| 39f631be | full test_nnue | incomplete; external 60 s timeout; not passed |
| 46d034e (NNUE Push) | targeted test_nnue_kb | passed, no incremental/refresh or scalar/AVX2 mismatch |
| 09e10b82 (SEE Reuse) | full test_search | passed including actual QSearch reuse diagnostic and capture-score parity |
| 7b303a8 (Pawn History) | full test_search | passed including default-off gate and actual LMR/HistPrune activation |
| a44054a (Capture LMR) | full test_search | passed including default-off gate and actual losing-capture activation |

No NPS comparison, Elo result, champion promotion, or claim of full regression acceptance. Full NNUE, independent SEE reference and resource tests are not accepted here. No proprietary project data was made public.

## GitHub Actions
The workflow `.github/workflows/blackthink-private-cpu-pilot.yml` is gated: only committing `.github/cloud-run/START` on this branch triggers it. Five pinned source commits, standard Ubuntu runner, maximum 20 minutes/job, one job at a time (100 runner-minutes total maximum), read-only contents token, no artifact uploads, no GPU, no autonomous reruns. Synthetic NNUE smoke bench is NOT strength. Different runner host NPS is not a valid A/B comparison. Before launch, verify account's included compute remaining and hard zero-overage budget. Do not create the START file if either is unknown. See https://github.com/settings/billing and https://docs.github.com/en/billing/how-tos/set-up-budgets.

## Next
1. Complete same-host regression/parity and NPS A/B for the two speed-only candidates.
2. For PawnHistSearch and CaptureLMR, require real activation with exact MAX-A2 options, then independent paired fixed-node screening and time-control confirmation if warranted.
3. Full champion network and fresh opening set must be supplied privately with hashes before playing strength tests. Only old nets are present in the MAX-A2 Git tree. The 51M-position pool, resume checkpoints, and latest H512/H768 models cannot be assumed accessible from cloud.
4. No automatic merging, no holdout tuning, no changes to local scheduler. GPU training and five-day continuous execution are not set up.
