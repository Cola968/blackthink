# N4 technical release switch — 2026-12-10

This branch separates the **technical Lichess release decision** from the
independent **external absolute-Elo calibration**. External Elo is not a
technical safety prerequisite and must not be reported until its full
calibration finishes. The calibration continues in its own resource-bounded
campaign; do not run it on the Lichess host or let it contend with bot games.

## Current N4 evidence

The internally accepted N4 candidate is the A2 material-bucket H256 network
A2-mat-h256-scratch.bnn (SHA-256
f2a1afaa4a646ea7fb82253fcf739df46c3cc4bed052e522c620b616851b53d1)
with candidate engine SHA-256
355ab3378d43cd4c82b55919cd34fc4a0d1b65784c317c83fe4281b538fe5fa3.
Internal paired tests against N3 passed:

- Fixed 100k nodes: 80 games, W/D/L 56/20/4; estimated +269.4 Elo,
  95% interval +202.2 to +359.6.
- 3+0.03: 80 games, W/D/L 59/21/0; estimated +328.3 Elo,
  95% interval +263.2 to +418.9.

These are relative N4-vs-N3 estimates, not absolute Elo. The separate
external calibration uses a 400-game pool and remains incomplete. No
absolute rating is currently established.

## Technical release gates

The helper continues to fail closed unless all of these conditions hold:

- Exact N4 engine and network SHA-256 values match the local files.
- Corrected fixed-node and time-control internal comparisons both report
  H1 accepted (PASS), zero forfeits, and evidence bound to those exact hashes.
- The accepted export/quality report is present and its SHA-256 matches.
- The UCI preflight explicitly confirms EvalFile loaded, rejects no network,
  answers uci/isready, and produces legal moves from both sides. It rejects
  unknown configured UCI options. The tested N4 binary is single-threaded and
  has no Threads option, so only a stale legacy Threads=1 entry is removed;
  any other unsupported option blocks activation.
- The existing client/supervisor lock is acquired; no duplicate legacy client
  exists; the operator confirms the bot is idle and the calibration resource
  lease is released before switching.
- Existing clock, challenge and matchmaking settings are preserved. Do not
  add unaccepted search options or speed patches.

The external_calibration field may be absent or have complete=false; it cannot
contain elo, rating, or rating_elo claims while incomplete. If marked
complete, its report must be hash-bound to the same engine and N4 network.
This field is informational for activation; it does not weaken any technical
gate above.

The helper verifies report file hashes, not the semantic correctness of
arbitrary local report text. The operator must inspect the original SPRT and
export reports before creating the local manifest. Do not put credentials in
that manifest.

## Local Windows activation

This branch's switch helper is an **owner-PC Windows config switch**, not a
cloud deployment tool. It preserves the existing client config except the
engine path/name and EvalFile/EvalMode, then leaves the bot stopped.

1. Prepare a manifest from the actual accepted SPRT, export, and local UCI
   preflight evidence. Include an external_calibration record with
   complete=false while the 400-game run remains incomplete; include no
   Elo estimate.
2. Confirm no active Lichess game and release of the calibration resource
   lease. Do not start a local Lichess client while it could contend with
   the external calibration.
3. Run plan/preflight and then apply using the existing client venv:

   python lichess/switch_verified_release.py --bot-root <actual checkout> --engine <accepted exe> --net <accepted bnn> --manifest <local verified manifest>

   python lichess/switch_verified_release.py --bot-root <actual checkout> --engine <accepted exe> --net <accepted bnn> --manifest <local verified manifest> --verified-idle --apply

4. Start only the existing supervisor after resource contention is clear.
   Verify the event stream and human challenge slot; then confirm an actual
   Lichess game start and inspect the redacted supervisor log. A config change
   or process ID alone is not proof of playability.

The local reconnect supervisor and duplicate-instance safeguards do not make
this Windows bot available while the PC is off. A cloud rollout requires a
separate ARM64 build from the exact accepted engine source, cloud-side network
hash verification, idle-game handoff, protected token provisioning and
systemd verification. The existing offline Oracle package is still pinned to
N3; do not install it as an N4 release or claim cloud readiness until that
package and the target host are independently verified.

## Validation completed 2026-12-10

The release-switch tests passed 2/2 on Windows using the actual candidate
engine and N4 network. The UCI smoke test explicitly observed the N4
EvalFile-loaded acknowledgement and legal moves from both sides. It also
caught the stale Threads=1 option; the preflight now drops only that
unsupported one-thread no-op and refuses any other unsupported UCI option.
A missing network and an incomplete external-calibration manifest carrying
an Elo claim both fail closed.

This verifies the local Windows executable and manifest logic. It does not
verify an ARM64 build, a cloud service, a live event stream, or a completed
Lichess game.

## External calibration

The already-running 400-game campaign continues independently; do not
duplicate it or use its host for Lichess games. Record completion, opponent
time forfeits, rating estimate and uncertainty only from completed raw
results and the analysis report. Publish the absolute Elo result separately
from the technical N4 release decision.


## Production compatibility blocker found 2026-12-10

Do not apply the switch yet, even though the N4-vs-N3 network comparisons
passed. The evidence and production runtime are not the same release:

- The accepted production binary is V11+N3, SHA-256
  b6358abbd2387fe832c382483fe7c78ee7a002353ae08bb6d93e2c31a9d37422,
  built from the frozen V11 source snapshot.
- The N4 network header is BTNN v2, feature count 6144, hidden size 256,
  output-bucket flag 1. The frozen V11 loader expects feature count 768 and
  rejects any nonzero flag. Its evaluator also uses the older piece-count
  bucket. The N4 network therefore cannot be safely loaded by the current
  production binary.
- The binary used for the N4-vs-N3 comparisons is SHA-256
  355ab3378d43cd4c82b55919cd34fc4a0d1b65784c317c83fe4281b538fe5fa3.
  Its source worktree is dirty at base commit c3faecf; the local diff includes
  move generation, NNUE/evaluator, SEE, position and search changes. The
  search diff changes quiescence and negamax/pruning. The network comparisons
  held that candidate binary fixed, so they confirm the network only in that
  search environment; they do not approve those search changes for V11.
- The N4 and N3 paired logs bind the candidate binary hash above. They do not
  bind the frozen V11 production binary.

The independent external Elo run is not the blocker. Before activation, a
production-safe engine must support BTNN v2/A2 and the material-bucket
semantics while retaining the approved production search, then pass the
hash-bound UCI/network-load, time-control, process and release checks. Do not
substitute the dirty candidate binary, relabel its evidence, or disable this
gate.

The Oracle install bundle is still N3-only and the browser has no authenticated
OCI session or configured SSH target at this time. The Windows branch
supervisor also cannot provide service while the PC is powered off.
