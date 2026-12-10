# N4 PGO (GCC, Zen 3)
Run on an isolated N4 integration worktree, after the selected speed patches are combined:
```
python tools/n4_pgo_build.py --net PATH_TO_N4.bnn --out work/pgo-n4-001 --profile-depth 10 --bench-depth 8
```
The build uses a fresh directory, GCC profiles from the verified N4 net, -O3 -march=znver3 -flto for both arms, and rejects missing/mismatched profiles and any change in the eight deterministic benchmark rows. Logs, command lines and checksums are retained. Windows defaults to static linkage; if unsupported, rerun with a fresh directory and explicit trusted compiler runtime DLL directory (--runtime-dll-dir). The error mode suppresses some Windows modal dialogs, not crashes; verify dependencies and exit codes. LLVM-MinGW is not GCC: use its separate llvm-profdata workflow, not GCC flags.

Linux GCC 14.2 smoke on the N4 safety base: profile depth 8, comparison depth 8, both 363165 nodes and identical eight bench rows. This is not a Ryzen performance measurement. Run five alternating baseline/PGO benches on a pinned physical core, then STC and LTC using the existing claim_draw=False rule audit, no tablebases, identical network/options. Do not deploy just because PGO builds. The script does not overwrite existing outputs or modify main.
