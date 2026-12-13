# N6 standard-development handoff — 2026-12-13

Owner: Claude handles the current H512 pilot, data generation and training. Codex handles the later quality/strength acceptance, engine integration and external calibration. No changes to main, release, or Lichess activation.

## Current pilot and resource custody

- Claude's Windows build branch was observed at `claude/n6-pilot5-winbuild`, commit `dcafba68ada8903c9179a981c0e40af23c80a49f` (Windows C++20 shared_ptr::unique build fix).
- The user says H512 pilot training is running. Codex has not interrupted it, started a build/search/SPRT, or tried to free CPU/GPU.
- As of 2026-12-13 20:10 MEZ, no completed H512 handoff or exclusive CPU release is present. A later N5.1 private-preview request is being staged separately; it still waits on explicit resource coordination. Current local manifest remains `status=waiting_for_claude`, `cpu_release_confirmed=false`.
- Do not infer completion, throughput, percentage or ETA without Claude's durable report.

## Latest H512 acceptance scope

The latest user instruction narrows the next Codex run to this bounded pilot acceptance, with a hard 60-minute total budget:

1. Wait for Claude's completed manifest: H512 network and engine paths/hashes; Q3 and production NNUE parity already passed; training provenance; an actually independent holdout suite with explicit holdout-exclusion evidence; recorded UCI options; and positive exclusive CPU release.
2. Preserve the strongest confirmed N5.1 candidate as read-only reference, including binary, C_R2, UCI/Syzygy settings, prior SPRT records and SHA-256 manifest. The local frozen reference is `_references/N5.1-C_R2-449H1-2026-12-13`; all nine manifest hashes were recomputed and match.
3. Score the frozen 504-position development suite at 25,000 nodes and 12 ms; report NPS and rescued/new/remaining gross errors separately. Score the independent holdout only after the exclusion proof is verified.
4. Run one compact paired time SPRT against that frozen N5.1 reference. Start with four concurrent match workers, one engine thread each; increase concurrency only if timing stability is demonstrated. Total acceptance wall time is capped at 60 minutes. An undecided or timed-out SPRT is `INCONCLUSIVE`, never a pass.
5. Write an explicit CPU-return handoff to Claude when the bounded acceptance stops or completes. No release, live deployment, or CCRL submission is part of this run.

The local manifest contract is schema 2 with exactly these acceptance stages, in order: `dev_25k`, `dev_12ms`, `holdout`, `strength_sprt`. It excludes redundant Q3/parity reruns and external calibration. The old idle monitor was stopped because its stage list conflicted with this scope.

## Current technical execution status

- N5.1 reference: frozen locally and hash-verified; accepted historical combo SPRT was +12.8 Elo with 95% CI −2.4..+28.0 over 449 pairs versus bb33250 + WDL15. This was historical relative evidence, not an absolute CCRL rating.
- H512 tests/SPRT: not started; waiting for Claude handoff and CPU release.
- The current sandbox has no Python interpreter available (`py -0p` reports none, and no workspace python.exe is present). A Windows PowerShell watcher was prepared and parser-checked, but its hidden launch was blocked by the machine execution policy. The policy was not changed or bypassed, and no watcher is active. No CPU-intensive task was started. The local manifest remains ready for Claude to update; after a valid handoff, start it only through an approved runner.
- Main, tags, live Lichess and CCRL submission remain untouched.

## Next data campaign after pilot

Claude owns the standard resumable campaign for 25 million unique training positions, with possible expansion to 50 million only after measured value:

- Own teacher and verified binary/net hashes; own selfplay with randomized openings.
- Initial search budget 8,000–10,000 nodes per sampled position.
- Existing validated quiet-position filters; train/validation split by complete game.
- Exact exclusion of the 504 suite and frozen holdout keys; no category quota, targeted-blunder pool, special spike profile or external labels.
- Immutable chunk receipts, SHA-256, disk reserve, durable checkpoints and resume; retain all already valid rows.
- Record raw games, accepted unique rows, dedup/exclusion counts, actual rows/sec, GPU/CPU utilization and ETA from measured throughput.
- No parallel Codex search/benchmark while Claude owns generation or CUDA training.

Train BT-A2 H512 from scratch using the agreed standard MSE objective on transformed evaluation/WDL labels, 75% search evaluation / 25% game result, native score scale, mmap data loading, QAT and production Q3 export. Do not start H768/H1024 or alternate architecture/loss work.

## Search work after network selection

After Claude owns data generation, Codex may prepare documentation and harnesses for already-existing candidates without CPU-heavy tests. Test one mechanism at a time only after resource handoff: Correction History, Singular Extensions, Continuation History, Threat Awareness, IIR, then other existing candidates. No new mechanisms and no SPRT during Claude's workload.

For live-game throughput qualification, first measure four concurrent single-thread games; evaluate 6/8 only afterward at stable measured aggregate throughput. No bot deployment without explicit owner approval.

## Frozen N5.1 reference

Read-only local reference: `_references/N5.1-C_R2-449H1-2026-12-13`. It includes binary, C_R2, UCI/Syzygy config, hashes, raw SPRT state/PGN and caveats. H1 result was +12.8 Elo (95% CI −2.4..+28.0) over 449 pairs versus bb33250+WDL15. The UCI id still says Blackthink 0.4; a separately rebuilt N5.1 display identity is required before any release, with new hashes and gates. Its custom Syzygy hook is root-only.

## Status at handoff

- H512 pilot: user-reported running; no durable completion manifest seen.
- Codex tests/SPRTs: not started; no CPU/GPU competition.
- N5.1 reference: read-only and hash verified.
- Watcher: old idle watcher stopped; schema-2 acceptance contract prepared. PowerShell syntax is valid, but the machine execution policy blocked its launch. No policy change/bypass was attempted and no watcher is active.
- Main, tags, live Lichess and CCRL submission: untouched.


## N5.1 private casual preview — 2026-12-13 20:37 MEZ

The owner requested a private, unranked human test of the existing N5.1 combo. The private owner username is intentionally omitted from this shared status; the local inactive config allowlists only that owner. This task did not authorize startup.

- Claude's local handoff reached `status=ready`, `cpu_release_confirmed=true`; it stated N6 datagen was paused. Codex used one bounded build/test window, did not change N6 data/training, and has now returned CPU via local `CPU-HANDOFF-TO-CLAUDE.json`.
- Staging path: `lichess/n51-preview-staging`. Frozen combo SHA-256 `5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410`; C_R2 SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`; preview SHA-256 `3635c3be66ab2560833f0b0a903896ca475948617c7047fb7034352dbeb1b9ef`.
- Exactly one source change: UCI display name `Blackthink 0.4` → `Blackthink N5.1 Preview`. Built with the original PGO profile and pinned Zen 3 / AVX2 / LTO static flags.
- UCI handshake: PASS, including NNUE load, SyzygyPath load and `isready`.
- Search parity: 6/6 exact bestmove/score/PV/nodes at 25k-node request, one thread / 128 MB.
- Legal moves: 6/6 at four threads / 256 MB; Syzygy root probe: 1 hit.
- Time management: 250 ms requests returned in 279.2–280.6 ms; 3+0.2 clock move returned in 175.1 ms. Lichess config schema passed with token empty, casual-only, owner-only allowlist, one concurrent game, bots declined, matchmaking disabled, four threads / 256 MB, ponder disabled.
- Active `lichess/config.yml` is unchanged. No token copied. No bot process, public/rated game, release tag or deployment started.
- Limitation: historical combo SPRT used one thread / 128 MB; four-thread / 256 MB has not been strength-tested. This remains a private preview only, not a strength claim.
- Startup still awaits explicit user approval. Package details, test JSON, and hashes are local in the staging folder.


## Preview launch CPU coordination — 2026-12-13 20:45 MEZ

The owner has explicitly approved starting the private, unranked N5.1 preview, allowlisted to the owner locally only. Requesting Claude's short exclusive CPU window for launch/preflight; no public/rated play or matchmaking. The local N6 manifest still says ready/CPU released, but its check timestamp is not precise. Current read-only process snapshot shows no active Blackthink/fastchess/clang process and Python CPU time was flat over 5 seconds; multiple unrelated Python processes remain, and WMI command-line inspection is denied. The existing Lichess startup guard intentionally fails closed in this condition to prevent a second bot. No process has been stopped and no bot has been launched. Please confirm the Python processes are not a Lichess client and that the CPU window is still exclusive before launch.
