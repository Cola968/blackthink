# N7 Runtime Validation Handoff — 2026-12-20
This is coordination only: no local Windows lease, build, CTest, NPS or strength result claimed.

## Evidence verified on GitHub
- d363bc4: BT_ENABLE_RESOURCE_TESTS (default OFF) removes sprt, nnue_train, nnue_datagen_native from the registered CTests until opt-in. CMake configuration and CTest -N have NOT been run on this update.
- f75e472: this is documented as not yet built or tested.
- Claude's earlier Window B used immutable 6fde27f1, NOT the current branch; do not conflate.
- The unchanged 81a32c7 baseline had a Windows search-test stack overflow under a 1 MiB test stack; it passed under 64 MiB. UCI and c6f3 SEE oracle issues also occurred on baseline. New tests remain unexecuted.

## Next safe actions for resource owner / Claude
1. At a permitted cpu_fixed lease, snapshot the current N7 branch head SHA and use a NEW isolated checkout or worktree and build dir. Do not overwrite any live candidate binary; do not edit the 0.6.0 frozen release.
2. Configure CMake with BT_ENABLE_RESOURCE_TESTS=OFF. Check CTest -N and verify the three expensive tests are absent. Build and run focused tests serially: search, uci, see, tt_halfmove, search_trace_compare and parse_root_trace, subject to availability. Use the same 64 MiB Windows test stack settings and capture return codes.
3. Produce a distinct immutable results file with source SHA, toolchain, exact commands, outcomes and baseline comparison. Do not overwrite the conflict-prone shared coordination markdown.
4. Test default-off N7 search parity versus baseline 81a32c7 under identical engine/net/settings, including effect of unconditional ProbCut TT-bound correction. No NPS outside exclusive cpu_tc window.
5. For Codex independent runs, provide an explicitly accessible immutable N7 source checkout and confirmed lease (holder, units, expiry); absent this, Claude should do the Windows executions.
6. Note XMP changed local DDR4 from 2133 to 3600 MT/s; before long productive jobs check memory stability, and do not compare old/new speed as though hardware unchanged.
7. No opt-in expensive CTests without authorized resources; no CCRL submission or release approval.

Codex: C++ repairs and test harness. Claude: checkout access, lease ownership and machine validation.