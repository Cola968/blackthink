# Research: Pawn-pair prototype and A3-wide cost model

Status: prototype implemented; C++ build and runtime tests are **NOT RUN** (no CPU lease).
Scope: isolated research branch only; no BTNN format, evaluator, champion, or release-default change.

## Pawn-pair extractor

`research/pawn_pair_features.{hpp,cpp}` contains a full reference extractor and a stateful incremental accumulator. It encodes:
- 120 unordered same-side pawn displacement bins;
- 225 ordered own-to-opponent displacement bins;
- 40 tags (isolated, doubled, chained, passed, directly pawn-blocked) by relative rank.

Both perspectives orient ranks to their own side and apply the existing A3 horizontal king mirroring. The incremental path removes/adds pair features touching changed pawn squares and recomputes tags on affected and adjacent files. A king mirror-boundary transition refreshes only that perspective even if no pawn moved. Null moves retain counts but update stored position; make and unmake use the same transition API.

The dedicated CTest covers EP, promotions and capture-promotion, castling, both king-mirror boundary directions, null move, a fixed-seed make/unmake sequence, and explicit semantic checks for isolated/passed/doubled/chained/blocked tags. CTest registration is present. This remains an extractor prototype: it is not connected to NNUE accumulators or training.

## A3-wide parameter and storage estimates

The current A3 input uses 768 base features × 8 king buckets = 6,144 input features. From `nnue::payload_bytes`, serialized payload is `(2*6144 + 34)*H + 32 = 12,322H + 32` bytes. Parameter count is `6144H + H + 16H + 8 = 6,161H + 8` scalar parameters. “Parameters” count stored scalar values, not bytes.

| H | Parameters | Serialized payload | Accumulator stack (256 frames × 2 perspectives × int16) | Current loader |
|---:|---:|---:|---:|---|
| 512 | 3,154,440 | 6,308,896 B (6.02 MiB) | 512 KiB | supported |
| 768 | 4,731,656 | 9,463,328 B (9.02 MiB) | 768 KiB | supported in v3 |
| 1,024 | 6,308,872 | 12,617,760 B (12.03 MiB) | 1,024 KiB | supported in v3 |
| 1,536 | 9,463,304 | 18,926,592 B (18.05 MiB) | 1,536 KiB | **not supported by current loader cap (1,024)** |

These are payload/stack estimates, not measured resident memory or speed. Loader allocations also include aligned arrays, metadata and temporary validation memory. The loader currently scans the full feature matrix for overflow validation, so load time and temporary memory scale with H.

For a selected output bucket, dense evaluation performs approximately 2H output multiply-accumulates plus 2H clamp/square operations. A full accumulator refresh adds up to 32 active piece rows per perspective (at most 64H scalar additions across both perspectives); a normal incremental piece move changes a small number of rows, while a king-bucket switch can invoke Finny refresh. These are operation-count bounds/inferences from the current source, not benchmark results.

If the 385 pair features were appended naïvely to the existing input table, they would add 385H int16 weights = 770H bytes: 394,240 / 591,360 / 788,480 / 1,182,720 bytes for H512/H768/H1024/H1536. The corresponding payload would be `(2*(6144+385)+34)*H+32 = 13,092H+32`. This is a storage estimate only; the current extractor's counts require an explicit encoding policy (binary versus count/multiplicity) before trainer/exporter or operation costs can be fixed.

## Static risks and unresolved evidence

- The tag definitions are intentionally simple: “blocked” means an enemy pawn immediately ahead on the same file; it does not encode piece blockades. “Passed” uses the standard enemy-pawn same/adjacent-file-ahead test.
- Feature collision/aliasing is deliberate binning. Feature counts need an explicit maximum and integer update policy before NNUE integration.
- The current incremental transition is checked against an independent full recomputation in tests, but that test is NOT RUN.
- No training-gradient, quantization, AVX2, NPS, or Elo claim is made.

## Threat-feature representation proposal (not implemented)

Keep threat extraction separate from NNUE input until a measured profile exists. Three candidate representations:
1. **Victim-state bins (recommended first reference):** for each perspective and victim piece type, count attacked / defended / attacked-and-undefended instances, with attacker side implicit in perspective. A small fixed vector (6 victim types × 3 states) limits feature count, but loses attacker identity, multiplicity and target-square context.
2. **Attacker-victim relation bins:** attacker type × victim type × defended bit, optionally grouped by relative king-zone. More information (up to 6×6×2 bins per perspective) but attack enumeration and feature churn are higher.
3. **Square-resolved attack map:** per target square and attacker class. Highest spatial detail and largest input/update cost; unsuitable as a first prototype without evidence that coarser bins miss important signals.

A correctness-first reference can enumerate occupied targets and call the existing `Position::attacked(square, color)` for attack/defence booleans. It cannot infer attacker multiplicity/type from that API alone. A later incremental design should recompute attackers only on changed occupancy squares and slider rays intersecting those squares, plus source/destination squares and king-zone targets; EP and promotions require the same occupancy-delta handling as ordinary captures. This is a proposal, not an implemented or tested extractor. Do not copy a full attack map into the training representation by assumption.

## MAX-A2 FutLmr diagnostic (static hypothesis)

The current reported concern is a signal mismatch: the FutLmr margin reads the raw reduction table, whereas the move's final reduction can include adaptive/history/threat/PV/cut/root modifiers. A diagnostic-only follow-up should count (a) raw table reduction, (b) final clamped reduction, (c) their signed delta and histogram, and (d) whether the corresponding futility decision pruned that move. Counters should be compile-time or option gated and must not affect search decisions. This is not yet a new search candidate and has no runtime result.

For a naïve pair-feature input integration, each nonzero pair/tag count must contribute its weight row to each perspective accumulator. The position-level upper bound from this schema is 92 pair instances (28 same-side + 64 cross-side) plus 40 tags = 132 row contributions per perspective; at most 264H int16 additions across both accumulators. This is 135,168 / 202,752 / 270,336 / 405,504 scalar lane additions for H512/H768/H1024/H1536 at the theoretical maximum. Actual positions are usually below that bound, and row multiplicities may require repeated or scaled additions. Output-layer evaluation remains about 2H MACs; pair features do not add dense output work. Incremental accumulator work cannot be stated reliably until the count-to-row update policy is fixed; the extractor itself touches pairs incident to changed pawn squares and scans tags on affected files (bounded by 64 squares), not all 385 feature dimensions.

## Encoding and delta diagnostics (added after the initial prototype)

Two count encodings are now explicit for comparisons: binary presence (0/1) and saturated count (0/1/2); raw count is retained as the reference. The diagnostic helper reports changed encoded bins, transition count, mean and maximum by caller-supplied transition kind. It deliberately performs two complete reference extractions and must remain off the hot path. The current test records a pawn move and separately exercises a null transition; promotion, EP, capture and mirror transitions are covered by the round-trip fixtures and are classified from the actual move/position. Tests remain **NOT RUN**.

A reversible compact representation is also implemented. On legal positions, same-side pair canonicalization permits 82 reachable bins (same rank: positive file deltas only; rank delta 1..5: any file delta), cross-side pairs permit 165 bins (relative rank delta −5..5), and tags permit 30 bins (relative ranks 1..6). Total: 277 from 385, saving 108 bins (28.1%) without dropping a legal relation under the stated pawn-rank assumptions. The compressor returns false rather than silently discarding any nonzero value in an excluded bin. The test roundtrips the legal start, a pawn move, and all positions in its fixed-seed make/unmake sequence. FENs allowing pawns on rank 1/8 are outside the legal-position guarantee and must be rejected or handled as a separate domain.

Commands after lease:
`cmake --build <build-dir> --target test_pawn_pair_features -j2`
`ctest --test-dir <build-dir> -R '^pawn_pair_features$' --output-on-failure --parallel 1`

Additional classification tests now exercise pawn moves, ordinary captures, all promotions, EP, castling/mirror transitions, and explicit null-move accounting. The full-field compaction check also runs after all special-move roundtrips and each fixed-seed make/unmake state. These remain source-prepared, not executed.

## Independent architecture hypothesis: sparse pawn-pair residual head

A low-cost alternative to appending 277 pawn bins to every H-dimensional feature-transform row is a direct sparse output residual: two perspective vectors × eight existing output buckets × 277 compact bins. This is 4,432 int16 weights (8,864 bytes, 8.66 KiB), independent of H. Evaluation costs one integer multiply-accumulate per nonzero bin (at most 264 contributions from the current positional bound, although a dense scan reads 554 bins); no new H-wide accumulator rows are needed. A per-ply compact count stack would cost about 277 KiB if stored as 256×2×277 int16 counts, or a smaller delta stack if coalesced deltas are reversible. The output accumulation must use int64 or a proven tighter bound.

Hypothesis: explicitly learned pawn relations can add structural signal while avoiding the H-scaled weight and update cost of a full feature-transform expansion, especially for H768/H1024. This is a linear residual and has lower representational power than hidden-layer integration; it may be redundant with NNUE activations. It requires a training/export extension, a non-production payload/version, quantization proof and controlled equal-time testing. No code integration or Elo claim is made.

Per-position raw-count bounds are small: a same-side displacement bin is at most 28 pairs for eight pawns; an own/enemy displacement bin is at most 8×8=64; a single structural-tag/rank bin is at most 8 pawns. All fit signed int16 counts. The coalesced per-transition difference is bounded by the same before/after count range (absolute delta ≤64). For a future signed weighted head, use int64 accumulation or prove a tighter network-specific bound; the prototype makes no claim that an int32 final sum is safe under arbitrary weights.
