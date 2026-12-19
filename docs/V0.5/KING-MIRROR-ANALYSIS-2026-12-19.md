# King mirroring for BT-A2: analysis, design, status (2026-12-19, branch claude/n6-king-mirror)

Correctness work only; no strength claim. No training, no SPRT, no GPU was run.

## 1. Existing feature architecture (state before this change)
- Engine: `src/nnue.hpp` / `src/nnue.cpp`. Arch BT-A1 = (768 -> H)x2 -> 1, SCReLU, 8 output buckets, QA 255 / QB 64 / SCALE 400, H = 16..512 step 16.
  `feature_index` (nnue.cpp ~l.37): `rel*384 + type*64 + oriented_sq` (rel 0 = own piece, oriented = sq for white, sq^56 for black).
- BT-A2 (file version 2, arch 2, feature set 2, 6144 = 8 x 768 features, docs/V0.5/N4-ARCH.md): `king_state()` (nnue.cpp ~l.43) gives
  bucket = `(rank>>1)*2 + (file>>2)` of the own king in own-side-at-bottom orientation (4 rank pairs x 2 halves), `KingState.mirror` existed but was always false.
  `feature_index_kb` (~l.51) already honours `ks.mirror` (`oriented ^= 7`) and `KingState::slot() = bucket*2 + mirror`. Header flags (offset 44) = output-bucket scheme (0/1).
- Loader `load_memory` (nnue.cpp ~l.102): validates version/arch/feature-set/feature-count/flags/checksum; payload = `(2F+34)H+32` bytes, `l0w[F][H]` int16 feature-major.
- Incremental update: `Evaluator::push` (src/evaluator.cpp ~l.95-117): for each perspective, if that side's king moved and `slot()` changed, the accumulator is rebuilt via
  `finny_refresh` (Finny table per perspective x slot, `FINNY_SLOTS=16`, evaluator.hpp l.51); otherwise a 1/2-row sub/add `FeatureDelta` with the (unchanged) king state.
  `reset` (~l.57) and `top_matches_refresh` (~l.149, scalar reference from scratch via `active_features`) are the full-recompute paths.
- Trainer/export (Python): `tools/nnue_train.py` `decode()` (~l.127; pad index = nf), `BTNet` (nf by arch), `widen_to_kb`; `tools/nnue_export.py`
  `QNet` (arch from feature count), `write_btnn`/`read_btnn` (header flags, independent loader), `ref_cp_fen` (Python reference through `decode`).
  Existing tests: `tests/test_nnue_kb.cpp`, `tests/test_nnue_kb_train.py`.
- Consequence: A2 deliberately has NO mirroring so an A1 net widens exactly; mirroring needs its own (non-widenable) layout.

## 2. Design (new opt-in variant, default OFF)
- Not a UCI option: mirroring is a property of the net, so it is a format flag. BTNN v2 header flags: bit 0 = output-bucket scheme (unchanged), **bit 1 (value 2) = king mirroring**.
- Mirroring variant: feature count **3072 = 4 x 768** (the loader requires the flag and 3072 together; flag 2/3 with 6144, or unknown bits, are rejected).
  If the own king (own-side-at-bottom orientation) is on files e-h, all feature squares are XOR 7 (horizontal mirror); bucket = rank pair `o>>4` (0..3), so slot = bucket*2+mirror (<= 7).
  Index = `bucket*768 + rel*384 + type*64 + (oriented ^ (7 if mirror))`. The own king therefore always sits on files a-d of its block.
- Old engines reject mirror nets (wrong feature count); new engines load all existing v1/v2 nets unchanged: `king_state(persp, ksq, mirror=false)` keeps the old behaviour byte for byte.
- Crossing d<->e: `slot()` includes the mirror bit, so the existing refresh condition (`king_moved && slot changed`) fires and `finny_refresh` rebuilds that perspective from the Finny entry of the new slot
  (mirror state is part of the cache key, so no stale features). Non-king moves keep the king state, so the incremental delta stays valid. The opponent's perspective is never affected by our king move.
- Python: `decode(rec, arch, scheme, mirror=False)`; `BTNet(..., mirror)` (nf 3072, pad 3072); `QNet.mirror` (nf == 3072); `nnue_train.py --king-mirror` (needs `--arch 2`, no warm start: layout differs);
  config key `king_mirror`; exporter writes flags `scheme | 2`; `read_btnn` accepts 3072 only with flags 2/3.

## 3. Verification (numbers)
- `tests/test_nnue_km.cpp` (ctest `nnue_km`): mapping, v2+mirror round trip H 16/256/512 x scheme 0/1, bad-flag/feature-count rejection, 4 playouts (H 32/256 x scheme 0/1, random games
  biased towards king moves): 41,976 nodes, 2,098 d/e king crossings, 0 incremental-vs-refresh mismatches, 0 scalar-vs-AVX2 differences.
- `tests/test_nnue_km_train.py` (env `BT_KM_TEST` = test binary, `BT_ENGINE` = engine): Python vs engine feature indices (`test_nnue_km --dump`): 483 positions (400 random legal + 128-square king grid for both kings), 0 mismatches
  (both perspectives, sorted index lists); Python integer reference == engine `eval` on 77 FENs x 2 schemes, 0 mismatches; default decode unchanged.
- Default-off identity: old (HEAD) vs new binary, `bench 7` and `bench 9` (8 FENs: bestmove, score, node counts all identical) for the A1 net `nets/blackthink-n1.bnn`, a random A2 net and classical eval; plus `go depth 6` bestmove on 12 FENs
  for the A1 and A2 nets: 0 differences. Existing `test_nnue_kb` and the two A2 python/engine tests still pass. Search on a mirror net with `DiagVerifyAcc` at depth 8: 0 accumulator mismatches.
- Note: `bench` crashes with exit 127 on Windows with the default 1-2 MB stack at depth >= 5 (large `Search` object on the stack; present in old binary too); builds for the comparison used `-Wl,--stack,67108864`. Not changed here.

## 4. What a training run would need
`nnue_train.py --arch 2 --king-mirror [--bucket-scheme S] ...` from scratch (no widening from A1/A2), pack data as before, then `nnue_export.py` (config carries `king_mirror`). Half the first-layer parameters of A2 (3072 x H),
and mirrored positions share weights. Whether it helps is unmeasured. Not done: NPS benchmark, `bench_nnue_a2` mirror variant, SPRT.
