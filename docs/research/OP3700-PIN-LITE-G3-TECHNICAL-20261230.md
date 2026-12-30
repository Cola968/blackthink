# PIN-Lite: isolated absolute-pin NNUE feature, actual technical gates (30 Dec 2026)

**RESEARCH_ONLY. No training, no Elo, no G3 promotion.** Separately based on exact frozen G3 source 3c6515c83edc29e3c236db09362b1cdc30e7779f; no KZ/A5 combination. Branch dot/nnue-pin-lite-g3-op3700-20261230. Build source pinned before tests: 63e513fa8c5c6eaaec188736851f5d006dbf7f70. Trainer ba242be6222981c8e10a0f1b0780f74cfe32fe7d; synthetic Torch tests 682460810496f8d74501f8c86510ae2711885430. Actual binary f6bfebba51ba580e8986b4c1f3d717b67b68990a98c0b298462f50a965eb9bee, original UCI from private G3 handover. All materialized files verified Git blob SHA.

## Exact scheme
Position::absolute_pins(color) in G3 scans aligned enemy sliders and counts exactly one intervening own blocker. It is not generic attacked occupied-piece relations, so differs from Claude's explicit A5 attacks. Counts by pawn / minor (N/B) / major (R/Q), for side to move and other side. Six role-separated IDs, each exact count 0..8: 0+p own, 9+m own, 18+r own, 27+p other, 36+m other, 45+r other. Since a king has eight rays and each contributes at most one absolute pin, count each distinct pinned square only once. No assertion about legal mobility or checks resolved by EP; EP, castle, promotion simply alter occupancy and recompute. Pseudo/absolute semantics explicit. Null move swaps roles; no geography orientation dependency. Pin type direction deliberately omitted; future candidates (not this arm) could add along-ray legal mobility and relative pin/exposed king.

PNL1 payload extends exact BTN4 by six side-additive float weights selected from [8 buckets][54 rows][16 L1]. 27,648 bytes (+0.289% of 9,572,432-byte G3). Add six 16-wide rows after dense+scaled+bias, before clamp/square; 384B logical load and 12 AVX2 adds per evaluation. Does not touch int16 accumulator. New magic, exact size, SHA and finite |w|≤2; disabled zero rows bypass counts and aux sums. Old BTN4 still exact. Optional diagnostic env BT_PIN_FORCE_ZERO_DIAGNOSTIC=1 forces extraction/aux adds for zero PNL1 only, no default change.
Direct recompute for each evaluating position: two existing absolute_pins calls (empty-board slider masks intersect enemy sliders, per sniper between+occupancy), six popcounts. Cache only if justified; any piece move can open a ray, so naive dirty-only-by-king/pin-piece is incorrect. Existing pin state in movegen only usable when exact same occupancy and both colors verified. Current direct implementation cheap enough for measurement; no unmeasured speed guarantee.

## Actual technical gates
CPU6, one bounded build:
```sh
ulimit -s 65536
taskset -c 6 g++ -std=c++20 -O3 -march=x86-64-v3 -DNDEBUG -pthread -Isrc tests/test_pin_lite.cpp src/position.cpp src/movegen.cpp -o test_pin_lite
taskset -c 6 ./test_pin_lite
taskset -c 6 g++ -std=c++20 -O3 -march=x86-64-v3 -DNDEBUG -pthread -Isrc src/{main,position,movegen,eval,search,see,tt,uci,nnue,sha256,evaluator}.cpp -o blackthink-pin
```
Actual compile EXIT0, independent per-ray C++ reference PASS for pinned pawn/minor/major, double blockers, color, null/unmake, castle, EP, promotion. Runtime loader tests EXIT0, real frozen G3 vs zero migration 7/7 exact NNUE evals, malformed checksum/truncation/NaN/out-of-bounds 4/4 rejected, nonzero synthetic network known selected feature row yields exact 0/100cp. Base SHA73fa6381fed503740bc7f339bf1f5035beb2288d1254c17d32dc6b3041a1cce1; zero PNL1 SHA0dcef4e552a6742c1dacd91c320f4cbbca04e237f977e90493a459571b7ac56c. Migration preserves all original payload bytes, appends zero aux rows, recalculates payload SHA.

Torch source uses vectorized dense packed-record board reconstruction and precomputed 64×8×7 king-rays gather. First and second occupied squares tested for own blocker+enemy slider; fixed diagonal/orthogonal direction. 60 synthetic positions independently checked against python-chess is_pinned. Official CPU Torch env from existing parent install, exact pinned G3 train_a4 control. Common tensors bit-equal; zero PNL1 output bit-equal, finite auxiliary gradient, no optimizer step; EXIT0. Trainer export appends float rows with clamp, zero-initializes new parameter for exact A4 warmstart, rejects missing/invalid explicitly cleared own-data gate, checks train+val file SHA and clearance identity on resume. **JSON gate is not proof by itself**; owner/historical holdout independent clearance remains mandatory. No actual Torch training, real labels or GPU used. No new train dataset.

## Actual synthetic randomized four-mode paired cost
18 legal-prefix synthetic starts, 200k node requests, four modes same binary CPU6 Threads1 Hash64. Randomized per-start order; deterministic seed 37001230. Source bench_pin_cost.py commit 63e513fa8c5c6eaaec188736851f5d006dbf7f70. A base BTN4, B zero PNL1 skipped, C zero PNL1 forced actual extraction+rows, D uniform ±.01 synthetic aux untrained (SHA cc3e40217f2a2c2b89584543d91d134864b4f18fe2d0f0842b3a3a44832bfd89). A/B/C all 18 exact move/score/depth/reported node telemetry; each 3,067,672 last-completed-iteration nodes. D 2,897,305 nodes; changed best move 5/18, thus not tree-identical and not causal NPS.

|mode|median engine NPS|median paired completed-node/wall ratio to A|95% paired bootstrap (20k resamples)|
|---|---:|---:|---:|
|A|887,767|1|–|
|B zero skipped|926,930|1.03867|[0.98412,1.10687]|
|C forced zero|914,767.5|0.99865|[0.87732,1.10893]|
|D untrained|946,811.5|0.91558|[0.76550,1.13707]|

C point estimate -0.14%; noisy small cohort does not establish ≤5% overhead. No detectable penalty here, no claim of speedup or trained model cost. D synthetic weights change tree, report separately. Engine nodes represent last completed iteration; elapsed includes incomplete tail and Python overhead. No dedicated clock guarantees, no Elo. Repeat with actual trained arm at equal time if genuine gameplay improvement first and resources allow. Keep B/A exact test and positive finite gradient as technical gates only.

Raw EVAL_ONLY starts SHA9660ff0f9384df3f7279fd727d9c7f59d902c818e1ad3a63d4dc4439d0d82698; full prefix keys SHA3334cd1b3796d8cf2c5698ca94459c34895c68cc5e375c1c9b9d1cc1d403da48; manifest SHAaad8f097480105dafa7b0fdb7a2894e20cc70b46c714fb4f766f6292b4cc4165; results SHA d48fcc2ef14bad060f6de121d71597a71c50baeea220a67a5873d9c24498ba3d; cost report SHA f70ee851623bf37829f1c43fd0c60fa9882551d69c4de6b5cd9ba6d3039b8370. Owner-only archive 15,214B SHA6e70307475efe00978357528ad3f772569f27d0c93862a22e0c44e53488bc8c9. Root informed to union exclusions.

## Next
Train only after full holdout clearance on identical own labels/steps/seed/optimizer, independently A unchanged H768 and PIN-Lite only, no combined prototypes. Fixed-node and equal-time matched opening pairs, confidence intervals, phase and tactical/endgame strata. Prioritize robust Elo per compute hour and actual NPS, no Validation Loss alone. No main/Champion. Budget €0; CPU6 released.
