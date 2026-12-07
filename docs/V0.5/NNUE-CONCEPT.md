# V0.5 — NNUE concept (planning only: no training, no weights, nothing runs yet)

Status: **concept for review.** Builds on `docs/NNUE_INTERFACE.md` (Evaluator abstraction, `BTNN` file format).
All performance figures below are planning assumptions, **not measurements**, and no Elo gain is claimed.
Long-term research goal (owner): 3600 CCRL Elo. That is a goal, not a prediction; the only claims the project makes
are relative Elo differences between Blackthink builds, measured with SPRT (one decimal, 95 % interval).

## 0. Gates and constraints
- V0.5 starts only after V0.4 candidates are measured and independently accepted (`docs/V0.4/CANDIDATES.md`) and the
  `Evaluator` refactor has been shown to be bit-neutral (bench, perft, all tests unchanged).
- The owner's RTX 4070 (12 GB) is **their machine**: no training or GPU job is started without an explicit go-ahead
  (AGENTS.md); the cloud environment has no GPU. Data generation (CPU self-play) may run in the cloud within its limits.
- Third-party code/data: every dependency, dataset, network and teacher must have a documented licence in
  `docs/V0.5/LICENSES.md` *before* use. Unclear = not used. No third-party weights are copied into Blackthink.

## 1. Trainer: Bullet vs. own trainer
Option A — **Bullet** (open-source GPU NNUE trainer for Rust/CUDA): fastest route to a first net, supports
the architectures below, written for exactly this workflow. To verify before adoption: licence, CUDA/driver
requirements, supported input formats, how its quantisation matches our `BTNN` format.
Option B — small own PyTorch trainer: more control, more effort, slower per sample.
Decision rule: start with A for net #1 (smallest effort to a *measurable* result); keep the Blackthink side
(feature indexing, quantisation constants, inference) our own code regardless, so any trainer can be swapped.
Contract between trainer and engine: a checked-in **architecture definition** (feature set, sizes, activation,
bucket scheme, quantisation `QA`, `QB`, output scale) from which both the exporter and the engine are generated/verified.

## 2. Own quantised network (engine side)
Phase 1 architecture (to be reviewed): `(768 piece-square features per perspective) -> H` accumulators per side,
concatenated `[stm, nstm]` -> output, SCReLU (or clipped ReLU), `OUTPUT_BUCKETS = 8` selected by piece count.
Phase 2: king-bucketed inputs (HalfKA-style; buckets mirrored by file) if phase 1 shows the pipeline works.
Quantisation: int16 feature weights/biases (`QA = 255`), int16 output weights (`QB = 64`), int32 accumulation,
final `eval = (sum) * SCALE / (QA * QB)`; constants stored in the architecture definition and in the file header.
Verification before any strength test: float-model output vs quantised output on 1e6 positions, report max/mean
error in cp; the quantised path is the reference for the engine, tests compare against it bit-exactly.

## 3. Incremental accumulators
- One accumulator pair per search ply (stack), updated in `push`/`pop` by adding/subtracting feature columns for the
  moved/captured/promoted pieces (castling and en passant as multi-feature updates); null move copies the stack entry.
- With king buckets: moving the king into another bucket forces a full refresh of that perspective (refresh cache per
  bucket, "Finny table" style, as a later optimisation).
- Lazy evaluation: only materialise the accumulator when `evaluate` is called (quiet nodes pruned before evaluation
  cost nothing).
- Test (blocking): after every `make`/`unmake` in a perft-style tree and in random playouts,
  `incremental == full_refresh` bit-for-bit.

## 4. SIMD / AVX2
- Runtime dispatch (`__builtin_cpu_supports("avx2")`): scalar reference, AVX2 (`_mm256_add_epi16`,
  `_mm256_madd_epi16` for the dense layer), optional AVX-512 / VNNI later. Windows/MSVC and GCC/Clang must both build.
- Accumulator layout aligned to 32 bytes, hidden size a multiple of 16.
- Test (blocking): scalar vs AVX2 produce **identical int32 outputs** on random and real positions; benchmark
  NPS with and without NNUE (classic eval must stay available as `EvalFile=` empty).

## 5. Training pipeline for an RTX 4070 (12 GB)
Stages (every stage has a manifest with hashes so it can be re-run):
1. **Data generation (CPU):** self-play of the current best Blackthink at fixed small node count with randomised
   openings (`tools/gen_openings.py`-style diversification, random first plies), storing for each sampled position:
   packed board, search score, game result. Own data only (see licence gate).
2. **Selection/filtering (deterministic, section 8).**
3. **Training (GPU):** AdamW, large batches (order 16k positions), mixed loss
   `lambda * sigmoid(search score / K) + (1 - lambda) * game result`, fixed seeds, checkpoints, loss/eval curves logged.
   Memory plan (estimate): a phase-1 net (768 x 256 x 2) has well under 1M parameters, so VRAM is dominated by the
   data loader batch; 12 GB leaves room for networks and batch sizes far larger than needed at the start.
4. **Export:** quantise, write `BTNN`, run the verification of section 2.
5. **Strength test:** `tools/sprt.py`, NNUE build vs the best classical build; report relative Elo with CI.
Throughput numbers (positions/s, hours per epoch) will be *measured* on the first run and then written down; none are assumed here.

## 6. Progressive net growth
Start small (H = 64 or 128) to validate every stage cheaply, then grow only while the SPRT result justifies the
extra inference cost: widen the hidden layer with function-preserving initialisation (copy trained columns, new units
start at zero output weight), continue training, compare against retraining from scratch at the same size. Each size
must pass the SPRT vs the previous size at fixed *time* (not fixed nodes), because larger nets cost NPS.
Stop criterion: the marginal SPRT result is inconclusive or negative at the next size.

## 7. Multi-teacher distillation
Labels can be a weighted blend of several teachers: (a) game result, (b) Blackthink's own search score at higher
depth/nodes, (c) previous Blackthink nets (self-distillation), (d) *optionally* other engines as analysis teachers.
Rules: (d) is **off by default** and only enabled after the licence/terms review (section 0) and the owner's
approval; teacher identities, versions, settings and blend weights are recorded in the data manifest; an ablation run
(each teacher alone vs the blend, same data volume) decides whether a teacher stays. Disagreement filtering
(drop positions where teachers differ by more than a threshold) is a tunable, not a default.

## 8. Reproducible data selection
- Everything derived from `(seed, generator commit, binary hashes, parameters)`; the manifest lists shard hashes (SHA-256),
  counts per phase/material bucket and filter statistics.
- Filters (initial proposal): skip positions in check, skip when the best move is a capture/promotion, skip |score| above
  a cap (adjudicated decided games), skip the first N plies of random opening moves, deduplicate by Zobrist key,
  balance by game phase (piece count) so endgames are not drowned by middlegames.
- Sharding by hash of the position, not by file order, so re-generation with more data keeps old samples in the same shard.
- Train/validation split fixed by a hash bit; the validation set is never used for generating new training data.

## 9. Work packages and evidence required
| # | Work package | Done when |
|---|---|---|
| 1 | `Evaluator` refactor, `ClassicEvaluator` | bench/perft/tests identical |
| 2 | Accumulator stack, feature indexing (scalar) | incremental == refresh on perft tree |
| 3 | `BTNN` loader + validation (fuzz) | corrupt files rejected, no crash |
| 4 | AVX2 path | identical outputs, NPS measured |
| 5 | Data generator + manifest | reproducible shards (hash-equal re-run) |
| 6 | Trainer integration (Bullet or own) + exporter | float vs quantised error report |
| 7 | Net #1 (small) | SPRT vs classical build, relative Elo with CI |
| 8 | Growth / teacher ablations | each step marginal SPRT, negative results documented |

Independent acceptance (Codex) is requested for work packages 1–4 (pure correctness) before any net is trained.
