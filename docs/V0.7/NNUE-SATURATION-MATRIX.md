# Blackthink NNUE saturation matrix

Updated: 2026-12-21 (Europe/Berlin)
Research source: `claude/n7-overdrive` at `39f631be163c849088ffe4aa9b77fdf59b7fd0fe` (BT-A3-capable).
Candidate branch: `codex/n7-h768-a3-neutral-expansion-20261221` (implementation snapshot reviewed: `228b2bb012c2371003536b24866def06c46bdcdf`). It is separate from all release branches.

## Evidence standard

**Technical** covers source review, format checks, compilation or runtime tests. A static review is not a passed runtime test. **Strength** requires a controlled game result with exact binary/network hashes and uncertainty. User-reported numbers are identified as such where manifests were not independently inspected. Validation loss, a larger network, and a faster kernel do not establish Elo. “Saturated” is used only when controlled capacity or data/label interventions stop improving independent strength; no global saturation claim is justified by current evidence.

## Matrix

| Area | Assessment | Evidence and limits | Next discriminating experiment |
|---|---|---|---|
| Hidden capacity / H512 | **Insufficiently tested** | H512 is the largest reported active width in the inspected A3 runtime family. No matched H512/H768/H1024 training comparison is available; therefore it is not shown saturated. | Train an H768 A3 branch from a neutral, function-preserving H512 expansion; same data, teacher, seed policy, optimizer budget and quantizer, then independent fixed-node and time-control pairs. |
| H768/H1024 runtime | **Candidate implemented; not validated** | The branch introduces versioned BTNN v3/arch3 for wide A3 only. v1/v2 stay capped at H512. A neutral expander and a test are present. Build, CTest, C++ loader, scalar/AVX2, incremental, and training tests are **NOT RUN**. | First run format/expansion and engine parity tests in a coordinated CPU window. H768 before H1024; only proceed to training after Claude confirms exporter/trainer support. |
| Input features | **Promising / partly explored** | A3 mirrors king-conditioned features; user reports Mirror AVG3 at +36.6 Elo fixed nodes and +40.1 at time control. The exact reports and manifests are not in this checkout, so these numbers remain user-provided. No matched ablation establishes input-feature saturation. | Compare feature changes with fixed width and training recipe; keep tactical/positional strata independent from training and holdout data. |
| King buckets and mirroring | **Promising, current gain reported** | Existing runtime has eight king buckets and feature-set 3 horizontal mirroring. The A3 gain above is evidence for the combined candidate, not proof that buckets or mirroring alone caused the gain. | Inspect the paired manifest and isolate mirror vs bucket effects only if an uncontaminated parent and compatible training recipe exist. |
| Threat features | **Open; costly prototype exists** | A prior prototype on `chatgpt/n7-threat-native-20261215` was reported to cost about 14.3% search speed; no confirmed Elo gain is recorded in this audit. Not remeasured. | Reuse the current prototype only after checking current commit, A3 compatibility, exact incremental correctness, and whether the slowdown can be amortized; compare strength at both fixed nodes and fixed time. |
| Piece-pair / relational features | **Unexamined** | No current A3 implementation or controlled evidence found. Cost may scale with active piece pairs and refresh/update complexity. | Design a bounded feature vocabulary and estimate storage/update cost before code; no implementation until an ablation can isolate it. |
| Factorization | **Partly explored, current relevance unknown** | `research/n4-factorization-safety` had older A2 format/bounds tests reported 3/3. That is technical evidence only, not A3 or playing-strength evidence. | Ask Claude whether Gen16 uses factorization. If not, compare one isolated A3-compatible factorization against a matched dense control. |
| Additional hidden layers | **Unexamined / high integration cost** | Current BT-A3 is `(features -> H) x 2 -> 1`; no extra hidden tensor, kernel or quantized contract exists. This requires a new architecture and exporter/trainer work. | Defer until width and feature headroom are measured. Prototype only with new architecture/file version, reference scalar evaluator and cost estimate. |
| Separate PSQT output path | **Unexamined** | No independent piece-square output head or controlled ablation was found in the inspected source. It changes accumulator/output semantics and quantization. | Prototype only after checking whether H768 improves the same training recipe; keep scalar reference and report added inference work.
| Output bucket scheme | **Partly implemented; saturation unknown** | Existing A2/A3 support piece-count and non-pawn-material schemes. No matched A3 result establishing which scheme or bucket granularity is saturated was verified. | Hold features/width/training fixed and compare schemes on identical labels, then independent games.
| Explicit king-safety / pawn-structure features | **Open** | Existing feature set is piece-square and king-conditioned; it has no separately named attack-map/pawn-structure feature family. Threat prototype is a different experiment. | Define compact incremental features and prove make/unmake, mirror, castling, EP and promotion correctness before any training; separately ablate king-safety and pawn structure.
| Teacher depth / quality | **Promising / under-investigated** | Gen15 was reported at about −4.5 Elo and rejected. That does not isolate teacher quality. No controlled label-depth curve with identical data and architecture is included. | Use the same positions and architecture with multiple own-teacher search budgets; compare label stability, validation, fixed-node strength and time-control confirmation. |
| Data quantity, diversity, quality | **Insufficiently measured** | Gen16 is reported in training. Repeated mirror epochs reportedly give little validation-loss movement, but that is not a controlled data-saturation test. | Learning-curve A/B on verified, disjoint game-level subsets, with identical labels/steps and an untouched confirmation set. |
| Learning rate / epochs / optimizer | **Partly explored** | Validation plateau is reported for later mirror epochs. It may reflect schedule, label noise, or validation mismatch; no optimizer ablation with independent games is available here. | Compare a small pre-registered schedule set on development data, then confirm one choice on fresh game-level partitions. |
| Factorization / EMA / checkpoint averaging | **Open** | Factorization evidence above is old A2. No independently checked EMA or checkpoint-average A3 result is available in this audit. “AVG3” is reported as a successful candidate label, but its exact construction is not assumed. | Retrieve exact recipe/manifest; separately compare EMA and checkpoint averaging only if not already tested. |
| Lazy accumulator updates | **Existing older prototype; not validated on current A3 branch** | `chatgpt/n6-lazy-nnue` defers feature-row updates until evaluation and caches raw evaluation per real frame. Current OVERDRIVE eagerly updates on push. The older prototype’s KingState/active-feature calls do not pass the A3 mirror flag, so it is not A3-compatible by inspection; no matched NPS or strength result was found. | After wide eager baseline passes, adapt mirror-aware feature mapping, then test A3 king/mirror transitions, special moves and null-move aliases; require fixed-node parity before paired NPS with Finny on/off. |
| Search architecture and NPS | **Active bottleneck; not NNUE saturation evidence** | FastCheck+PGO and search candidates have separate development. NNUE width increases dense output and refresh work approximately linearly; theoretical sizes are below, with no measured NPS here. | Hold binary/search fixed when comparing networks; report fixed-node quality and fixed-time strength separately. |
| Tactics, positional play, endgames | **Insufficiently stratified** | Gen15’s reported rejection and global match Elo do not localize skill. No matched independent tactical, quiet-defense, positional, and endgame matrix is available. | Reuse only allowed diagnostic positions for evaluation (never training); build disjoint stratified confirmation samples and report uncertainty per class. |

## H512 to H768 neutral initialization

Branch `codex/n7-h768-a3-neutral-expansion-20261221` adds a research BTNN v3/arch3 encoding for A3 networks above H512. The existing v1/v2 contract remains intact and caps those formats at H512. `tools/nnue_expand.py` copies H512 parameters into an H768 network and zeroes added accumulator and output dimensions, repositions the non-side-to-move output block, and carries output biases and provenance forward. This is designed to preserve every quantized integer score before training. The Python regression checks this on deterministic feature inputs, but it is **NOT RUN**. No training was started.

This research branch adds `--arch 3` A3 feature encoding, H512-to-wide checkpoint init and v3 export. New channels have positive hidden bias and zero output weights: the output is intended to remain exact, with output-weight gradients immediately and feature-row gradients after the output layer moves. Prepared tests cover these properties and a Python-to-C++ H640 cross-check; they are **NOT RUN**. Claude must review this implementation against the active Gen16 path and training recipe before using it.

## Calculated resource envelope (not measured)

A3 payload size is `(2 * 6144 + 34) * H + 32`; the full file adds a 128-byte header. Evaluator accumulator storage is `256 * 2 * H * sizeof(int16)`; Finny data is `2 * 16 * H * sizeof(int16)`.

| H | Full file | Accumulator storage / evaluator | Finny data |
|---:|---:|---:|---:|
| 512 | 6,309,024 B | 512 KiB | 32 KiB |
| 640 | 7,886,240 B | 640 KiB | 40 KiB |
| 768 | 9,463,456 B | 768 KiB | 48 KiB |
| 1024 | 12,617,888 B | 1 MiB | 64 KiB |

At H1024, the stated conservative AVX2 lane bound is `128 * 16,646,400 = 2,130,739,200`, below signed int32 maximum but with little headroom. It must be validated by C++ max-magnitude tests; arithmetic review is not runtime proof.

## Status

- H640/H768/H1024 A3 runtime format and neutral expansion: **IMPLEMENTED**, **NOT RUN**.
- A3 feature encoding, H512-to-H640/H768/H1024 checkpoint initialization, gradient regression, v3 exporter, and an end-to-end H640 trainer-CLI warm-start regression: **IMPLEMENTED**, **NOT RUN**.
- Python-reference to C++ H640 v3 EvalFile cross-check: **IMPLEMENTED**, **NOT RUN**.
- v1/v2 file behavior: intended to remain unchanged; explicit H768 rejection tests prepared, **NOT RUN**.
- C++ A3 format round-trip covers H640/H768/H1024; explicit valid-checksum v2-header rejection is prepared for wide A3. Incremental-versus-refresh and scalar-versus-AVX2 playout coverage includes H512/H640/H768/H1024 with both output-bucket schemes, plus positive and negative H1024 maximum-magnitude AVX2 checks: **IMPLEMENTED**, **NOT RUN**.
- Gen16 pipeline compatibility/recipe review: **BLOCKED** pending Claude's confirmation.
- Elo and saturation conclusion for width: **OPEN**.
- No champion, training data, release branch, or default was changed.


## 2026-12-21 implementation update — still unvalidated

| Width / feature | Current branch status | Measurement status | Next gate |
|---|---|---|---|
| H512 A3 parent | Static format/feature and neutral-expansion reference | No fresh runtime validation in this session | Window A build, CTest, real-network/checkpoint provenance |
| H640/H768/H1024 A3 | v3/arch3, wide loader/export and neutral expansion are prepared | **NOT RUN**; no NPS or Elo measurement | Window A tests, then separate NPS lease |
| Widened training initialization | Extra hidden biases are nonzero while added output weights remain zero; gradient regression now includes QAT + AdamW at LR 1e-3 and 2e-4 | **NOT RUN**; trainability is not confirmed | Run the regression, inspect gradient/activation diagnostics, then a disjoint pilot only with Claude approval |
| Lazy accumulator | Experimental default-off UCI mode on `codex/n7-a3-lazy-accumulator-20261221`; A3 mirror/bucket deltas and Finny refresh path are prepared | **NOT RUN**; parity, update savings, NPS and strength are unknown | Separate serial correctness lease before any performance lease |

No width-saturation conclusion is supported yet. Larger networks remain **unmeasured**, and no Elo claim follows from neutral expansion or gradient tests.
