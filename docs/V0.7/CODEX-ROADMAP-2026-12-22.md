# Codex Research Roadmap — 2026-12-22

Scope: independent C++ search, NNUE/runtime architecture review, and Blackthink DNA analysis. This is a research roadmap only. Claude retains training, GPU, tournament/ratings, and resource scheduling. No release/default change or resource-heavy run is authorized here.

## Verified / reported calibration state

- Claude's report and aggregate table are present on `claude/analysis-calib-mirror-20261222`; the raw bundle is tracked as `analysis/calib-mirror-20261221/calib-mirror-20261221-raw.zip` (1,600,771 bytes; archive SHA-256 `6bc6cb506e08d0298132d081e9f1367a831d4c6d2c61774ff43c91e481a0fece`). The manifest provides per-file hashes. It is an evaluation holdout; do not train, relabel, tune, or make these positions into development regressions.
- Report totals reconcile: 2,108 = 692 W + 990 D + 426 L. Seven rated references account for 1,570 games; Gen16 c0 (308) and Stash 37 (230) are excluded from the absolute fit. Three opponent time forfeits are reported, zero candidate time forfeits.
- Refit the score-equation point estimate from aggregate W/D/L using CCRL Blitz reference values dated 2026-12-20: approximately **3341.3** (the report's original-anchor estimate is 3341.01). This is an in-house external calibration estimate, not a CCRL rating. The report's paired-opening CI [3327.85, 3354.12] was not independently reproduced because the archive was not decoded in this session. Its uncertainty is conditional on the rating/score model and does not capture all opponent-style heterogeneity.
- Leave-one-reference-out results in the report span about 3329.7–3345.7; Zangdar has the largest influence. Stash 37 remains sensitivity-only. Total score with all matches is 56.31%; candidate colour scores in the report are 59.49% White vs 53.13% Black. These descriptive differences need pair-level/opening checks before interpretation.
- Reported A11W comparison: +29.4 Elo [ +10.6, +48.5 ] on 665 identical opponent/opening pairs; not independently recomputed from pair records.
- Primary evidence: [calibration report](https://github.com/Cola968/blackthink/blob/claude/analysis-calib-mirror-20261222/docs/V0.7/CALIB-MIRROR-AVG3-2026-12-22.md), [raw manifest](https://github.com/Cola968/blackthink/blob/claude/analysis-calib-mirror-20261222/analysis/calib-mirror-20261221/MANIFEST.json), [CCRL Blitz list (20 Dec 2026)](https://computerchess.org.uk/404/rating_list_all.html).

## Priority queue

| Priority | Work item | Current state | Dependency / exit condition |
|---|---|---|---|
| P0 | A3-Wide H512/H640/H768/H1024 technical validation | Candidate branch `codex/n7-h768-a3-neutral-expansion-20261221`, agreed target `cb8b483fa9979f10e82f3ba98caa94eabb541f86`; **NOT RUN by Codex** | Claude says its runner owns Window A (2 CPU units, max 20 min, <=2 build workers, serial tests, no benchmark/GPU), starting after Gen16 v2 releases its lease (forecast ~09:35). Read current branch head before the run; preserve logs/hashes. No duplicate Codex run. |
| P0 | Window-A regression fixes | Branch `codex/n7-window-a-nnue-regressions-20261222`, latest candidate `aba4c3cd70d7bca19143bf3867daf97882739a2a`; **IMPLEMENTED, NOT RUN** | Fixes v2/v3 width fixtures and adds the test-only Windows stack allowance for `test_nnue`. Claude asked to rerun the same Window-A gate on the exact branch head; stack cause remains unproven. |
| P0 | Obtain H768 warm-start provenance | Handoff received; file SHA `f0366ec3eb9d325d673c81872007c5981d0b882d`; exact A3 AVG3 checkpoint and recipe documented | Parent `h512-n7a-g14m-avg3.bnn`, SHA-256 `49aef5912e8801ee738cb8a99f809ff11500dcd597244f4df16d8ccd036cdd22`; source checkpoint is A2 `h512-a13c0-best.pt`, SHA `6cfa3b28c4d1167dc369c69d3e2463961f4dca7822e75a1448392fd546546f80`, warm-started to A3 via the recorded mirror conversion. Training pack `pack-auto-14-train-p4/manifest.json`, SHA `d7e890e179f3b9b702686bb605d4de389c776721dc7aa33d60975d452ce2c6a3`; recipe uses BT-A3, H512, bucket scheme 1, QAT, seed 6, LR 2e-4. Keep output isolated and preserve split/teacher provenance. |
| P1 | Lazy accumulator correctness | Separate branch `codex/n7-a3-lazy-accumulator-20261221`; implementation/tests prepared, **NOT RUN** | Separate correctness-only lease after A3; all widths/schemas, deferred chains, special moves, null, check/QSearch, bucket/mirror, Finny, refresh, unwind, scalar/AVX2 and diagnostics. Only after correctness, request separate NPS lease; no search-log changes. |
| P1 | Staged MovePicker parity | Branch `codex/n7-staged-picker-overdrive-20261221`, head `b7889b1f...`; historical fixed-node parity failures; current tests **NOT RUN** | Separate lease. Compare full PV/score/depth/nodes and move multiset over 100 positions plus QSearch evasions, underpromotions, TT move and score ties. No speed claim: all moves are still generated/scored; candidate currently saves only selection comparisons. |
| P1 | TT Rule-50 cross-clock regression | Static risk only; no reproduced bug; exact serial harness/oracle proposal appended to coordination commit `ad9c668fc081c702bd89e8ceebc401cf9c0bdfa1` | Separate TT lease. Existing test proves 0↔63 alias and selected mate behavior, not ordinary Exact/Lower/Upper cutoffs at a horizon crossing 100. Compare cold search and cross-clock populated TT in both directions. Do not patch absent a reproduced failure. |
| P1 | DNA / Stash 37 analysis | Aggregate report available; raw PGNs are inside holdout archive but were not decoded here | First provide a read-only analysis environment for the archive. Stratify all 92 losses against wins/draws and opponent/colour/opening; choose a representative sample only after basic counts. No causal labels from PGN alone. Keep findings general; derive fresh development positions for experiments. |
| P2 | Search-tree mining | Design only | Count-only instrumentation, default off, exact/upper/lower provenance separated. Estimate capture rate, retained-label quality, redundancy and storage before any implementation. No production search changes. |
| P2 | Static-eval cache | No raw cache exists; TTEval is not it | Profile non-cut TT hits/eval calls first. Compare compact sidecar vs TT expansion, exact key/network epoch, raw eval only; measure footprint/cache pressure and NPS before coding. |
| P2 | Manual technical CI | No matching existing GitHub Actions workflow found | Draft only if free quota and runner permissions are confirmed. Explicit manual dispatch, no push/schedule trigger, bounded timeout, no nets/data, no training or tournament jobs. |
| P2 | Search/NNUE roadmap and DNA metrics | Ongoing | Keep results separated into technical parity, fixed-node strength, equal-time strength, style, and throughput. No Elo addition across candidates. |

## Statically reviewed search notes

Detailed source findings and test concepts: [Advanced Search Audit](https://github.com/Cola968/blackthink/blob/codex/n7-a3-lazy-accumulator-20261221/docs/V0.7/ADVANCED-SEARCH-AUDIT.md).

- LMR: integer/fractional reductions converge through a common finalizer; DiagNoLMR is applied after modifiers. PVS re-searches reduced fail-highs; no confirmed error in this read.
- NMP: disabled in PV/check/exclusion/near-Rule50/no-nonpawn/low-legal-count contexts; verification is used at greater depth. No confirmed defect in static pass.
- Correction/continuation/capture/pawn history are present but mostly off by default; table reset/activation and thread behavior still require runtime parity/tests.
- QSearch: check evasions are kept; the opt-in QDelta path can call the mate-check helper twice for a checking capture. Optional micro-optimization only after profiling.
- TT: halfmove bucket alias risk noted above. Current packed entry has no raw NNUE evaluation.
- Staged picker: current fix swaps only and falls back on overlap; it does not alter legal move generation statically, but exact runtime parity is open.
- No single diagnostic suite establishes a causal search weakness. Keep hypotheses separate from confirmed causes.

## Resource / ownership constraints

- Existing checkout owner is `W39-GamingPC\\astad`; current sandbox runs as `W39-GamingPC\\CodexSandboxOffline`. Git's ownership guard is intact. Do not change global `safe.directory` or ACLs. Use the existing checkout from the owner-user session; only create a separate worktree when run under that same owner context.
- Window A is the only confirmed current lease. Window B (A3-wide NPS), Lazy correctness, Lazy NPS, StagedPicker, and TT regression all need their own coordination. No GPU/selfplay/matches from Codex.
- The private calibration archive is holdout-only. No individual FEN or PGN from it may be added to test suites or training.

## Today's concrete completion criteria

1. Read back Window A start/scope and exact candidate commit immediately before it is run.
2. Keep logs, source and binary hashes, test command lines, and pass/fail for each case. Stop at expiry.
3. After the run, request only the next highest-value separate lease; do not expand Window A.
4. Analyze calibration/DNA only through aggregate report until the raw archive is available in an approved read-only analysis path.
5. Update this roadmap only with new evidence or changed blockers; do not create duplicate experiment branches.


## Update — Window A and next validation queue (2026-12-22)

- Window A on `cb8b483f...` failed `nnue_kb` because a test generated v2/arch2 at H1024 (the loader correctly rejects v2 widths above H512), and `nnue` segfaulted after ~248 s. Stack exhaustion is only a hypothesis. Isolated fixes are on `codex/n7-window-a-nnue-regressions-20261222`, latest commit `aba4c3cd70d7bca19143bf3867daf97882739a2a`: supported v2 widths retained, v3/arch3 H528/H768/H1024 and both bucket schemes tested, explicit v2/v3 width-boundary errors asserted, plus a test-only scoped Windows stack allowance for `test_nnue`. **IMPLEMENTED, NOT RUN**; request identical Window-A retest before any claim.
- The wide-training regression now checks neutral H512 expansion and QAT/AdamW gradient activation at both H768 and H1024 (commit `20c2911076f90834256352cde4985811d4d3102b` on the H768 branch). **IMPLEMENTED, NOT RUN**.
- Holdout aggregate parser `tools/dna_calibration_holdout_summary.py` is on `codex/n7-dna-holdout-summary-20261222`, latest `74592dfaecb4110ca39b646e90dc2f90a3079eb3`. It validates archive/manifest/PGN hashes and emits grouped aggregates only, with no individual positions. **NOT RUN**; Claude needs to confirm the candidate PGN header regex and local archive path. It cannot provide causal loss, evaluation-error or sacrifice-quality labels.
- Bounded test-window proposals and exact scopes are appended to the shared coordination file. They are **requests only**, not leases. Do not start local builds, tests, matches, or engine analysis until Claude confirms ownership and the specific window.
