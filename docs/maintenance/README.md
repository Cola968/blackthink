# Repository maintenance — 2026-12-31

Internal working report. Keep this branch private with the research repository. This is a point-in-time maintenance inventory, not a public release or a certification of the absence of secrets. No model or dataset is copied into this report.

## Completed
- Project presentation updated on main through merged PR #64.
- README-only PR #54 closed as superseded; research PR #53 closed because the recorded timed-play follow-up did not confirm the candidate. Their branches, test evidence and PR history are retained. No engine code, weights or experiment defaults were changed.
- All 446 pre-maintenance branch refs and 443 distinct commit heads examined by recursive Git tree metadata. Zero failed or truncated tree responses. The exact branch-to-commit mapping is in [branch-inventory.tsv](branch-inventory.tsv).
- 117 selected configuration, workflow, script and documentation blobs screened for common credential formats. No pattern matches. No full-history scan, binary/archive inspection, or exhaustive text content audit has been performed.
- 56 other PRs remain open. No automatic closure based on age. The 81 referenced branch names are protected from deletion pending individual review, as are active experiment and reference branches.

## Ref classification
| Category | Branches |
| --- | ---: |
| retain-unreviewed | 349 |
| open-pr-reference | 78 |
| exact-head-alias-review | 5 |
| known-essential | 13 |
| merged-documentation | 1 |

These categories are conservative. An unreviewed branch is NOT an obsolete branch. The snapshot does not constitute a backup of Git objects: preserve refs or make and verify a full private mirror first.

### Exact same-head aliases
- `bc40eb685b3f1987feda645f222db48ce8a7c8e2`: `claude/integration-20261224`, `claude/research-max-h1024-20261223`
- `77c47c60bfeaab34e8518527cc80d3c4e5f354a1`: `claude/n6-v06-rc`, `codex/n6-capture-lmr-screen-20261219`
- `39f631be163c849088ffe4aa9b77fdf59b7fd0fe`: `claude/n7-overdrive`, `claude/n7-overdrive-max`

All are candidates for review, not deletion. Branch names may be referenced in scripts, documents, local worktrees and running jobs even when the head commits are identical.

## Research material and publication blockers
- 437 branch names have at least one research-like file path (including PGNs, networks, training packs, checkpoints and archives). This is a filename classification, not a confidentiality determination for every file.
- 30 distinct tracked blobs of at least 10 MB found on current branch heads. Examples and sizes below. These are stored in Git, not merely draft release assets.
- 2 draft releases with 68 assets and 3741347207 bytes total. They contain private data, source and model checkpoints used for ongoing handovers. Do not publish, delete or move them without coordinated migration.
- A draft freeware licence exists for version 0.6.0; it is explicitly not in effect and contains owner placeholders. No source licence is finalized.
- Issues, PR discussions, historical commits, tags, archives, Actions logs and draft release assets need separate publication review. A file-name or targeted regex scan is not a full secret audit.

### Large files on branch heads (largest 15 unique blobs)
| Path | Bytes |
| --- | ---: |
| `artifacts/n2-2026-12-08/01-selfplay-part-1.zip` | 56494195 |
| `artifacts/n2-2026-12-08/02-selfplay-part-2.zip` | 54306160 |
| `artifacts/n2-2026-12-08/03-selfplay-part-3.zip` | 54299256 |
| `artifacts/n2-2026-12-08/04-dataset-train-000-003.zip` | 41645335 |
| `artifacts/n2-2026-12-08/05-dataset-train-004-007.zip` | 41637518 |
| `gen17/b500-lr3e5-s1/checkpoint.pt` | 37865743 |
| `gen17/b500-lr3e5-s2/checkpoint.pt` | 37865743 |
| `gen17/deep80-s1/checkpoint.pt` | 37865743 |
| `gen17/deep80-s2/checkpoint.pt` | 37865743 |
| `gen17/norm-s1/checkpoint.pt` | 37865743 |
| `gen17/norm-s2/checkpoint.pt` | 37865743 |
| `research-artifacts/nets-20261224/nets/n8000-e8-s1.checkpoint.pt` | 37865679 |
| `research-artifacts/nets-20261224/nets/n8000-e8-s2.checkpoint.pt` | 37865679 |
| `artifacts/n2-2026-12-08/06-validation-packed-and-audits.zip` | 31958719 |
| `docs/holdout/20261225-paths/gen17-screen-games.u64` | 24948544 |

## Open review queue
- #63: Add bounded H512 A2/A3 search-level parity regression — `codex/nnue-search-runtime-smoke-20261227` → `claude/search-histprune-safe-20261226`
- #62: Research tools: QAT subgrid drift, paired BTDATA1 bytes and K1 design — `codex/offline-audit-toolkit-20261227` → `claude/research-nnue-20261223`
- #61: Test harness: wait for bestmove and reject NNUE fallback — `codex/uci-regression-preflight-20261227` → `claude/search-histprune-safe-20261226`
- #59: Blackthink Oracle V3 – vollständige 200k-Referenz für H512 und gepaarte Teacher-Auswertung — `codex/blackthink-oracle-v3-20261225` → `dot/agent01-nnue-20261225`
- #55: Organize repository documentation and add navigable indexes — `docs/repository-navigation-20261219` → `claude/n51-night`
- #52: Search experiment: defer SEE until a capture becomes the next candidate — `chatgpt/n6-lazy-see-20261218` → `claude/n6-search-candidates`
- #51: Fix DiagNoLMR integer/fractional override and add regression guard — `chatgpt/n6-diag-lmr-regression-20261218` → `claude/n6-search-candidates`
- #50: Gen2: enable explicit 2k–8k fixed-node native datagen on scalable pack pipeline — `chatgpt/n6-gen2-fixed-low-datagen` → `claude/n6-nnue-repair`
- #49: N6 Gen2: low-node throughput preflight with exact QC accounting — `chatgpt/n6-gen2-throughput-preflight` → `claude/n6-nnue-repair`
- #47: N6 experiment: damp overoptimistic reverse-futility returns — `chatgpt/n6-rfp-return-damp-20261214` → `claude/n6-correctness-rc`
- #46: N6 experiment: competitive root ordering + correct ablation switches — `chatgpt/n6-root-candidate-screen-20261214` → `claude/n6-correctness-rc`
- #45: V0.1: board, FEN, legal move generation, make/unmake, perft + tests — `codex/n4-supervisor-repair` → `main`
- #44: Strength experiment: retain checking captures rejected by qsearch SEE — `chatgpt/n4b-qsee-checks` → `codex/n4-v5-deep-quality-windows`
- #43: N4b quality: port evaluator cache invalidation onto rule-50-safe search — `chatgpt/n4b-cache-correctness-port` → `codex/n4-v5-deep-quality-windows`
- #42: Syzygy: independent WDL/DTZ/50-move oracle, coverage guard and UCI evidence — `chatgpt/syzygy-wdl-oracle` → `integration/n4-syzygy-clean`
- #41: N4 quality: fix lost ponderhit and stale evaluator search state — `codex/n4-quality-uci-audit-2026-12-10` → `integration/n4-evening-safety`
- #40: N4: stronger CCRL anchor pool with paired technical-loss audit — `integration/calibration-v12-strong` → `research/n4-windows-runner-error-mode`
- #39: N5: A3 lazy accumulator and H512 GPU trainer bridge — `integration/n5-architecture-bridge` → `claude/n5-design`
- #38: N4b: bounded own-label shards and pretraining gates — `research/n4b-bounded-pipeline` → `research/n4-rescore-net-safety`
- #37: N4: isolated root-only Syzygy with searchmoves safety — `integration/n4-syzygy-clean` → `integration/n4-evening-safety`
- #36: N4: guarded Lazy SMP with independent evaluators — `integration/n4-lazy-smp-clean` → `integration/n4-syzygy-clean`
- #35: N4: 23 additional default-preserving SPSA parameters — `research/n4-spsa-wave2` → `integration/n4-evening-safety`
- #34: Test runners: suppress modal Windows errors without hiding failures — `research/n4-windows-runner-error-mode` → `research/sprt-iteration-speed`
- #33: N4: optional deeper/shallow-trial post-LMR confirmation — `research/n4-post-lmr-confirm` → `integration/n4-evening-safety`
- #32: N4-Fast: gated production target overlay — `research/n4-fast-target-config` → `research/lichess-n4-release-switch`
- #31: N5: staged architecture and Ryzen SMP acceptance protocol — `research/n5-staged-acceptance` → `claude/n5-design`
- #30: N4: guarded staged SPSA with paired-runner templates — `research/n4-staged-spsa` → `research/sprt-iteration-speed`
- #29: N4b: bind own teacher network and fail closed on rejected NNUE — `research/n4-rescore-net-safety` → `research/native-packed-spool`
- #28: N4b: own-data WDL calibration and optional Huber objective — `research/n4-wdl-huber` → `research/n4-gpu-iteration`
- #27: N4: isolated verified GCC PGO/LTO builder — `integration/n4-pgo-windows-build` → `integration/n4-evening-safety`
- #26: N4 candidate: stage independent 64-byte TT cluster — `integration/n4-stage-tt-cluster` → `integration/n4-evening-safety`
- #25: N4 candidate: stage deferred accumulator after AVX2 — `integration/n4-stage-deferred` → `integration/n4-stage-avx2`
- #24: N4 candidate: independently stage AVX2 update shapes — `integration/n4-stage-avx2` → `integration/n4-evening-safety`
- #23: N4 candidate: stage LazyLegal independently — `integration/n4-stage-lazylegal` → `integration/n4-evening-safety`
- #22: N4 integration: backport tested root TT and dead-position fixes — `integration/n4-evening-safety` → `claude/n4-speed-rc`
- #21: Recognize FIDE-dead same-colour bishop endings — `research/same-colour-bishop-draws` → `research/tt-clock-endgame-safety`
- #20: Accelerate attack detection with directional bitboards — `research/bitboard-attack-probe` → `research/tt-clock-endgame-safety`
- #19: Fix restricted-root TT contamination — `research/restricted-root-tt-isolation` → `research/tt-clock-endgame-safety`
- #18: N4: enforce folded weight bounds and repair Pairwise verification — `research/n4-factorization-safety` → `claude/n4-dev`
- #17: N4: eliminate repeated training shuffle, redundant evaluations and shard copies — `research/n4-training-efficiency` → `codex/n4-release-finalization`
- #16: N2: controlled WDL ablation, equal steps and frozen input provenance — `codex/nnue-wdl-ablation` → `codex/nnue-v05-windows`
- #15: Prevent premature bot termination and gate online startup on UCI health — `codex/lichess-game-start-reliability` → `codex/lichess-all-realtime-clocks`
- #14: Lichess: enable every supported real-time clock and diagnose pending challenges — `codex/lichess-all-realtime-clocks` → `codex/lichess-rapid-clock`
- #13: Lichess: admit casual Rapid 1+13 without narrowing other clocks — `codex/lichess-rapid-clock` → `codex/lichess-retry-timeformat`
- #12: Lichess: recognize upstream timedelta retry messages and retain cooldown — `codex/lichess-retry-timeformat` → `codex/lichess-persistent-cooldown`
- #11: NNUE: fixed-node paired-match mode and controlled N2 diagnostics — `codex/nnue-fixednodes-diagnostics` → `claude/nnue-v05-strength`
- #10: V0.4: backport UCI output and node-limit stability fixes — `codex/v04-uci-stability` → `claude/blackthink-v0.4-seeq-rc`
- #9: Lichess: persist HTTP 429 cooldown immediately — `codex/lichess-persistent-cooldown` → `codex/lichess-reconnect`
- #8: Independent common-target validation for NNUE candidates — `codex/nnue-common-validation` → `claude/nnue-v05`
- #7: Fix Blackthink bot disconnect recovery and rate-limit handling — `codex/lichess-reconnect` → `codex/lichess-integration`
- #6: NNUE: independent CPU teacher rescoring of audited self-play shards — `codex/nnue-teacher-rescore` → `codex/nnue-data-pilot`
- #5: NNUE research tooling: reproducible self-play data and reference feature encoding — `codex/nnue-data-pilot` → `claude/search-v04`
- #4: V0.4: distinguish UCI development build and resolve Python portably — `codex/portability-v04` → `claude/search-v04`
- #3: V0.3: distinguish UCI development build and resolve Python portably — `codex/portability-v03` → `claude/search-v03`
- #2: Blackthink Evolution: bounded automated experiment queue — `codex/evolution` → `claude/search-v03`
- #1: Blackthink Studio: optional local live spectator and training monitor — `codex/studio` → `claude/search-v03`

## Next safe actions
1. Keep the current research repository private. Preserve running G4/G5 and Teacher XL branches, all refs used by active jobs, and all test holdouts.
2. Coordinate archive cutoff and an independently verified private mirror with the local campaign owner. Confirm remote refs, local worktree dependencies, draft assets, PR links and release evidence. Recheck all HEAD SHAs before changing any ref.
3. Close additional PRs only when their disposition is documented (accepted, superseded or rejected); do not merge old experiments to main merely to tidy the list. Only exact duplicate refs with no dependency and with a verified surviving reference may be removed.
4. For a public project page or release, prepare a separate reviewable repository from an explicitly approved source/binary snapshot. Exclude private data and test holdouts; document AI-assisted development and provenance accurately. Decide the distribution licence with the owner. Never rewrite author attribution or campaign history as a cosmetic measure.
5. Before any visibility change, complete the full-history and archive/security audit, check third-party licence requirements, and have the owner approve the exact publication scope.
