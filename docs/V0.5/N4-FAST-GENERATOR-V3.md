# N4 fast generator V3

Based on codex/n4-fast-generator-v2. No external code/data. Specialize AVX2 quiet/capture/castling accumulator deltas at compile time, scalar fallback for other valid delta counts; root feature enumeration scans occupied squares in the original ascending order. No changes to search or teacher. All tests on Linux Xeon Platinum 8573C, GCC 14.2, -O3 -march=x86-64-v3 -DNDEBUG.

- V3 ordinary build vs V2: 1.058x median native throughput (8 real opening games, 4000/400 nodes, 16 MiB hash, 300 ply limit, sample every 3).
- V3 LTO vs V2: 1.081x.
- V3 LTO + profile-guided build vs V2: 1.190x.
- Direct original pre-SEE frozen native build vs V3 PGO: median 2.794826 s vs 0.442283 s = **6.319x**; 3 interleaved repetitions, single CPU affinity, 918 plies and 288 samples identical; all non-timing statistics match. Times original [2.774540,2.794826,2.819352], candidate [0.473403,0.442283,0.441091].
- Separate 64-opening parity, V2 vs V3 LTO and V3 PGO: 7984 plies, 2513 samples, all moves, scores, limits, terminal reasons and non-timing stats identical.
- NNUE A1/full search and A2 test suites passed, zero incremental/refresh and scalar/AVX2 differences. 54,000 additional direct accumulator comparisons covering H16/32/64/128/256/512 and all 0..2 sub/add combinations passed.
- A2 and Lichess Elo gains not claimed.

## Reproduce PGO

GCC example from candidate root: build all C++ core sources and selfplay_main.cpp excluding main.cpp (same flags as reference) with -flto=auto -fprofile-generate=ABS_PROFILE_DIR. Run native self-play on the existing fixed 64-opening fixture with the N3 teacher and production node limits. Rebuild with the identical output filename, source paths and flags except replace -fprofile-generate with -fprofile-use=ABS_PROFILE_DIR -fprofile-correction. Benchmark on separate 8-opening evaluation fixture using tools/benchmark_native_hotpath.py, then independently compare native records with tools/check_native_hotpath_64.py. Use GCC-compatible profile switches; Windows LLVM-MinGW requires its own compatible profile tooling or ordinary build. Do not claim GCC PGO results as Windows measurements.

No changes to main, live bot, running production or campaign files. Before use, local Codex needs a Windows full regression run and isolated 8-worker accepted-positions/hour measurement including Python, disk, export and QC. Keep existing campaign hashes unchanged. New binary requires a separately hash-bound campaign, nonoverlapping seeds, cross-campaign deduplication and full D1-D6. Only deploy to Lichess after strength/time-control tests. PGO profile fixtures not training labels.
