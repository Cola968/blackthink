# Supervisor repair status

Branch: `codex/n4-supervisor-repair`. `main` is unchanged.

## Done (verified 2026-12-10)
- `--check-only` and `--dry-run` are mutually exclusive and handled before lock acquisition, log writes or subprocesses.
- `--check-only` validates paths, pinned-tool imports, runtime DLLs, the full D1-D6 + N3-sanity evidence (read-only `verify_quality_gate()`), frozen night-plan hashes and training completeness.
- `--dry-run` prints the steps normal mode would take.
- Path resolution via `BLACKTHINK_WORKSPACE`, `BLACKTHINK_N4_CAMPAIGN_ROOT`, `BLACKTHINK_REPO_ROOT`, `BLACKTHINK_PINNED_TOOLS`; pinned `tools/` is put first on `sys.path` and `import_tool()` fails closed on a foreign module (fixes `ModuleNotFoundError: n4_boost_plan`).
- Regression tests: `tests/test_n4_supervisor_modes.py` (12 tests, disposable fixtures; assert no lock, no write, no subprocess, no log).
- Real campaign: `--check-only` -> PASSED (25,008,047 rows, gates pass, training verified complete); `--dry-run` -> complete; supervisor log and lock unchanged.

## Gates kept intact
D1-D6, N3-sanity, exclusive-GPU check, supervisor lock and the frozen-plan hash check are unchanged in normal mode.
