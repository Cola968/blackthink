# OpenBench / CCRL preparation (status 2026-12-09)

Technical prerequisites only. Nothing has been submitted or registered; that is the owner's decision.

## Verified
- `tools/openbench.mk` (new; a root `Makefile` is gitignored by `.gitignore:50`, so OpenBench needs `make -f tools/openbench.mk` or an owner change of the ignore rule): `make -f tools/openbench.mk EXE=<name>` builds the engine without CMake in about 10 s. `<exe> bench 5` prints
  `Nodes searched: 55472` and `NPS: ...` (same node count as the CMake build; OpenBench parses these lines).
- UCI options: Hash, Clear Hash, Move Overhead, Ponder, EvalFile, EvalMode and the search flags.
- The engine has no third-party code (see the `LICENSES.md` addendum of 2026-12-09).

## Open
1. `bench` without a depth argument is not supported (OpenBench calls plain `bench`). TODO: default depth 5; the node count must stay 55,472.
2. No `Threads` option (the engine is single-threaded); acceptable for non-SMP tests.
3. No LICENSE file; owner decision (not changed here).
4. The net is loaded via `EvalFile`; a release candidate needs a fixed net shipped next to the binary or as an OpenBench net.
5. A release candidate only from SPRT-confirmed changes with the delivered N4 net.
6. CCRL: stable name/version string, 1-CPU list, validate time handling at very short and long time controls; submission is manual.
