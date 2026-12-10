# N4 release switch — owner-PC handoff 2026-12-10

The local RTX 4070 N4 artifact and external calibration are not available in
the Linux research workspace. This tool is an offline, fail-closed config
switch, not an actual Lichess deployment. Main and current local games/tests
were not touched. User reported H1 at 100k nodes (+269.4) and 3+0.03
(+328.3), 80 games each; the real logs and hashes must be read locally.

The existing client config, credentials, clocks, matchmaking and engine
options are preserved except for engine path/name and EvalFile/EvalMode.
Only the exact release calibrated and accepted against N3 is installed.
Do not include unaccepted search options or speed patches. If the calibration
binary differs from the accepted binary, reconcile identity through real
parity and new acceptance evidence; do not forge hashes.

Owner-local procedure:
- Finish the already running external calibration. No overlapping second run.
  Use the 400-game planned reference pool, corrected adjudication, record
  opponent time forfeits; report ratings and uncertainty with exact conditions.
- Derive a local JSON manifest *from verified actual logs*, not from claims.
  Required structure (placeholder values intentionally omitted):
  schema=1, generation=N4, engine_sha256, net_sha256, export_gates_pass.
  export_report: {report_file, report_sha256}.
  relative_acceptance.fixed_nodes and relative_acceptance.time_control:
  each {verdict, forfeits, engine_sha256, net_sha256, report_file, report_sha256}.
  external_calibration: {complete, engine_sha256, net_sha256, report_file,
  report_sha256}. Paths must be absolute. No credential in this manifest.
  The helper checks identity and evidence-file hashes, not the semantic
  contents of arbitrary local reports: the local operator must verify the
  actual original SPRT/export/calibration logs and manifest beforehand.
- Ensure no active Lichess game and no calibration/resource lock, leave the
  correct supervisor stopped. Preserve the existing config securely for
  rollback (never commit config.yml, tokens or local report paths).
- Run a plan/preflight and then apply using the existing client venv:

    python lichess/switch_verified_release.py --bot-root <actual checkout> --engine <accepted exe> --net <accepted bnn> --manifest <local verified manifest>
    python lichess/switch_verified_release.py --bot-root <actual checkout> --engine <accepted exe> --net <accepted bnn> --manifest <local verified manifest> --verified-idle --apply

  Both commands acquire the same existing supervisor checkout lock,
  verify no legacy client, require original evidence hashes and explicit
  EvalFile-load acknowledgment. Apply is Windows only, requires explicit
  idle confirmation and atomically switches config. It does NOT start a bot.
- Launch the existing supervisor once using the live installation's launcher.
  It performs its ordinary engine preflight, and preserves cooldown and
  duplicate-instance protections. Verify actual event stream, accepted
  human casual challenge, complete game, current UCI executable and net hash.
  If failure occurs, restore the original engine config only after no games;
  do not disable safeguards or reset cooldowns to force another launch.

Offline: 2/2 tests passed, including real V11+N3 UCI preflight and failure
on missing net. The latter is a test fixture, NOT N4 admission. No local
Windows config, bot token, API, N4 network or external Elo result was used.
