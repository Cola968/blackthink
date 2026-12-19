# Private Lichess smoke test and rollback plan (draft only)

**No bot configuration was changed and no deployment was attempted.**

## Preconditions

- Final package passed Windows UCI, network-load, legal-move, time and runtime regressions.
- Public challenges disabled; private allowlist and unweighted setting confirmed by owner.
- One active game maximum; resource owner confirms the CPU window.
- Exact engine and network hashes recorded in the bot manifest.
- Existing production/preview process and active games identified without stopping unknown processes.

## Smoke-test sequence

1. Validate bot config offline; confirm `Ponder=false`, thread/hash limits and the intended private allowlist.
2. Start only the already authorized bot process after safe process identification and user approval.
3. Confirm UCI `uciok`, `readyok`, network-load confirmation, API reachability and no unexpected public challenge acceptance.
4. Play one private unweighted test game; monitor time usage, legal bestmoves and engine output.
5. Keep the current game running to completion; drain new challenges before any process change.
6. Record logs and hashes; do not infer general strength from one game.

## Rollback

1. Disable new challenge acceptance and wait for the active game to finish.
2. Restore the previous known-good configuration and binary from the pinned manifest.
3. Verify its SHA-256 and network hash.
4. Start only the authorized single process; confirm API reachability and config.
5. Keep the failed candidate package and logs for diagnosis; do not delete or overwrite them.

## Approval boundary

This plan is not a deployment authorization. Lichess activation requires separate explicit owner approval and a safe game boundary.
