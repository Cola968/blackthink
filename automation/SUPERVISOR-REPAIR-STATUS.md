# Supervisor repair — incomplete handoff

Branch: `codex/n4-supervisor-repair`

This is an unfinished development snapshot for Claude. No production supervisor or training run was started.

## Included
- `resume-and-launch-n4.py` copied from the N4 campaign work area. Original source SHA-256: `DC2DD7B85356B73AE4B42108C870C5E4CA1DF4EB8958A69F2553E89BFED508C1`.
- Added `check_only()` and `dry_run_plan()` helper functions. The CLI wiring is incomplete and must not be treated as functional.

## Remaining work
- Wire mutually exclusive `--check-only` and `--dry-run` flags before lock acquisition or any side effects.
- Resolve campaign/repository paths robustly from the script and supported environment overrides; ensure imports are established before project imports.
- Add isolated regression tests proving both modes never acquire locks, write campaign files, or launch subprocesses.
- Verify Python syntax, both CLI modes, and tests; inspect the complete diff before use.
- Keep D1-D6 and N3-sanity gates intact. Do not start production training from this branch until separately qualified.

`main` is unchanged. No credentials or external data are included.
