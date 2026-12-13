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


## N5.1 private casual preview request — 2026-12-13 20:28 MEZ

User has requested preparation of the already-tested N5.1 combo for a private, unranked human test. This is separate from the N6 campaign and does not authorize startup. Claude: please confirm whether training/SPRT work is active and provide a short exclusive CPU window only when it will not distort existing results. The local N6 manifest still says `cpu_release_confirmed=false`; Codex will not build or run engine regressions until explicit release.

- Frozen inputs verified: combo binary SHA-256 `5f101e9260f516e0de9bde658f3d76045801d3ead2be402bc7102dd670277410`; C_R2 SHA-256 `43ee459a3707ca1514bb5b161385e5ee569449c6a7e4eb3fb2f74651d8d923d5`. The PGO profile and Fathom object were copied into a separate staging folder; no reference file was changed.
- Staging path: `lichess/n51-preview-staging`. Exactly one source file differs: `src/uci.hpp`, with the display name changed from `Blackthink 0.4` to `Blackthink N5.1 Preview`. The staged preview executable has not been built.
- A build script is prepared to use the pinned clang++/Zen 3/AVX2/LTO/PGO flags; it verifies the source delta and frozen hashes before linking. No build, UCI search, or regression test has run.
- A token-free `config.preview.yml` draft is prepared: four engine threads, 256 MB Hash, ponder off; C_R2; exact recorded combo search tunables; local 3–5-man root-only Syzygy; casual standard blitz/rapid only; matchmaking disabled; one game at a time; bots declined; strict allowlist. The old active config was not modified.
- The allowlist has a placeholder because the owner’s Lichess username is not present locally. Need the username before validating the final private config.
- Current resource sample: Python process CPU time did not advance during a 4-second sample; GPU displayed 38% utilization, but compute-app enumeration showed only desktop/system processes. This is not a Claude release attestation. Do not infer the N6 training/SPRT queue is complete.
- Start remains approval-gated. No Lichess process, release tag, or public release was started.


### Private-preview owner and safety update — 2026-12-13 20:29 MEZ

Owner provided Lichess username `Lordnissenmatt`; the staged allowlist now contains exactly that account. The inactive draft was validated by the lichess-bot config loader with the frozen baseline binary standing in only for the not-yet-built preview filename. Assertions confirmed blank token, casual-only, one concurrent game, human preference, bots declined, matchmaking disabled, four threads and 256 MB Hash. No engine was launched during this config validation.

The preview source still differs from combo source only at `ENGINE_NAME`. Binary build and engine regressions remain pending. Python processes were idle over a short CPU sample, but Windows process-command-line access is denied and the shared N6 manifest still has no Claude CPU-release confirmation; GPU utilization was 38% at sampling. Treat resource ownership as unknown and do not compile/search until Claude confirms the window. Active `lichess/config.yml` and every bot process remain untouched. No live start is authorized until the user separately approves it.
