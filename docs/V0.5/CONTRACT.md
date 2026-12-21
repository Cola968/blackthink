# V0.5 architecture and export contract (binding)

Status: **binding for trainer, exporter, engine and tests** from the commit that adds this file. It supersedes the
"First architecture" and "Network file" sections of `docs/NNUE_INTERFACE.md` (that document keeps the Evaluator
interface and the test plan). A change to anything below is a new `arch_id` / file `version`, never an edit in place.
Machine-readable constants: `docs/V0.5/arch_v1.json` (tests compare the engine's compiled constants and the
trainer's constants against it). Rationale and alternatives: `docs/V0.5/NNUE-CONCEPT.md`.
No weights, no third-party networks, and no Elo claim are part of this contract.

## Runtime width extension candidate (research only)\n\nH768 and H1024 are representable by the existing variable-H payload layout; this branch only widens the engine acceptance bound and adds technical tests. The overflow bound above remains conservative at H1024. No H768/H1024 trained network or playing-strength result is claimed.\n\n## 1. Network `BT-A1` (arch_id 1): `(768 -> H) x 2 -> 1`, SCReLU, 8 output buckets
- **Features** (feature_set 1): 768 per perspective. For a piece of type `pt` (pawn 0 … king 5, order P N B R Q K) on square `sq`
  (a1 = 0 … h8 = 63) seen from perspective `p`:
  `index = rel * 384 + pt * 64 + (p == WHITE ? sq : sq ^ 56)`, `rel = 0` for the perspective's own pieces, `1` for the opponent's.
  This is identical to the reference encoder `tools/nnue_features.py` (Codex, `codex/nnue-data-pilot`) and to bullet's `Chess768`
  (checked in `docs/V0.5/PIPELINE-REVIEW.md`), so any of the three trainers/oracles can be used. At most 32 active features per perspective.
  Castling rights, en-passant square and the halfmove clock are **not** features.
- **Hidden layer**: `H` neurons per perspective, `H` a multiple of 16, `16 <= H <= 1024 (runtime-extension candidate; no file-layout change)`. First net: `H = 128`.
  `acc[p][i] = b0[i] + sum over active features f of W0[f][i]` (int16, exact, no saturation).
- **Activation**: SCReLU, `c = clamp(acc, 0, QA)`, contribution `c * c`.
- **Output**: bucket `k = (popcount(all pieces) - 2) / 4` (0…7 for 2…32 pieces). Inputs of the dense layer are the side-to-move
  half `[acc[stm]]` followed by the other half `[acc[nstm]]`; `W1[k]` has `2H` weights in that order.
  `S = sum_i c_stm[i]^2 * W1[k][i] + sum_i c_nstm[i]^2 * W1[k][H+i]` (exact, 64-bit in the reference).
- **Quantisation**: `QA = 255`, `QB = 64`, `SCALE = 400`.
  `W0q = round(W0 * QA)`, `b0q = round(b0 * QA)` (int16); `W1q = round(W1 * QB)` (int16); `b1q = round(b1 * QA * QA * QB)` (int32).
  `cp = trunc_toward_zero( ((int64) S + b1q[k]) * SCALE / (QA * QA * QB) )`, then clamped to `[-20000, 20000]`.
  The result is from the side to move's point of view and is never a mate score (`VALUE_MATE_BOUND` = 31872 > 20000).
- **Float model** (trainer): `out = b1[k] + sum_i clamp(h_stm,0,1)^2 * W1[k][i] + ...`, `cp = out * SCALE`; training target
  `lambda * wdl + (1 - lambda) * sigmoid(score_cp / SCALE)` against `sigmoid(out)`, squared error (see `arch_v1.json`).
  Trainer clips weights to ±1.98 (|W0q|, |b0q| <= 505; |W1q| <= 127).

## 2. Overflow safety by construction (loader-enforced, not assumed)
1. Accumulator: for every hidden unit `i`, `|b0q[i]| + 40 * max_f |W0q[f][i]| <= 32767`. (<= 32 pieces plus a few transient
   adds/removes during an incremental update; 40 leaves margin.) The loader recomputes this from the file and rejects violators.
2. Dense layer: every `|W1q| <= 128`. Then `c * w` fits int16 (<= 32640), one AVX2 `madd` pair sum is <= 16.6e6 and each of the
   8 int32 lanes receives at most `2H / 16 <= 64` such sums (<= 1.07e9 < 2^31). Lanes are reduced in int64. The scalar reference
   uses int64 throughout, so scalar and AVX2 are identical whenever the file passed the loader.
3. Output bias `b1q` is int32; the final addition and the multiplication by `SCALE` are int64.

## 3. File format `BTNN` version 1 (little endian; big-endian hosts are not supported and the build must fail)
Header, 128 bytes:

| offset | size | field |
|---|---|---|
| 0 | 4 | magic `"BTNN"` |
| 4 | 4 | u32 version = 1 |
| 8 | 4 | u32 arch_id = 1 |
| 12 | 4 | u32 feature_set = 1 |
| 16 | 4 | u32 num_features = 768 |
| 20 | 4 | u32 hidden `H` |
| 24 | 4 | u32 output_buckets = 8 |
| 28 | 4 | u32 activation = 1 (SCReLU) |
| 32 | 4 | i32 QA = 255 |
| 36 | 4 | i32 QB = 64 |
| 40 | 4 | i32 SCALE = 400 |
| 44 | 4 | u32 flags = 0 (must be 0) |
| 48 | 8 | u64 payload_bytes |
| 56 | 32 | SHA-256 over `header[0..56) ‖ header[88..120) ‖ payload` |
| 88 | 32 | provenance: SHA-256 of the training-data manifest (all zero = unknown) |
| 120 | 8 | reserved, must be zero |

Payload (`payload_bytes = 1570 * H + 32`; file size must be exactly `128 + payload_bytes`):
`l0w int16[768][H]` (feature-major: one feature = one contiguous row), `l0b int16[H]`, `l1w int16[8][2H]`, `l1b int32[8]`.
Loader rejection list (each has a test): short/long file, wrong magic/version/ids/constants, `H` not a multiple of 16 or outside 16…1024,
flags/reserved non-zero, size mismatch, checksum mismatch, any bound of section 2 violated. A rejected file leaves the engine on the
classical evaluation and prints one `info string` line. Nothing is read past the buffer, nothing is allocated from an unvalidated size.

## 4. Engine behaviour
- UCI option `EvalFile` (string, default empty). Empty ⇒ classical evaluation, bit-identical to V0.4 (bench 5 = 54080 on the rc,
  checked by a test). Setting it loads and validates the file; failure ⇒ classical + message, never a crash, never a half-loaded net.
- Accumulators: one `{acc[2][H]}` per ply, `push` copies the parent and applies the feature difference of the move:
  quiet = remove(from) + add(to); capture = + remove(captured on `to`); en passant = remove(captured pawn on its own square);
  promotion = remove(pawn) + add(promoted piece); castling = king move + rook move; **null move = copy only** (no feature
  changes because the feature set has no side-to-move or king-bucket dependence; the stm/nstm halves are chosen in `evaluate`).
  Full refresh only at the root (`position`, `ucinewgame`, `EvalFile`). `evaluate` is only correct for the position the stack's top represents.
- Scalar reference implementation is the specification; AVX2 is selected at run time (`__builtin_cpu_supports`) and must produce identical int values.
  The classical evaluator stays selectable forever (`EvalFile` empty) and is the fallback.

## 5. Training data contract
- Source of truth: verified Codex datasets (`tools/nnue_data.py export`, optionally `tools/nnue_rescore.py` teacher labels). Train and validation
  splits come from the game-level hash split and global position de-duplication of that exporter and are **never mixed or re-split**.
- `BTDATA` v1 (new, `tools/nnue_pack.py`, binary, 32 bytes per position, little endian):
  `u64 occupancy (absolute squares) | 16 bytes: 32 piece nibbles in ascending square order (piece = color*6 + type, 0…11) | i16 score_cp (side to move) |
  u8 wdl (0 loss, 1 draw, 2 win for the side to move, 255 unknown) | u8 stm (0 white, 1 black) | u32 game_index`.
  A pack directory has a manifest (SHA-256 per shard, source manifest hash, label source `own` or `teacher`, counts, exporter/packer hashes);
  rows with mate scores are excluded and counted, never converted to centipawns.
- Trainer: deterministic given `(pack manifest, seed, config)`; checkpoints hold model, optimiser, RNG state and data cursor; resume must continue
  bit-identically on the same device type (tested on CPU); validation loss on the frozen validation split only; the validation split is never trained on
  and never used to generate new training data. Exporter writes BTNN + a JSON report (float-vs-quantised error on the validation positions, weight ranges,
  bound checks of section 2, pack-manifest hash that goes into header bytes 88…119).
- No third-party weights, ever. External teachers only through the Codex rescoring stage, off by default, with a recorded licence review (`docs/V0.5/LICENSES.md`).
- No GPU training before the owner's explicit go-ahead; CPU runs in the cloud are limited to pipeline verification on small data.

## 6. Verification gates (each is a test in the repository; a gate is closed only with a commit hash and a log in `docs/V0.5/PROGRESS.md`)
1. Classical path unchanged: `ctest`, perft, bench 5 identical to the base commit.
2. `incremental == full refresh` for both perspectives, on every node of a perft tree and in random playouts incl. castling, en passant, promotions, null moves.
3. scalar == AVX2 on random nets satisfying section 2 and on random/real positions (identical int cp).
4. Loader fuzz/corruption: every rejection of section 3, bit-flips, truncation, random bytes: no crash, sanitizer-clean.
5. Float model vs quantised engine on validation positions: report max / mean absolute error in cp (no hidden tolerance: the number is published).
6. Inference speed: NPS with and without NNUE and eval/s of scalar vs AVX2, measured and logged (not assumed).
7. Strength only by `tools/sprt.py` against the accepted V0.4 build, `--min-pairs 30`, relative Elo with one decimal and 95 % CI.
