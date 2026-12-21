# NNUE capacity and saturation matrix

Updated: 2026-12-21 (Europe/Berlin)
Research base: claude/n7-overdrive @ 39f631be163c849088ffe4aa9b77fdf59b7fd0fe (BT-A3-capable source).
Current candidate: codex/n7-wide-nnue-runtime-20261221. No release branch or champion changed.

## Evidence rules

- **Technical** means source or format behavior, a compile/test result, or a code-level review. This does not establish rating gain.
- **Elo** means a controlled playing-strength result. User-reported numbers are labeled as such unless the raw match manifest is independently available.
- **Open** means no compatible net, matched training recipe, or controlled result is available. Do not infer saturation or a capacity gain from architecture size.

## Matrix

| Component | Current state / saturation reading | Technical evidence | Strength evidence | Next gate |
|---|---|---|---|---|
| BT-A3 base, H up to 512 | Production family exists; whether H512 is capacity-saturated is UNKNOWN. | Current source has an 8-bucket king-conditioned accumulator, SCReLU, quantized dense output, AVX2 dispatch, incremental updates and Finny refresh. | Mirror AVG3 was reported by the user at +40.1 Elo over Gen13 c0 in 800 games at 10+0.1. This supports that candidate, not an H-width saturation conclusion. | Obtain per-generation width, training recipe, validation curve and exact network hashes; compare width candidates at matched data/steps and pairwise games. |
| H768 / H1024 | IMPLEMENTED as runtime-range candidate only; training absent; saturation UNKNOWN. | Candidate raises loader limit and extends A1/A2/A3 format, scalar/SIMD, round-trip and accumulator test cases. Kernels use dynamic H with 16-unit AVX2 blocks; static review found no H-specific assembly. Tests NOT RUN. | No H768/H1024 network or Elo result is present. | C++ and Python export tests, A3 compatibility, overflow proof, memory/NPS; then Claude may train and test only after coordination. |
| Threat features / residual head | Existing experimental branch; not a new implementation in this branch. No evidence that this component is saturated. | Prototype exists at chatgpt/n7-threat-native-20261215 with bounded residual head and geometric attack features. Independent feature-correctness work was previously reported. | Prior campaign report estimated about 14.3% speed cost; no confirmed Elo gain was reported. This is historical context, not a fresh measurement. | Check latest candidate/status, exact base-net compatibility, incremental correctness and runtime cost before any new test. Avoid a duplicate port. |
| Factorization | Existing research work; not evidence of stronger play or current A3 integration. | research/n4-factorization-safety reports bounds/format fixes and CTest 3/3 on an older A2 test path. | No Elo gain or current-gen A3 result reported. | Verify if Claude's current trainer/export uses the factorization; otherwise do not repeat the old experiment. |
| Additional hidden layers | NOT IMPLEMENTED in current BT-A3. This would change the `(768 -> H)x2 -> 1` shape and quantized payload semantics. | Current file stores accumulator weights/biases and one bucketed output matrix/bias. No second dense hidden-layer tensors or kernels exist. | No training/export implementation or strength result. | Agree a new arch/file contract with Claude first; then implement loader, scalar reference, AVX2 path, quantization and tests as one isolated architecture candidate. |

## Width and resource accounting

BT-A3 has 6,144 feature rows. Existing payload sizing is `(2 * features + 34) * H + 32`; full file size is payload plus 128-byte header.

| H | Approx. A3 file size | Evaluator accumulator stack (256 × 2 perspectives × int16) | Finny accumulator cache (2 × 16 slots × int16) |
|---:|---:|---:|---:|
| 512 | 6,309,024 bytes (~6.02 MiB) | 512 KiB | 32 KiB |
| 768 | 9,463,456 bytes (~9.02 MiB) | 768 KiB | 48 KiB |
| 1024 | 12,617,888 bytes (~12.03 MiB) | 1 MiB | 64 KiB |

These are calculated sizes, not measured resident memory or speed. Per-worker accumulator storage is modest relative to 32 GB, but the wider feature matrix increases refresh traffic and dense inference work linearly. Finny and incremental deltas can reduce feature-row refresh work; they do not remove the wider dense output cost.

The current quantization limits still bound `|W1| <= 128`. Using the existing conservative AVX2 bound of at most `2H/16` pair-sums per int32 lane, H1024 gives at most 128 × 16.65 million ≈ 2.13 billion, below signed int32 max. The candidate must still prove this through the existing maximum-magnitude scalar/SIMD tests; this arithmetic review is not a test result.

## Candidate status and blockers

- Wide-runtime branch: IMPLEMENTED; STATICALLY REVIEWED; build and tests NOT RUN. No H768/H1024 trained net exists in this work.
- The width extension does not alter feature mapping, quantization constants, hidden stride, or BT-A3 mirror mapping. Python exporter bounds are extended for H<=1024, but the existing exporter does not export mirrored feature-set-3 models; Claude must confirm the active Gen15 export path.
- No performance or Elo claim is made. Do not compare widths from different seeds, data packs, training steps, quantization recipes or search binaries as if width were isolated.
- Current checkout supplied to this session is an older documentation snapshot with no local src tree; local Git reports dubious ownership. Work is on the isolated GitHub research branch; no global safe.directory change was made.

## Controlled comparison proposed

1. Freeze one A3-capable binary and verify exact base/source commit and AVX2 runtime dispatch.
2. Require Claude to provide compatible H512, H768 and H1024 nets with hashes, same feature set, teacher recipe, data manifest, seed/step policy and export settings.
3. First test load/format, integer evaluation repeatability, scalar/AVX2 parity, accumulator refresh/make-unmake and UCI loading for each net. Run H512 as control.
4. Measure static evaluation latency and fixed-node search throughput separately, then paired fixed-node move quality on independent allowed positions.
5. Claude owns training and Elo tests. Any width candidate requires their lease/schedule and independent time-control confirmation; no result here is promoted based on validation loss or NPS alone.
